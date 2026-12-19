"""Curated YAML -> validated models."""

import pytest
import yaml

from core.exceptions import SuttaMapError
from suttamap.curated import load_curated

SOURCE = {
    "id": "canon",
    "name": "The suttas' own prescriptions",
    "url": "https://suttacentral.net",
    "licence": "CC0 1.0",
    "side": "map",
    "storage": "text_ok",
}


def write(directory, name, payload):
    (directory / f"{name}.yaml").write_text(yaml.safe_dump(payload, allow_unicode=True))


def test_sources_alone_load_with_empty_optional_files(tmp_path):
    write(tmp_path, "sources", {"sources": [SOURCE]})
    data = load_curated(tmp_path)
    assert [s.id for s in data.sources] == ["canon"]
    assert data.needs == [] and data.guidance == [] and data.sequences == []


def test_missing_sources_file_is_an_error(tmp_path):
    with pytest.raises(SuttaMapError, match="sources.yaml is missing"):
        load_curated(tmp_path)


def test_a_misspelt_field_is_rejected(tmp_path):
    write(tmp_path, "sources", {"sources": [{**SOURCE, "licens": "typo"}]})
    with pytest.raises(SuttaMapError, match="invalid"):
        load_curated(tmp_path)


def test_a_file_must_hold_its_own_key(tmp_path):
    write(tmp_path, "sources", {"source": [SOURCE]})
    with pytest.raises(SuttaMapError, match="exactly one top-level key"):
        load_curated(tmp_path)


def test_guidance_role_must_be_known(tmp_path):
    write(tmp_path, "sources", {"sources": [SOURCE]})
    bad = {
        "need": "restlessness",
        "sutta_uid": "sn46.51",
        "role": "must-read",
        "source_id": "canon",
    }
    write(tmp_path, "guidance", {"guidance": [bad]})
    with pytest.raises(SuttaMapError, match="invalid"):
        load_curated(tmp_path)


def test_the_seeded_source_list_loads_and_holds_thanissaro_out():
    data = load_curated("data/suttamap")
    sides = {s.id: s.side for s in data.sources}
    assert sides["dhammatalks"] == "eval"
    assert sides["suttacentral"] == "map"
