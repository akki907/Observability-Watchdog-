"""Anomalies page."""

import pandas as pd
import plotly.express as px
import streamlit as st

from streamlit_app.api_client import fetch_json

st.set_page_config(page_title="Anomalies", layout="wide")
st.title("Anomalies")

try:
    anomalies = fetch_json("/api/v1/anomalies", {"limit": 200})
except Exception as exc:
    st.error(f"Cannot reach API: {exc}")
    st.stop()

if not anomalies:
    st.info("No anomalies detected yet. Ingest logs from the Dashboard.")
    st.stop()

df = pd.DataFrame(anomalies)
df["detected_at"] = pd.to_datetime(df["detected_at"])

fig = px.scatter(
    df,
    x="detected_at",
    y="value",
    color="detector_type",
    size="z_score",
    hover_data=["metric_name", "threshold", "z_score"],
    title="Detected Anomalies",
)
st.plotly_chart(fig, use_container_width=True)
st.dataframe(df, use_container_width=True)
