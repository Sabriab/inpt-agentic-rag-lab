"""Streamlit chat UI for the RAG pipeline.

Two modes, chosen by configuration only:
- standalone (default): calls the ragkit pipeline in-process (Qdrant + LLM directly);
- frontend: if RAG_API_URL is set, calls the FastAPI backend over HTTP.

Local run:  uv run streamlit run apps/streamlit/streamlit_app.py
Configuration comes from environment variables / .env, or from Streamlit secrets
(.streamlit/secrets.toml locally, the "Secrets" panel on Streamlit Community Cloud).
"""

from __future__ import annotations

import os

import streamlit as st


def load_secrets_into_env() -> None:
    try:
        for key, value in st.secrets.items():
            if isinstance(value, (str, int, float, bool)):
                os.environ.setdefault(key, str(value))
    except FileNotFoundError:  # no secrets.toml: rely on the environment / .env
        pass


load_secrets_into_env()
API_URL = os.environ.get("RAG_API_URL", "").rstrip("/")


@st.cache_resource
def get_pipeline():
    from ragkit.config import Settings
    from ragkit.rag import RAGPipeline

    return RAGPipeline(Settings.from_env())


def ask(question: str, k: int, mode: str) -> dict:
    if API_URL:
        import httpx

        headers = {"X-API-Key": os.environ["API_KEY"]} if os.environ.get("API_KEY") else {}
        r = httpx.post(f"{API_URL}/ask", json={"query": question, "k": k, "mode": mode},
                       headers=headers, timeout=120)
        r.raise_for_status()
        return r.json()
    result = get_pipeline().answer(question, k=k, mode=mode).to_dict()
    if os.environ.get("LANGFUSE_PUBLIC_KEY"):
        from langfuse import get_client

        get_client().flush()
    return result


st.set_page_config(page_title="Assistant RAG", page_icon=":mag:")
st.title("Assistant de connaissances techniques")
with st.sidebar:
    mode = st.radio("Recherche", ["hybrid", "dense", "sparse"], horizontal=True)
    k = st.slider("Passages (k)", 1, 10, 4)
    st.caption(f"Backend : {'API ' + API_URL if API_URL else 'in-process (ragkit)'}")

if "history" not in st.session_state:
    st.session_state.history = []

for turn in st.session_state.history:
    st.chat_message(turn["role"]).markdown(turn["content"])

if question := st.chat_input("Posez une question sur la documentation…"):
    st.chat_message("user").markdown(question)
    with st.chat_message("assistant"):
        with st.spinner("Recherche et génération…"):
            try:
                result = ask(question, k, mode)
            except Exception as exc:
                st.error(f"Erreur : {type(exc).__name__}: {exc}")
                st.stop()
        st.markdown(result["answer"])
        with st.expander("Sources"):
            for s in result["sources"]:
                st.markdown(f"**[{s['rank']}] {s['source']}** — score {s['score']}")
                st.caption(s["text"][:500])
        st.caption(f"Temps (ms) : {result['timings_ms']} · Tokens : {result['usage']}")
    st.session_state.history += [{"role": "user", "content": question},
                                 {"role": "assistant", "content": result["answer"]}]
