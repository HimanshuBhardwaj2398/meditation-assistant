"""Messages Ask can reply to without searching: small talk and single words."""

import re
from difflib import SequenceMatcher

from suttamap.titles import normalize, references

REPLIES = {
    "greeting": (
        "Hello! I can help you explore the early Buddhist texts. Ask about a practice, "
        "an idea, or a discourse such as MN 10. What would you like to understand?"
    ),
    "wellbeing": (
        "All is well here, thank you for asking! I'm an AI guide to the early Buddhist texts. "
        "How are you, and is there something you'd like to explore today?"
    ),
    "thanks": "You're welcome! Ask another question whenever you like.",
    "goodbye": "Goodbye, and take care. Come back whenever you'd like to explore the texts.",
    "about": (
        "I'm an AI guide to the early Buddhist texts. I find relevant passages and answer from "
        "them, with sources you can read. You can ask about a practice, an idea, or a "
        "discourse, for example: “What did the Buddha teach in the Satipatthana Sutta?”"
    ),
}
MORE_DETAIL = (
    "Can you give me more details on what you're looking for? A full question works best, "
    "such as “How do I practise mindfulness of breathing?” or “What does MN 10 teach?”"
)

_PHRASES = {
    "greeting": (
        "hi|hii|hiya|hey|heya|hello|helo|hallo|yo|namaste|greetings|good morning|good afternoon|"
        "good evening|good day|nice to meet you|pleased to meet you"
    ),
    "wellbeing": (
        "how are you|how are you doing|how are you today|how are you doing today|how r u|"
        "how are u|how do you do|how have you been|how is it going|hows it going|"
        "how are things|whats up|what is up|sup|wassup"
    ),
    "thanks": (
        "thanks|thank you|thankyou|thx|ty|thanks a lot|thanks so much|many thanks|"
        "thank you so much|thank you very much"
    ),
    "goodbye": "bye|goodbye|bye bye|good bye|good night|goodnight|see you|see you later|take care",
    "about": (
        "help|who are you|what are you|what is this|what can you do|what do you do|"
        "how can you help|how can you help me|what can you help with|what can i ask|"
        "what can i ask you|how does this work"
    ),
}
_KINDS = {phrase: kind for kind, text in _PHRASES.items() for phrase in text.split("|")}
_GREETING = re.compile(r"^(?:hi|hii|hiya|hey|heya|hello|good (?:morning|afternoon|evening))\s+")
_ADDRESS = re.compile(r"\s+(?:there|friend|everyone|all)$")
# These scripts do not put spaces between words, so one token can be a full question.
_UNSPACED = re.compile(r"[\u0e00-\u0eff\u1000-\u109f\u1780-\u17ff\u3040-\u30ff\u3400-\u9fff]")


def _nearly(words: list[str], phrase: str) -> bool:
    """Allow one misspelt word in a longer phrase. Short ones are too easy to confuse."""
    expected = phrase.split()
    if len(words) < 3 or len(words) != len(expected):
        return False
    wrong = [pair for pair in zip(words, expected) if pair[0] != pair[1]]
    return len(wrong) == 1 and SequenceMatcher(None, *wrong[0]).ratio() >= 0.6


def small_talk(message: str) -> str | None:
    """Reply only when the whole message is small talk, so "hi, what is jhana?" is searched."""
    text = re.sub(r"['’]", "", normalize(message))
    text = " ".join(re.findall(r"[a-z0-9]+", text))
    rest = _GREETING.sub("", text)
    for candidate in (text, _ADDRESS.sub("", text), rest):
        if kind := _KINDS.get(candidate):
            return REPLIES[kind]
    words = rest.split()
    for phrase, kind in _KINDS.items():
        if _nearly(words, phrase):
            return REPLIES[kind]
    return None


def needs_detail(message: str) -> bool:
    """One word is too vague to search, unless it names a discourse."""
    words = [word for word in message.split() if any(ch.isalnum() for ch in word)]
    return len(words) <= 1 and not _UNSPACED.search(message) and not references(message)
