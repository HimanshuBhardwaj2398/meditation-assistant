"""Runner scores strategies against a dataset using fake retrievers."""

import pytest

from evals.corpus import CorpusManifest
from evals.dataset import Dimensions, EvalRow, Persona, QuestionType, Register
from evals.producers import Production
from evals.run import (
    evaluate_strategy,
    merge_multi_query,
    resolve_sutta_anchors,
    run_stamp,
    run_strategy_with_langfuse,
    score_by_sutta,
    select_arms,
)
from retrieval.query import SearchResult


def _row(row_id, chunk_uuids=None, doc_ids=None, register=Register.CANONICAL):
    return EvalRow(
        id=row_id,
        question="q",
        sutta_uids=["mn10"],
        chunk_uuids=chunk_uuids or [],
        source_document_ids=doc_ids or [],
        dimensions=Dimensions(
            question_type=QuestionType.FACTUAL,
            persona=Persona.SCHOLAR,
            register=register,
        ),
        origin="manual",
    )


class FakeRetriever:
    name = "fake"

    def __init__(self, results):
        self._results = results

    def retrieve(self, query, k=5):
        return self._results[:k]


def _res(uuid, doc_id, rank):
    return SearchResult(text="t", chunk_uuid=uuid, document_id=doc_id, rank=rank)


def test_chunk_level_scoring():
    retriever = FakeRetriever([_res("u1", 1, 1), _res("u2", 2, 2)])
    report = evaluate_strategy(retriever, [_row("r1", chunk_uuids=["u2"])], k_values=[1, 2])
    assert report.overall["recall@2"] == 1.0
    assert report.overall["recall@1"] == 0.0
    assert report.overall["mrr"] == 0.5


def test_doc_level_fallback_when_no_chunk_truth():
    retriever = FakeRetriever([_res("u1", 7, 1)])
    report = evaluate_strategy(retriever, [_row("r1", doc_ids=[7])], k_values=[1])
    assert report.overall["recall@1"] == 1.0


def test_doc_level_duplicates_do_not_inflate_ndcg():
    # three chunks of the same document occupy ranks 1-3; the doc counts once
    retriever = FakeRetriever([_res("u1", 7, 1), _res("u2", 7, 2), _res("u3", 7, 3)])
    report = evaluate_strategy(retriever, [_row("r1", doc_ids=[7])], k_values=[3])
    assert report.overall["ndcg@3"] == 1.0
    assert report.overall["recall@3"] == 1.0


def test_segments_and_errors_are_reported():
    class Exploding:
        name = "boom"

        def retrieve(self, query, k=5):
            raise RuntimeError("db down")

    rows = [_row("r1", chunk_uuids=["u1"], register=Register.COLLOQUIAL)]
    report = evaluate_strategy(Exploding(), rows, k_values=[5])
    assert report.errors and "db down" in report.errors[0]["error"]

    retriever = FakeRetriever([_res("u1", 1, 1)])
    report = evaluate_strategy(retriever, rows, k_values=[5])
    assert report.by_register["colloquial"]["recall@5"] == 1.0


class FakeExperimentTracer:
    """Simulates the tracer port: runs task+scorer over hosted item ids."""

    def __init__(self, hosted_item_ids):
        self._hosted = hosted_item_ids
        self.calls = []

    def run_dataset_experiment(self, *, dataset_name, run_name, task, scorer, **kwargs):
        from observability.langfuse import ExperimentItemOutcome

        self.calls.append((dataset_name, run_name))
        outcomes = []
        for item_id in self._hosted:
            output = task(item_id, {"question": "q"})
            outcomes.append(
                ExperimentItemOutcome(
                    item_id=item_id,
                    output=output,
                    scores=scorer(item_id, output),
                    trace_id=f"trace-{item_id}",
                )
            )
        return outcomes


class DisabledTracer:
    def run_dataset_experiment(self, **kwargs):
        return None


def test_langfuse_path_matches_offline_scores():
    rows = [_row("r1", chunk_uuids=["u2"]), _row("r2", chunk_uuids=["u1"])]
    retriever = FakeRetriever([_res("u1", 1, 1), _res("u2", 2, 2)])
    tracer = FakeExperimentTracer(hosted_item_ids=["r1", "r2"])

    offline = evaluate_strategy(retriever, rows, k_values=[2])
    hosted = run_strategy_with_langfuse(
        tracer, retriever, rows, k_values=[2], dataset_name="ds", run_name="fake-abc"
    )
    assert hosted is not None
    assert hosted.overall == offline.overall
    assert tracer.calls == [("ds", "fake-abc")]


