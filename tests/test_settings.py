"""Tests for settings compatibility behaviors."""

import pytest

from config.settings import (
    ChunkingSettings,
    DatabaseSettings,
    LLMSettings,
    Settings,
    SuttaMapSettings,
)


def test_llm_settings_defaults(monkeypatch):
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    monkeypatch.delenv("LLM_MODEL", raising=False)

    settings = LLMSettings()

    assert settings.provider == "groq"
    assert settings.model is None
    assert settings.ollama_base_url == "http://localhost:11434"


def test_llm_settings_reject_unknown_provider(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "bogus_provider")

    with pytest.raises(ValueError, match="Unknown LLM_PROVIDER"):
        LLMSettings()


def test_llm_settings_ollama_url_legacy_alias(monkeypatch):
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://gpu-box:11434")

    settings = LLMSettings()

    assert settings.ollama_base_url == "http://gpu-box:11434"


def test_chunking_settings_enforce_max_greater_than_min_when_built_directly():
    """The invariant must live on ChunkingSettings itself, not only on the parent."""
    with pytest.raises(ValueError):
        ChunkingSettings(max_size=100, min_size=200)


def test_db_url_native_env_name_still_works(monkeypatch):
    """Guard for the AliasChoices swap: DB_URL (the prefixed name) must keep working."""
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("DB_URL", "postgresql://u:p@localhost/native")

    settings = DatabaseSettings()

    assert settings.url == "postgresql://u:p@localhost/native"


def test_settings_accepts_release_as_debug_false(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@localhost/testdb")
    monkeypatch.setenv("DEBUG", "release")
    settings = Settings()

    assert settings.debug is False


def test_settings_accepts_development_as_debug_true(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@localhost/testdb")
    monkeypatch.setenv("DEBUG", "development")
    settings = Settings()

    assert settings.debug is True


def test_langfuse_settings_detect_when_configured(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@localhost/testdb")
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "pk-lf-demo")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "sk-lf-demo")
    settings = Settings()

    assert settings.langfuse.is_configured is True


def test_vector_collection_name_defaults_to_buddhist_texts(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@localhost/testdb")
    settings = Settings()

    assert settings.vector.collection_name == "buddhist_texts"


def test_is_remote_true_for_neon_host():
    """Neon (managed Postgres) must be treated as remote: needs TLS + resilient pooling."""
    settings = DatabaseSettings(
        url="postgresql://u:p@ep-cool-name-123456-pooler.ap-south-1.aws.neon.tech/neondb?sslmode=require"
    )

    assert settings.is_remote is True


def test_is_remote_true_for_supabase_host():
    """Any cloud host counts as remote, not just Neon."""
    settings = DatabaseSettings(
        url="postgresql://u:p@aws-1-ap-south-1.pooler.supabase.com:5432/postgres"
    )

    assert settings.is_remote is True


def test_is_remote_false_for_localhost():
    """Local dev databases stay on the plain (no-SSL) connection path."""
    settings = DatabaseSettings(url="postgresql://u:p@localhost:5432/journalling_dev")

    assert settings.is_remote is False


def _no_suttamap_env(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)  # no .env here
    for name in (
        "ENABLED",
        "CARD_COLLECTION",
        "CLASSIFIER_MODEL",
        "CANDIDATE_SUTTAS",
        "CHANNEL_DEPTH",
    ):
        monkeypatch.delenv(f"SUTTAMAP_{name}", raising=False)


def test_suttamap_settings_defaults(monkeypatch, tmp_path):
    _no_suttamap_env(monkeypatch, tmp_path)
    s = SuttaMapSettings()
    assert s.enabled is False
    assert s.card_collection == "sutta_cards"
    assert s.classifier_model is None
    assert (s.candidate_suttas, s.channel_depth) == (20, 30)


def test_suttamap_settings_read_the_environment(monkeypatch, tmp_path):
    _no_suttamap_env(monkeypatch, tmp_path)
    monkeypatch.setenv("SUTTAMAP_ENABLED", "true")
    monkeypatch.setenv("SUTTAMAP_CLASSIFIER_MODEL", "groq/openai/gpt-oss-20b")
    s = SuttaMapSettings()
    assert s.enabled is True and s.classifier_model == "groq/openai/gpt-oss-20b"


def test_suttamap_classifier_model_needs_a_provider(monkeypatch, tmp_path):
    _no_suttamap_env(monkeypatch, tmp_path)
    monkeypatch.setenv("SUTTAMAP_CLASSIFIER_MODEL", "llama3")
    with pytest.raises(ValueError, match="provider/model"):
        SuttaMapSettings()
