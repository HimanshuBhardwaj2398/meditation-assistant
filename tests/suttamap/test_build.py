import yaml

from evals.corpus import CorpusManifest, ManifestDoc
from suttamap.build import main

SOURCES = [
    {
        "id": "canon",
        "name": "Canon",
        "url": "https://suttacentral.net",
        "licence": "CC0",
        "side": "map",
        "storage": "text_ok",
    },
    {
        "id": "dhammatalks",
        "name": "dt",
        "url": "https://www.dhammatalks.org",
        "licence": "CC BY-NC",
        "side": "eval",
        "storage": "refs_only",
    },
]


def setup(tmp_path, sources=SOURCES, guidance=()):
    data = tmp_path / "suttamap"
    data.mkdir()
    (data / "sources.yaml").write_text(yaml.safe_dump({"sources": list(sources)}))
    (data / "needs.yaml").write_text(
        yaml.safe_dump({"needs": [{"slug": "restlessness", "label": "R", "description": "d"}]})
    )
    (data / "guidance.yaml").write_text(yaml.safe_dump({"guidance": list(guidance)}))
    manifest = tmp_path / "m.json"
    CorpusManifest(
        version="t",
        created_at="t",
        total_chunks=1,
        documents=[
            ManifestDoc(
                document_id=1, title="SN 46.51", sutta_uid="sn46.51", chunk_count=1, chunk_md5="x"
            ),
        ],
    ).save(manifest)
    return ["--data-dir", str(data), "--manifest", str(manifest)]


def test_check_passes_clean_data(tmp_path, capsys):
    assert main(["check", *setup(tmp_path)]) == 0
    assert "checks: OK" in capsys.readouterr().out


def test_every_step_refuses_a_planted_both_sides_source(tmp_path, capsys):
    leak = {
        "id": "dt_map",
        "name": "x",
        "url": "https://dhammatalks.org/y",
        "licence": "x",
        "side": "map",
        "storage": "refs_only",
    }
    assert main(["load", "--dry-run", *setup(tmp_path, sources=[*SOURCES, leak])]) == 1
    assert "both the map and the eval side" in capsys.readouterr().out


def test_guidance_naming_a_sutta_outside_the_corpus_fails(tmp_path, capsys):
    g = {
        "need": "restlessness",
        "sutta_uid": "sn46.99",
        "role": "core",
        "source_id": "canon",
        "quote": "q",
    }
    assert main(["check", *setup(tmp_path, guidance=[g])]) == 1
    assert "sn46.99" in capsys.readouterr().out


def test_load_dry_run_prints_counts_without_a_database(tmp_path, capsys):
    g = {
        "need": "restlessness",
        "sutta_uid": "sn46.51",
        "role": "core",
        "source_id": "canon",
        "quote": "q",
    }
    assert main(["load", "--dry-run", *setup(tmp_path, guidance=[g])]) == 0
    out = capsys.readouterr().out
    assert "would load 2 sources, 1 needs, 1 guidance entries" in out


def test_guidance_without_evidence_fails_the_check(tmp_path, capsys):
    g = {"need": "restlessness", "sutta_uid": "sn46.51", "role": "core", "source_id": "canon"}
    assert main(["check", *setup(tmp_path, guidance=[g])]) == 1
    assert "needs evidence" in capsys.readouterr().out
