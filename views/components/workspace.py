"""Shared visual identity for the corpus workspace."""

import base64
from functools import lru_cache
from html import escape
from pathlib import Path

import streamlit as st

_ASSETS = Path(__file__).resolve().parents[2] / "console"


@lru_cache(maxsize=1)
def _styles() -> str:
    identity = (_ASSETS / "identity.css").read_text(encoding="utf-8")
    workspace = Path(__file__).with_name("workspace.css").read_text(encoding="utf-8")
    art = base64.b64encode((_ASSETS / "foothills.webp").read_bytes()).decode("ascii")
    return f"<style>{identity}\n{workspace}\n:root{{--archive-art:url(data:image/webp;base64,{art})}}</style>"


def style_workspace() -> None:
    st.markdown(_styles(), unsafe_allow_html=True)


def page_heading(title: str, description: str) -> None:
    st.markdown(
        f'<header class="archive-heading"><h1>{escape(title)}</h1>'
        f"<p>{escape(description)}</p></header>",
        unsafe_allow_html=True,
    )
