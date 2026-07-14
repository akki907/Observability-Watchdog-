"""Streamlit dashboard entry point."""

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

st.info("Ensure the FastAPI backend is running on http://localhost:8000")
