"""
Ingest New Document page.

Provides UI for adding new meditation texts to the database.
"""

import tempfile
import time
from pathlib import Path

import streamlit as st

from core.interfaces import StageName, StageStatus
from db.crud import get_all_collections
from db.database import session_scope
from services.ingestion_service import ingest_document
from views.components.workspace import page_heading


def render():
    """Render the document ingestion page."""
    page_heading(
        "Add a document",
        "Bring a web page or PDF into your meditation corpus.",
    )

    st.subheader("Document source")
    source_type = st.radio(
        "Source type",
        ["URL", "Upload File"],
        horizontal=True,
        format_func=lambda option: "Web address" if option == "URL" else "PDF upload",
        label_visibility="collapsed",
    )

    source = None
    uploaded_file = None
    if source_type == "URL":
        source = st.text_input(
            "Document URL", placeholder="https://suttacentral.net/mn10/en/sujato"
        )
    else:
        uploaded_file = st.file_uploader("PDF file", type=["pdf"])

    title = st.text_input("Document title", placeholder="e.g., The Foundations of Mindfulness")
    with st.expander("Optional document details"):
        col1, col2 = st.columns(2)
        with col1:
            doc_type = st.selectbox(
                "Document type",
                [
                    "",
                    "ancient_text",
                    "scientific_paper",
                    "lecture",
                    "commentary",
                    "modern_teaching",
                ],
                format_func=lambda value: (
                    value.replace("_", " ").capitalize() if value else "Select a type"
                ),
            )
            category = st.text_input("Category", placeholder="e.g., Buddhism")
        with col2:
            description = st.text_area("Description", placeholder="Summarize the text", height=100)
            tags_input = st.text_input(
                "Tags", placeholder="mindfulness, vipassana", help="Separate tags with commas."
            )

    # Parse tags
    tags = [t.strip() for t in tags_input.split(",")] if tags_input else []

    # Collection selection
    st.markdown("---")
    col_header, col_refresh = st.columns([3, 1])
    with col_header:
        st.subheader("Collection")
    with col_refresh:
        if st.button("Refresh", key="refresh_collections"):
            st.session_state.pop("collections_cache", None)
            st.session_state.pop("collections_error", None)
            st.rerun()

    # Fetch existing collections (cached to avoid repeated DB calls on every render)
    # Only cache successful fetches - failed fetches can be retried with refresh button
    if "collections_cache" not in st.session_state:
        try:
            with session_scope() as session:
                st.session_state.collections_cache = get_all_collections(session)
                st.session_state.pop("collections_error", None)  # Clear any previous error
        except Exception as e:
            st.session_state.collections_error = str(e)
            st.session_state.collections_cache = None  # Don't cache empty on failure

    # Show error if fetch failed
    if st.session_state.get("collections_error"):
        st.warning(
            "Collections could not be loaded. Refresh to retry or enter a collection name below."
        )

    existing_collections = st.session_state.get("collections_cache") or []

    # Add "Create New" option
    collection_options = existing_collections + ["+ Create New Collection"]

    selected_option = st.selectbox(
        "Embedding collection",
        collection_options,
        index=0 if existing_collections else len(collection_options) - 1,
        help="Choose an existing collection or create a new one",
    )

    # Show text input if creating new collection
    if selected_option == "+ Create New Collection":
        new_collection_name = st.text_input(
            "New collection name",
            placeholder="e.g., Buddhist Discourses, Research Papers",
            help="Enter a name for the new collection (no spaces recommended)",
        )
        collection_name = new_collection_name.strip() if new_collection_name else ""
    else:
        collection_name = selected_option

    if st.button("Start ingestion", type="primary"):
        # Validate inputs
        if source_type == "URL" and not source:
            st.error("Please provide a source URL")
        elif source_type == "Upload File" and not uploaded_file:
            st.error("Please upload a PDF file")
        elif not title:
            st.error("Please provide a title")
        elif not collection_name:
            st.error("Please select or create a collection")
        else:
            with st.status("Processing document...", expanded=True) as status_container:
                stage_labels = {
                    StageName.PARSING: "Parsing",
                    StageName.CHUNKING: "Chunking",
                    StageName.EMBEDDING: "Embedding",
                    StageName.DATABASE_PERSISTENCE: "Persistence",
                }
                stage_placeholders = {}
                for stage_name in StageName:
                    stage_placeholders[stage_name] = st.empty()
                    stage_placeholders[stage_name].markdown(
                        f"⏳ **{stage_labels[stage_name]}** - Pending"
                    )

                log_placeholder = st.empty()
                log_lines = []
                stage_start_times = {}

                def on_stage_update(stage_name, stage_status):
                    label = stage_labels.get(stage_name, stage_name.replace("_", " ").title())

                    if stage_name not in stage_placeholders:
                        stage_placeholders[stage_name] = st.empty()

                    if stage_status == StageStatus.RUNNING:
                        stage_start_times[stage_name] = time.time()
                        stage_placeholders[stage_name].markdown(f"🔄 **{label}** - Running...")
                        log_lines.append(f"[{label}] Started")
                    elif stage_status == StageStatus.COMPLETED:
                        elapsed = time.time() - stage_start_times.get(stage_name, time.time())
                        stage_placeholders[stage_name].markdown(
                            f"✅ **{label}** - Complete ({elapsed:.1f}s)"
                        )
                        log_lines.append(f"[{label}] Completed in {elapsed:.1f}s")
                    elif stage_status == StageStatus.FAILED:
                        elapsed = time.time() - stage_start_times.get(stage_name, time.time())
                        stage_placeholders[stage_name].markdown(
                            f"❌ **{label}** - Failed ({elapsed:.1f}s)"
                        )
                        log_lines.append(f"[{label}] FAILED after {elapsed:.1f}s")

                    log_placeholder.code("\n".join(log_lines), language="text")

                try:
                    # Handle uploaded file by saving to temp location
                    if uploaded_file is not None:
                        suffix = Path(uploaded_file.name).suffix
                        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
                            tmp.write(uploaded_file.getbuffer())
                            source = tmp.name

                    result = ingest_document(
                        source=source,
                        title=title,
                        description=description,
                        doc_type=doc_type,
                        category=category,
                        tags=tags,
                        collection_name=collection_name,
                        on_stage_update=on_stage_update,
                    )
                    st.session_state.ingestion_result = result
                    # Clear collections cache so new collection appears
                    st.session_state.pop("collections_cache", None)

                    if result.get("already_completed"):
                        status_container.update(label="Already in the corpus", state="complete")
                    elif result.get("success"):
                        status_container.update(label="Processing complete!", state="complete")
                    else:
                        status_container.update(label="Processing failed", state="error")
                except Exception as e:
                    status_container.update(label="Processing failed", state="error")
                    st.error(f"Ingestion failed: {str(e)}")

    # Show results
    if st.session_state.get("ingestion_result"):
        result = st.session_state.ingestion_result

        st.markdown("---")
        st.subheader("Ingestion Results")

        if result.get("already_completed"):
            st.info(
                f"Already in the corpus as document {result.get('document_id')} "
                f"({result.get('chunk_count')} chunks); nothing was processed. "
                "Use Reprocess in the document library to rebuild it."
            )
        elif result.get("success"):
            st.success("Document successfully ingested!")

            col1, col2, col3 = st.columns(3)
            col1.metric("Document ID", result.get("document_id"))
            col2.metric("Chunks Created", result.get("chunk_count"))
            col3.metric("Status", "Completed")

        else:
            st.error("Ingestion failed")

        # Stage details
        with st.expander("Pipeline Stage Details"):
            stages = result.get("stage_results", {})
            for stage_name, status in stages.items():
                icon = "+" if status == "completed" else "x"
                st.write(f"{icon} **{stage_name.replace('_', ' ').title()}**: {status}")

            if result.get("errors"):
                st.error("Errors:")
                for stage, error in result["errors"].items():
                    st.write(f"- {stage}: {error}")
