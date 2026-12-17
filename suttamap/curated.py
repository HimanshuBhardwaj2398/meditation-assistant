"""Curated map data. YAML in git is the source of truth; the tables are a rebuildable cache.

Each file in data/suttamap/ holds one top-level key named after the file:
sources.yaml (required), needs.yaml, guidance.yaml and sequences.yaml (optional).
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal, Optional

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from core.exceptions import SuttaMapError

Side = Literal["map", "eval"]
Storage = Literal["text_ok", "refs_only"]
Role = Literal["core", "supporting", "advanced", "caution"]

FILES = ("sources", "needs", "guidance", "sequences")
SLUG = r"^[a-z0-9_]+$"


class _Strict(BaseModel):
    # A misspelt key in hand-written YAML must fail loudly, not vanish.
    model_config = ConfigDict(extra="forbid")


class Source(_Strict):
    id: str = Field(pattern=SLUG)
    name: str
    url: str
    licence: str
    author: Optional[str] = None
    tradition: Optional[str] = None
    side: Side
    storage: Storage


class Need(_Strict):
    slug: str = Field(pattern=SLUG)
    label: str
    description: str
    parent: Optional[str] = None
    example_phrasings: list[str] = Field(default_factory=list)
    canonical_terms: list[str] = Field(default_factory=list)


class GuidanceEntry(_Strict):
    need: str
    sutta_uid: str
    role: Role
    source_id: str
    note: str = ""
    # Evidence (design: "Where the map's content comes from"); one of the two is required.
    cited_as: Optional[str] = None  # the citation exactly as a teacher source prints it
    quote: Optional[str] = None  # a short line from this sutta, for the canon's own prescriptions


class SequenceDef(_Strict):
    id: str = Field(pattern=SLUG)
    source_id: str
    steps: list[str] = Field(min_length=2)
    note: str = ""


class CuratedData(_Strict):
    sources: list[Source]
    needs: list[Need] = Field(default_factory=list)
    guidance: list[GuidanceEntry] = Field(default_factory=list)
    sequences: list[SequenceDef] = Field(default_factory=list)


def load_curated(directory: str | Path) -> CuratedData:
    """Read and validate the curated files in ``directory``."""
    directory = Path(directory)
    raw: dict[str, list] = {}
    for name in FILES:
        path = directory / f"{name}.yaml"
        if not path.exists():
            if name == "sources":
                raise SuttaMapError(f"{path} is missing: every map needs its source list")
            continue
        try:
            content = yaml.safe_load(path.read_text()) or {}
        except yaml.YAMLError as exc:
            raise SuttaMapError(f"{path} is not valid YAML: {exc}") from exc
        if not isinstance(content, dict) or set(content) != {name}:
            raise SuttaMapError(f"{path} must hold exactly one top-level key, {name!r}")
        raw[name] = content[name] or []
    try:
        return CuratedData.model_validate(raw)
    except ValidationError as exc:
        raise SuttaMapError(f"curated data in {directory} is invalid:\n{exc}") from exc