def test_langfuse_path_reports_missing_hosted_items_as_errors():
    rows = [_row("r1", chunk_uuids=["u1"]), _row("r2", chunk_uuids=["u1"])]
    retriever = FakeRetriever([_res("u1", 1, 1)])
    tracer = FakeExperimentTracer(hosted_item_ids=["r1"])  # r2 never synced

    report = run_strategy_with_langfuse(
        tracer, retriever, rows, k_values=[1], dataset_name="ds", run_name="run"
    )
    assert [e["id"] for e in report.errors] == ["r2"]
    assert [r["id"] for r in report.per_row] == ["r1"]


def test_langfuse_path_returns_none_when_disabled():
    rows = [_row("r1", chunk_uuids=["u1"])]
    retriever = FakeRetriever([_res("u1", 1, 1)])
    report = run_strategy_with_langfuse(
        DisabledTracer(), retriever, rows, k_values=[1], dataset_name="ds", run_name="run"
    )
    assert report is None


def test_merge_preserves_first_query_order():
    per_query = [[_res("u1", 1, 1), _res("u2", 2, 2)], [_res("u3", 3, 1)]]
    merged = merge_multi_query(per_query, cap=10)
    assert [r.chunk_uuid for r in merged] == ["u1", "u2", "u3"]


def test_merge_dedups_across_queries():
    per_query = [[_res("u1", 1, 1)], [_res("u1", 1, 1), _res("u2", 2, 2)]]
    merged = merge_multi_query(per_query, cap=10)
    assert [r.chunk_uuid for r in merged] == ["u1", "u2"]


def test_merge_caps_total_length():
    per_query = [[_res(f"u{i}", i, i) for i in range(5)], [_res("u9", 9, 1)]]
    merged = merge_multi_query(per_query, cap=3)
    assert len(merged) == 3


def test_merge_renumbers_ranks():
    per_query = [[_res("u1", 1, 7)], [_res("u2", 2, 3)]]
    merged = merge_multi_query(per_query, cap=10)
    assert [r.rank for r in merged] == [1, 2]


def test_merge_falls_back_to_text_when_uuid_missing():
    a = SearchResult(text="same", chunk_uuid=None, document_id=1, rank=1)
    b = SearchResult(text="same", chunk_uuid=None, document_id=1, rank=1)
    assert len(merge_multi_query([[a], [b]], cap=10)) == 1


def test_merge_handles_no_queries():
    assert merge_multi_query([], cap=5) == []


def test_merge_does_not_mutate_the_callers_results():
    # Renumbering is the eval's own addition, not something retrieve_node does.
    # A retriever that returns cached or shared objects (FakeRetriever does)
    # would otherwise leak one arm's ranks into the next arm's audit output.
    original = _res("u1", 1, 7)
    merge_multi_query([[original]], cap=10)
    assert original.rank == 7


def test_evaluate_strategy_defaults_to_the_raw_question():
    seen = []

    class RecordingRetriever:
        name = "rec"

        def retrieve(self, query, k=5):
            seen.append(query)
            return [_res("u1", 1, 1)]

    evaluate_strategy(RecordingRetriever(), [_row("r1", chunk_uuids=["u1"])], k_values=[1])
    assert seen == ["q"]


def test_evaluate_strategy_searches_every_produced_query():
    seen = []

    class RecordingRetriever:
        name = "rec"

        def retrieve(self, query, k=5):
            seen.append(query)
            return [_res(f"u-{query}", 1, 1)]

    evaluate_strategy(
        RecordingRetriever(),
        [_row("r1", chunk_uuids=["u-a"])],
        k_values=[2],
        producer=lambda q: Production(queries=["a", "b"]),
    )
    assert seen == ["a", "b"]


def test_evaluate_strategy_records_production_diagnostics():
    report = evaluate_strategy(
        FakeRetriever([_res("u1", 1, 1)]),
        [_row("r1", chunk_uuids=["u1"])],
        k_values=[1],
        producer=lambda q: Production(queries=["x"], intent="corpus_question", fallback=True),
    )
    entry = report.per_row[0]
    assert entry["queries"] == ["x"]
    assert entry["fallback"] is True
    assert entry["intent"] == "corpus_question"


