"""Export the public SuttaCentral translations for the standalone Pages reader."""

import gzip
import json
import re
from pathlib import Path

import psycopg2

from config.settings import DatabaseSettings

OUTPUT = Path(__file__).resolve().parents[1] / "console/.generated/reader.bin"


def export() -> None:
    # Select only public text and bibliographic fields. Keep all application data,
    # including user queries and ingestion state, out of this export.
    with psycopg2.connect(DatabaseSettings().url, connect_timeout=15) as db:
        db.set_session(readonly=True)
        with db.cursor() as cursor:
            cursor.execute("""
                SELECT doc_metadata->>'uid', doc_metadata->>'nikaya', title, markdown
                FROM documents
                WHERE status = 'completed'
                  AND doc_metadata->>'source' = 'suttacentral'
                  AND doc_metadata->>'lang' = 'en'
                  AND doc_metadata->>'author_uid' = 'sujato'
                ORDER BY doc_metadata->>'uid'
            """)
            rows = cursor.fetchall()

    texts = []
    seen = set()
    for uid, collection, title, body in rows:
        if not re.fullmatch(r"[a-z]+[0-9]+([.-][0-9]+)*", uid) or uid in seen:
            raise ValueError("Missing, invalid or duplicated SuttaCentral identifier")
        if not uid.startswith(collection) or not title or not body.strip():
            raise ValueError(f"Incomplete text: {uid}")
        seen.add(uid)
        texts.append(dict(uid=uid, collection=collection, title=title, body=body))
    if not texts:
        raise ValueError("Empty public corpus")
    data = json.dumps(texts, ensure_ascii=False, separators=(",", ":")).encode()
    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_bytes(gzip.compress(data, mtime=0))
    print(f"Exported {len(texts):,} public translations, {OUTPUT.stat().st_size:,} bytes")


if __name__ == "__main__":
    export()
