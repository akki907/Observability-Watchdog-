"""Streamlit dashboard entry point."""

import os

import streamlit as st

st.set_page_config(
    page_title="Observability Watchdog",
    page_icon="🛡️",
    layout="wide",
)

st.title("Observability Watchdog")
st.markdown(
    """
Welcome to the **Intelligent Observability & Event Watchdog** dashboard.

Use the sidebar to navigate:
- **Dashboard** — system health overview
- **Log Explorer** — search and filter logs
- **Anomalies** — detected statistical anomalies
- **Alerts** — alert history and acknowledgement
- **Incidents** — AI-assisted incident reports
"""
)

api_base_url = os.getenv("API_BASE_URL", "http://localhost:8000")
st.info(f"FastAPI backend: {api_base_url}")
