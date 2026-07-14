"""Log explorer page."""

import pandas as pd
import streamlit as st

from streamlit_app.api_client import fetch_json

st.set_page_config(page_title="Log Explorer", layout="wide")
st.title("Log Explorer")

col1, col2, col3, col4 = st.columns(4)
service = col1.text_input("Service")
level = col2.selectbox("Level", ["", "DEBUG", "INFO", "WARN", "ERROR"])
source_format = col3.selectbox("Source Format", ["", "generic", "k8s", "cloudwatch", "azure"])
search = col4.text_input("Search message")

limit = st.slider("Limit", min_value=10, max_value=500, value=100)

params = {"limit": limit}
if service:
    params["service"] = service
if level:
    params["level"] = level
if source_format:
    params["source_format"] = source_format
if search:
    params["search"] = search

try:
    logs = fetch_json("/api/v1/logs", params)
except Exception as exc:
    st.error(f"Cannot reach API: {exc}")
    st.stop()

if not logs:
    st.info("No logs match your filters.")
    st.stop()

df = pd.DataFrame(logs)
df["timestamp"] = pd.to_datetime(df["timestamp"])
if "source_format" not in df.columns:
    df["source_format"] = "generic"

display_columns = [
    "timestamp",
    "source_format",
    "level",
    "service",
    "message",
    "latency_ms",
    "status_code",
    "trace_id",
]
st.dataframe(df[display_columns], use_container_width=True)
