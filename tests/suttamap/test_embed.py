from ingestion.metadata import DOCUMENT_ID_KEY
from suttamap.embed import CardText, card_document, embed_batch, stale_cards, text_md5


def test_card_vectors_never_carry_a_document_id():
    doc = card_document(CardText("mn10", "Mindfulness"))
    assert DOCUMENT_ID_KEY not in doc.metadata  # delete_document_vectors would sweep it away
    assert doc.metadata == {
        "uid": "mn10",
        "kind": "sutta_card",
        "text_md5": text_md5("Mindfulness"),
    }
    assert doc.id == "card:mn10"


def test_only_new_or_changed_cards_are_stale():
    cards = [CardText("mn10", "same"), CardText("mn20", "changed"), CardText("mn1", "new")]
    existing = {"mn10": text_md5("same"), "mn20": text_md5("before")}
    assert [c.uid for c in stale_cards(cards, existing)] == ["mn20", "mn1"]


class FakeManager:
    def __init__(self):
        self.staged = None

    def compute_embeddings(self, docs):
        return [[0.1, 0.2] for _ in docs]

    def stage_vectors(self, session, docs, vectors, collection_name=None):
        self.staged = ([d.id for d in docs], vectors, collection_name)


class FakeSession:
    def __init__(self):
        self.executed = []

    def execute(self, statement, params=None):
        self.executed.append(params)


def test_embed_batch_replaces_old_vectors_in_its_own_collection():
    manager, session = FakeManager(), FakeSession()
    n = embed_batch(session, manager, [CardText("mn10", "x")], collection="sutta_cards")
    assert n == 1
    assert session.executed == [{"collection": "sutta_cards", "uids": ["mn10"]}]
    assert manager.staged == (["card:mn10"], [[0.1, 0.2]], "sutta_cards")
