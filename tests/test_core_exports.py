"""The core package facade must export the full exception hierarchy.

If a facade exists, it must be complete — otherwise consumers split
between `from core import X` and `from core.exceptions import X` and the
facade stops being the single door it pretends to be.
"""


def test_all_public_exceptions_importable_from_core():
    from core import (
        CollectionError,
        DatabaseConnectionError,
        DuplicateDocumentError,
        EmbeddingSyncError,
        MeditationDBError,
        VectorStoreError,
    )

    for exc in (
        CollectionError,
        DatabaseConnectionError,
        DuplicateDocumentError,
        EmbeddingSyncError,
        VectorStoreError,
    ):
        assert issubclass(exc, MeditationDBError)


def test_sutta_map_errors_importable_from_core():
    from core import MeditationDBError, SuttaMapCheckError, SuttaMapError

    assert issubclass(SuttaMapError, MeditationDBError)
    assert issubclass(SuttaMapCheckError, SuttaMapError)

    error = SuttaMapCheckError(["source 'x' is listed twice", "need 'y' is defined twice"])
    assert error.problems == ["source 'x' is listed twice", "need 'y' is defined twice"]
    assert "source 'x' is listed twice" in str(error)
