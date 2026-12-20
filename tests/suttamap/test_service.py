import json

from config.settings import SuttaMapSettings
from retrieval.base import Retriever
from retrieval.query import SearchResult
from retrieval.sutta_map import SuttaMapRetriever
from suttamap.classifier import NeedClassifier
from suttamap.curated import Need
from suttamap.service import CARDS_WEIGHTS, CHANNEL_WEIGHTS, SuttaMapService, fuse
from suttamap.store import GuidanceHit, Link
from tests.agent.fakes import FakeLLMClient

DOCS = {"sn46.51": 1, "an9.3": 2, "mn10": 3, "dn22": 4, "mn20": 5}


class FakeStore:
    def __init__(self, guidance=None):
        self.best_calls = []
        self._guidance = guidance or [GuidanceHit("restlessness", "sn46.51", "core", "canon")]

    def needs(self):
        return [Need(slug="restlessness", label="R", description="d", canonical_terms=["uddhacca"])]

    def guidance_for(self, needs):
        return self._guidance if needs else []

    def card_vector_search(self, vector, k):
        return ["mn10", "an9.3"]

    def card_keyword_search(self, terms, k):
        return ["an9.3"] if "uddhacca" in terms else []

    def linked(self, uids):
        return [Link("dn22", "mn10", "parallel")]

    def documents_for(self, uids):
        return {u: DOCS[u] for u in uids if u in DOCS}

    def uids_for_documents(self, ids):
        return {d: u for u, d in DOCS.items() if d in ids}

    def best_chunks(self, vector, document_ids, per_document):
        self.best_calls.append(list(document_ids))
        return [
            SearchResult(text=f"best of {d}", chunk_uuid=f"b{d}", document_id=d, score=0.1)
            for d in document_ids
            if d != 4  # dn22 has no chunk vectors
        ]


class ChunkRetriever:
    name = "hybrid"

    def retrieve(self, query, k=5):
        return [
            SearchResult(text="h", chunk_uuid="h5", document_id=5, score=0.5),
            SearchResult(text="orphan", chunk_uuid="h9", document_id=9, score=0.4),
        ]


def service(llm_reply=None, store=None):
    reply = llm_reply or json.dumps({"needs": ["restlessness"], "terms": []})
    client = FakeLLMClient([reply, reply])
    return SuttaMapService(
        store=store or FakeStore(),
        classifier_factory=lambda needs: NeedClassifier(client, needs),
        embed_query=lambda q: [0.0, 1.0],
        chunk_retriever=ChunkRetriever(),
        settings=SuttaMapSettings(enabled=True, candidate_suttas=10, channel_depth=10),
    )


def test_fuse_adds_weighted_reciprocal_ranks():
    fused = fuse({"a": ["x", "y"], "b": ["y"]}, {"a": 1.0, "b": 1.0}, rrf_k=60)
    assert [uid for uid, _ in fused] == ["y", "x"]


def test_fuse_counts_a_repeat_within_one_channel_once_and_breaks_ties_by_uid():
    fused = fuse({"a": ["y", "y"], "b": ["x"]}, {"a": 1.0, "b": 1.0}, rrf_k=60)
    assert fused == [("x", 1 / 61), ("y", 1 / 61)]


def test_the_map_leads_but_three_other_channels_agreeing_still_win():
    def place(channels):
        return [uid for uid, _ in fuse(channels, CHANNEL_WEIGHTS)]

    guided = [f"g{i}" for i in range(1, 11)]  # the map's first ten picks, found nowhere else
    two_agree = {"guidance": guided, "chunk_hybrid": ["x"], "card_vector": ["x"]}
    assert place(two_agree).index("x") == 10  # below every guided sutta
    three_agree = {**two_agree, "card_keyword": ["x"]}
    assert place(three_agree)[0] == "x"  # above the map's first pick


def test_find_suttas_puts_guided_suttas_first_and_explains_why():
    found = service().find_suttas("my mind won't settle")
    assert found.hits[0].uid == "sn46.51"
    why = found.hits[0].why
    assert why.needs == ["restlessness"] and why.sources == ["canon"]
    assert why.roles == ["core"] and why.channels["guidance"] == 1
    linked = next(h for h in found.hits if h.uid == "dn22")
    assert linked.why.links == ["parallel:mn10"]


def test_a_sutta_two_sources_recommend_ranks_once_and_keeps_both_sources():
    guidance = [
        GuidanceHit("restlessness", "sn46.51", "core", "nyanaponika_wheel26"),
        GuidanceHit("restlessness", "sn46.51", "core", "canon"),
        GuidanceHit("restlessness", "an9.3", "supporting", "canon"),
    ]
    found = service(store=FakeStore(guidance)).find_suttas("q")
    assert [h.uid for h in found.hits].count("sn46.51") == 1
    sn4651 = next(h for h in found.hits if h.uid == "sn46.51")
    assert sn4651.why.sources == ["nyanaponika_wheel26", "canon"]
    an93 = next(h for h in found.hits if h.uid == "an9.3")
    assert an93.why.channels["guidance"] == 2  # rank among distinct suttas, not entries
    # an9.3 is also found by both card channels, so agreement lifts it above sn46.51
    assert found.hits[0].uid == "an9.3"


