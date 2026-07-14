"""Incident reports page."""

import json

import pandas as pd
import streamlit as st

from streamlit_app.api_client import fetch_json

st.set_page_config(page_title="Incidents", layout="wide")
st.title("Incident Reports")

try:
    incidents = fetch_json("/api/v1/incidents", {"limit": 100})
except Exception as exc:
    st.error(f"Cannot reach API: {exc}")
    st.stop()

if not incidents:
    st.info("No incidents generated yet.")
    st.stop()

for incident in incidents:
    with st.container(border=True):
        source = incident.get("analysis_source", "rule")
        badge = "Gemini Agent" if source == "agent" else "Rule-based"
        st.subheader(f"Incident #{incident['id']} — {incident['severity'].upper()}")
        st.caption(
            f"{badge} | Confidence: {incident['confidence']:.0%} | "
            f"Anomaly ID: {incident['anomaly_id']}"
        )
        st.markdown(f"**Summary:** {incident['summary']}")
        st.markdown(f"**Likely Root Cause:** {incident['root_cause']}")
        recommendations = json.loads(incident["recommendations"])
        st.markdown("**Recommended Next Steps:**")
        for step in recommendations:
            st.markdown(f"- {step}")

        agent_trace_raw = incident.get("agent_trace", "[]")
        agent_trace = json.loads(agent_trace_raw) if agent_trace_raw else []
        if agent_trace:
            with st.expander("Agent investigation trace"):
                for step in agent_trace:
                    st.json(step)

st.subheader("Incident Table")
df = pd.DataFrame(incidents)
st.dataframe(df, use_container_width=True)
