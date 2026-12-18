"""A disposable pgvector schema for the map's raw-SQL reads. Never point it at Neon."""

import os
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, make_url, text

import db.database as database_module
from config.settings import DatabaseSettings
from db.database import Database
from db.schema import Base

# The columns of langchain's legacy PGVector tables, as they are on Neon.
LANGCHAIN_TABLES = """
CREATE TABLE langchain_pg_collection (uuid uuid PRIMARY KEY, name varchar, cmetadata json);
CREATE TABLE langchain_pg_embedding (
    uuid uuid PRIMARY KEY,
    collection_id uuid REFERENCES langchain_pg_collection(uuid) ON DELETE CASCADE,
    embedding vector, document varchar, cmetadata jsonb, custom_id varchar)
"""


@pytest.fixture
def pg(monkeypatch):
    url = os.environ.get("INGESTION_TEST_POSTGRES_URL")
    if not url:
        pytest.skip("Set INGESTION_TEST_POSTGRES_URL to a disposable pgvector test database")
    admin = create_engine(url)
    schema = f"suttamap_test_{uuid4().hex}"
    with admin.begin() as connection:
        connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    isolated = make_url(url).update_query_dict({"options": f"-csearch_path={schema},public"})
    db = Database(DatabaseSettings(url=isolated.render_as_string(hide_password=False)))
    try:
        # checkfirst=False: a same-named table in public must not stop these being made
        # here, or the test would write into public instead of its own schema.
        Base.metadata.create_all(db.engine, checkfirst=False)
        with db.engine.begin() as connection:
            for statement in LANGCHAIN_TABLES.split(";"):
                if statement.strip():
                    connection.execute(text(statement))
        monkeypatch.setattr(database_module, "_default_database", db)
        yield db
    finally:
        db.engine.dispose()
        with admin.begin() as connection:
            connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        admin.dispose()