def test_search_returns_one_chunk_per_sutta_and_falls_back_to_hybrid():
    results = service().search("my mind won't settle", k=6)
    docs = [r.document_id for r in results]
    assert len(docs) == len(set(docs))  # one chunk per sutta
    assert 4 not in docs  # a sutta with no chunk vectors is skipped
    assert results[-1].chunk_uuid == "h9"  # the hybrid fallback fills the rest
    assert results[-1].metadata["sutta_map"] == {"fallback": True}
    assert results[-1].score is None
    assert [r.rank for r in results] == list(range(1, len(results) + 1))
    assert results[0].metadata["sutta_map"]["uid"] == "sn46.51"


def test_search_stops_at_k():
    results = service().search("q", k=2)
    assert [r.metadata["sutta_map"]["uid"] for r in results] == ["sn46.51", "an9.3"]


def test_a_failed_classifier_still_returns_results():
    results = service(llm_reply="not json").search("q", k=3)
    assert results
    for r in results:
        assert "guidance" not in r.metadata["sutta_map"].get("channels", {})


def test_the_adapter_is_a_retriever_and_describes_its_settings():
    retriever = SuttaMapRetriever(service())
    assert isinstance(retriever, Retriever)
    assert retriever.name == "sutta_map" and retriever.score_meaning
    assert len(retriever.retrieve("q", k=2)) == 2
    described = retriever.describe()
    assert described["candidate_suttas"] == 10
    assert described["channel_weights"] == CHANNEL_WEIGHTS


# --- the sutta_cards arm: descriptions, no classifier ---------------------------


class RecordingStore(FakeStore):
    def __init__(self):
        super().__init__()
        self.calls = []

    def guidance_for(self, needs):
        self.calls.append("guidance")
        return super().guidance_for(needs)

    def linked(self, uids):
        self.calls.append("linked")
        return super().linked(uids)

    def card_keyword_search(self, terms, k):
        self.calls.append(("keyword", list(terms)))
        return ["an9.3"] if "restless" in terms else []


def cards_service(store):
    return SuttaMapService(
        store=store,
        classifier_factory=None,
        embed_query=lambda q: [0.0, 1.0],
        chunk_retriever=ChunkRetriever(),
        settings=SuttaMapSettings(enabled=True, candidate_suttas=10, channel_depth=10),
        weights=CARDS_WEIGHTS,
    )


def test_the_cards_arm_never_classifies_and_skips_guidance_and_links():
    store = RecordingStore()
    found = cards_service(store).find_suttas("Why am I so restless?")
    assert "guidance" not in store.calls and "linked" not in store.calls
    assert found.classification.needs == [] and not found.classification.fell_back
    assert set(found.hits[0].why.channels) <= {"card_vector", "card_keyword", "chunk_hybrid"}


def test_the_cards_arm_searches_card_keywords_with_the_question_words():
    store = RecordingStore()
    found = cards_service(store).find_suttas("Why am I so restless?")
    ((_, terms),) = [c for c in store.calls if isinstance(c, tuple)]
    assert terms == ["Why", "am", "I", "so", "restless"]
    assert found.hits[0].uid == "an9.3"  # card vector and card keyword agree


def test_the_cards_weights_are_the_frozen_map_weights_without_guidance_or_links():
    assert CARDS_WEIGHTS == {"card_keyword": 0.5, "card_vector": 0.5, "chunk_hybrid": 0.6}
    assert all(CARDS_WEIGHTS[k] == CHANNEL_WEIGHTS[k] for k in CARDS_WEIGHTS)


def test_describe_reports_the_arms_own_weights_and_no_classifier():
    described = cards_service(RecordingStore()).describe()
    assert described["channel_weights"] == CARDS_WEIGHTS
    assert described["classifier_model"] is None


def test_map_timeline_reports_actual_fallbacks(monkeypatch):
    from observability import execution
    from tests.agent.fakes import FakeTracer

    monkeypatch.setattr(execution, "get_langfuse_tracer", FakeTracer)
    run = execution.Execution(requested="sutta_map")
    with execution.recording(run):
        service(llm_reply="not json").search("q", k=6)
    steps = {s.kind: s for s in run.steps}
    assert steps["classify"].status == "fallback"
    assert steps["backfill"].status == "fallback"
    assert steps["backfill"].count >= 1
