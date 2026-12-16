"""Render the tools that still use Streamlit in one persistent session."""

import streamlit as st

from views import (
    browse,
    ingest,
    queue,
    stats,
    validation,
)
from views.components.workspace import style_workspace

st.set_page_config(layout="wide")
st.session_state.setdefault("processing_status", {})

pages = {
    "ingest": ingest.render,
    "library": browse.render,
    "queue": queue.render,
    "statistics": stats.render,
    "validation": validation.render,
}

# The React sidebar owns browser history. Switching tools reruns Streamlit in
# place so navigation preserves form state.
navigation = st.components.v2.component(
    "workspace_navigation",
    js="""
    export default function({ data, setTriggerValue }) {
        function receive(event) {
            if (event.source !== window.parent || event.origin !== location.origin) return;
            if (event.data?.type !== "workspace-view") return;
            const { view, documentId } = event.data;
            if (view !== data.view || (documentId && documentId !== data.documentId)) {
                setTriggerValue("navigate", {view, documentId});
            }
        }
        window.addEventListener("message", receive);
        window.parent.postMessage({ type: "workspace-ready", documentId: data.documentId }, location.origin);
        return () => window.removeEventListener("message", receive);
    }
    """,
)


def change_view() -> None:
    target = st.session_state.navigation.navigate
    if target.get("view") in pages:
        st.session_state.view = target["view"]
        if target["view"] == "library" and isinstance(target.get("documentId"), int):
            st.session_state.selected_doc_id = target["documentId"]


st.session_state.setdefault("view", st.query_params.get("view", "ingest"))
navigation(
    key="navigation",
    data={
        "view": st.session_state.view,
        "documentId": st.session_state.get("selected_doc_id"),
    },
    on_navigate_change=change_view,
)
style_workspace()
pages.get(st.session_state.view, ingest.render)()
