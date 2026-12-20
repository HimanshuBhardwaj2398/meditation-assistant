"""Classify a question into the map's fixed list of needs with one LLM call.

The model may only pick slugs from the list; anything else is dropped. Two bad
replies fall back to "no needs", and the map's other channels still answer.

The keyword terms put each chosen need's own canonical terms first, then up to
six of the model's, so card keyword search starts from the words the suttas use.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel, Field

from agent.parsing import parse_structured_with_retry
from suttamap.curated import Need

logger = logging.getLogger(__name__)

MAX_MODEL_TERMS = 6
EXAMPLES_PER_NEED = 3

PROMPT = """You map a meditator's question onto a fixed list of needs.

Needs (slug: label - description; e.g. example phrasings):
{needs}

Reply with JSON only: {{"needs": [...], "terms": [...]}}
- "needs": 0 to {max_needs} slugs from the list above, most relevant first. Never invent a slug.
  If nothing fits, return [].
- "terms": up to 6 words the suttas themselves would use for this problem, in English or Pali.
"""


class NeedLabels(BaseModel):
    needs: list[str] = Field(default_factory=list)
    terms: list[str] = Field(default_factory=list)


@dataclass(frozen=True)
class Classification:
    needs: list[str] = field(default_factory=list)
    terms: list[str] = field(default_factory=list)
    fell_back: bool = False


def _describe(need: Need) -> str:
    line = f"- {need.slug}: {need.label} - {need.description}"
    if need.example_phrasings:
        examples = need.example_phrasings[:EXAMPLES_PER_NEED]
        line += " (e.g. " + "; ".join(f'"{p}"' for p in examples) + ")"
    return line


class NeedClassifier:
    def __init__(self, client: Any, needs: list[Need], max_needs: int = 3):
        self._client = client
        self._needs = {n.slug: n for n in needs}
        self._max_needs = max_needs
        self._system = PROMPT.format(
            needs="\n".join(_describe(n) for n in needs), max_needs=max_needs
        )

    def classify(self, question: str) -> Classification:
        messages = [
            {"role": "system", "content": self._system},
            {"role": "user", "content": question},
        ]
        # Reasoning models spend part of this budget before emitting the JSON.
        labels = parse_structured_with_retry(self._client, messages, NeedLabels, max_tokens=1200)
        if labels is None:
            logger.warning("need classifier fell back: no valid reply after a retry")
            return Classification(fell_back=True)
        invented = [s for s in labels.needs if s not in self._needs]
        if invented:
            logger.info("need classifier dropped unknown slugs %s", invented)
        needs = [s for s in dict.fromkeys(labels.needs) if s in self._needs][: self._max_needs]
        own = [t for n in needs for t in self._needs[n].canonical_terms]
        terms = own + labels.terms[:MAX_MODEL_TERMS]
        cleaned = list(dict.fromkeys(t.strip() for t in terms if t.strip()))
        return Classification(needs=needs, terms=cleaned)
