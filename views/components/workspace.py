"""Shared visual identity for the corpus workspace."""

import base64
from functools import lru_cache
from html import escape
from pathlib import Path

import streamlit as st

_ASSETS = Path(__file__).resolve().parents[2] / "console"


@lru_cache(maxsize=2)
def _styles(lake: bool) -> str:
    identity = (_ASSETS / "identity.css").read_text(encoding="utf-8")
    workspace = Path(__file__).with_name("workspace.css").read_text(encoding="utf-8")
    key, image = ("lake", "bodhi-lake.webp") if lake else ("ridge", "foothills.webp")
    art = base64.b64encode((_ASSETS / image).read_bytes()).decode("ascii")
    return f"<style>{identity}\n{workspace}\n:root{{--{key}:url(data:image/webp;base64,{art})}}</style>"


def style_workspace() -> None:
    lake = st.session_state.view in {"library", "ingest", "queue"}
    st.markdown(_styles(lake), unsafe_allow_html=True)


def page_heading(title: str, description: str) -> None:
    st.markdown(
        f'<header class="archive-heading" data-scene="{escape(st.session_state.view)}">'
        f"<h1>{escape(title)}</h1>"
        f"<p>{escape(description)}</p></header>",
        unsafe_allow_html=True,
    )
