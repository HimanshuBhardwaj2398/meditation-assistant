import json

from suttamap.classifier import NeedClassifier
from suttamap.curated import Need
from tests.agent.fakes import FakeLLMClient

NEEDS = [
    Need(
        slug="restlessness",
        label="Restlessness",
        description="can't settle",
        example_phrasings=["my thoughts race"],
        canonical_terms=["uddhacca", "restlessness"],
    ),
    Need(
        slug="sloth_torpor",
        label="Sleepiness",
        description="dull, drowsy",
        canonical_terms=["thina-middha"],
    ),
]


def reply(needs, terms=()):
    return json.dumps({"needs": list(needs), "terms": list(terms)})


def test_keeps_known_slugs_in_order_and_drops_invented_ones():
    client = FakeLLMClient([reply(["sloth_torpor", "made_up", "restlessness"])])
    result = NeedClassifier(client, NEEDS).classify("I nod off and then get agitated")
    assert result.needs == ["sloth_torpor", "restlessness"]
    assert result.fell_back is False


def test_caps_the_number_of_needs():
    client = FakeLLMClient([reply(["restlessness", "sloth_torpor"])])
    assert NeedClassifier(client, NEEDS, max_needs=1).classify("q").needs == ["restlessness"]


def test_terms_put_the_needs_own_words_first_then_the_models():
    client = FakeLLMClient([reply(["restlessness"], ["agitation", "uddhacca"])])
    terms = NeedClassifier(client, NEEDS).classify("q").terms
    assert terms == ["uddhacca", "restlessness", "agitation"]


def test_no_needs_still_passes_the_models_terms_on():
    client = FakeLLMClient([reply([], ["fear", "dread"])])
    result = NeedClassifier(client, NEEDS).classify("q")
    assert (result.needs, result.terms, result.fell_back) == ([], ["fear", "dread"], False)


def test_two_bad_replies_fall_back_to_no_needs():
    client = FakeLLMClient(["not json", "still not json"])
    result = NeedClassifier(client, NEEDS).classify("q")
    assert (result.needs, result.terms, result.fell_back) == ([], [], True)


def test_a_failed_call_then_a_good_reply_still_classifies():
    client = FakeLLMClient([RuntimeError("provider down"), reply(["restlessness"])])
    assert NeedClassifier(client, NEEDS).classify("q").needs == ["restlessness"]


def test_the_prompt_lists_every_need_and_the_question_goes_as_the_user_turn():
    client = FakeLLMClient([reply([])])
    NeedClassifier(client, NEEDS).classify("my mind won't settle")
    system, user = client.calls[0]
    assert system["role"] == "system" and user == {
        "role": "user",
        "content": "my mind won't settle",
    }
    for text in ("restlessness", "sloth_torpor", "my thoughts race", "0 to 3 slugs"):
        assert text in system["content"]