def test_diagnostic_keys_do_not_disturb_aggregation():
    # _aggregate reads only r["scores"]; the extra keys must stay inert.
    report = evaluate_strategy(
        FakeRetriever([_res("u1", 1, 1)]),
        [_row("r1", chunk_uuids=["u1"])],
        k_values=[1],
        producer=lambda q: Production(queries=["x"], fallback=True),
    )
    assert report.overall["recall@1"] == 1.0
    assert "fallback" not in report.overall


def test_producer_failure_is_recorded_as_a_row_error_not_a_crash():
    def exploding(_question):
        raise RuntimeError("model down")

    report = evaluate_strategy(
        FakeRetriever([_res("u1", 1, 1)]),
        [_row("r1", chunk_uuids=["u1"])],
        k_values=[1],
        producer=exploding,
    )
    assert report.per_row == []
    assert report.errors[0]["id"] == "r1"


def test_merged_results_are_capped_at_the_metric_budget():
    # Three queries returning five distinct hits each = 15 candidates; the
    # merged list handed to scoring must still be max(k_values) long, or a
    # verbose arm would be scored over a longer list than the control.
    seen_lengths = []

    class WideRetriever:
        name = "wide"

        def retrieve(self, query, k=5):
            return [_res(f"{query}-{i}", i, i + 1) for i in range(5)]

    original_score = evaluate_strategy.__globals__["score_output"]

    def spy(row, retrieved, k_values):
        seen_lengths.append(len(retrieved))
        return original_score(row, retrieved, k_values)

    evaluate_strategy.__globals__["score_output"] = spy
    try:
        evaluate_strategy(
            WideRetriever(),
            [_row("r1", chunk_uuids=["a-0"])],
            k_values=[3],
            producer=lambda q: Production(queries=["a", "b", "c"]),
        )
    finally:
        evaluate_strategy.__globals__["score_output"] = original_score

    assert seen_lengths == [3]


class Named:
    def __init__(self, name, described=None):
        self.name = name
        if described is not None:
            self.describe = lambda: described

    def retrieve(self, query, k=5):
        return []


def test_select_arms_defaults_to_every_registered_strategy():
    retrievers = {"a": Named("a"), "b": Named("b")}
    assert [name for name, _, _ in select_arms(retrievers, None)] == ["a", "b"]


def test_select_arms_keeps_the_order_asked_for():
    retrievers = {"a": Named("a"), "b": Named("b"), "c": Named("c")}
    assert [name for name, _, _ in select_arms(retrievers, ["c", "a"])] == ["c", "a"]


def test_select_arms_refuses_unknown_names():
    with pytest.raises(ValueError, match="unknown strategies \\['nope'\\]"):
        select_arms({"a": Named("a")}, ["nope"])


def test_run_stamp_records_the_corpus_and_each_arms_settings():
    manifest = CorpusManifest(version="v2", created_at="t", total_chunks=7144, documents=[])
    arms = select_arms(
        {"plain": Named("plain"), "map": Named("map", {"classifier_model": "m"})}, None
    )
    assert run_stamp(manifest, arms) == {
        "manifest_version": "v2",
        "manifest_total_chunks": 7144,
        "arm_settings": {"map": {"classifier_model": "m"}},
    }


def test_score_by_sutta_sets_aside_passage_truth():
    rows = [_row("a", chunk_uuids=["c1"]), _row("b", doc_ids=[7])]
    scored = score_by_sutta(rows)
    assert [(r.chunk_uuids, r.source_document_ids) for r in scored] == [([], []), ([], [])]
    assert rows[0].chunk_uuids == ["c1"]  # the caller's rows are untouched


def test_score_by_sutta_then_resolves_to_the_suttas_documents():
    scored = score_by_sutta([_row("a", chunk_uuids=["c1"])])
    resolve_sutta_anchors(scored, {"mn10": [4]})
    results = [_res("other-chunk", 4, 1)]
    report = evaluate_strategy(FakeRetriever(results), scored, k_values=[5])
    assert report.overall["recall@5"] == 1.0  # a different chunk of the right sutta counts


def test_score_by_sutta_refuses_rows_without_suttas():
    row = _row("a", chunk_uuids=["c1"])
    row.sutta_uids = []
    with pytest.raises(ValueError, match="a"):
        score_by_sutta([row])
