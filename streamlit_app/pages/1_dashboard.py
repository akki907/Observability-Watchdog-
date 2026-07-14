"""Dashboard health overview page."""

from collections import Counter
from datetime import datetime

import pandas as pd
import plotly.express as px
import streamlit as st

from streamlit_app.api_client import fetch_json, post_json

MAX_SPIKE_MARKERS = 10


def _add_spike_markers(fig, anomalies: list[dict], detector_type: str) -> None:
    """Overlay vertical dashed lines at detected anomaly timestamps."""
    filtered = [
        anomaly
        for anomaly in anomalies
        if anomaly.get("detector_type") == detector_type
    ]
    for anomaly in filtered[:MAX_SPIKE_MARKERS]:
        fig.add_vline(
            x=anomaly["detected_at"],
            line_dash="dash",
            line_color="red",
            annotation_text="Spike",
            annotation_position="top right",
        )


st.set_page_config(page_title="Dashboard", layout="wide")
st.title("Dashboard — Health Overview")

col1, col2 = st.columns([3, 1])
with col2:
    if st.button("Generate & Ingest Sample Logs"):
        result = post_json("/api/v1/logs/generate", params={"count": 300})
        st.success(
            f"Ingested {result['parsed_count']} logs, "
            f"{result['anomalies_detected']} anomalies, "
            f"{result['alerts_triggered']} alerts"
        )
        st.cache_data.clear()

try:
    health = fetch_json("/api/v1/health")
    logs = fetch_json("/api/v1/logs", {"limit": 500})
    anomalies = fetch_json("/api/v1/anomalies", {"limit": 50})
    alerts = fetch_json("/api/v1/alerts", {"limit": 50})
except Exception as exc:
    st.error(f"Cannot reach API: {exc}")
    st.stop()

metric_cols = st.columns(4)
metric_cols[0].metric("Total Logs", health["log_count"])
metric_cols[1].metric("Anomalies", health["anomaly_count"])
metric_cols[2].metric("Alerts", health["alert_count"])
metric_cols[3].metric("Unacked Alerts", health["unacknowledged_alerts"])

if not logs:
    st.warning("No logs ingested yet. Click 'Generate & Ingest Sample Logs'.")
    st.stop()

df = pd.DataFrame(logs)
df["timestamp"] = pd.to_datetime(df["timestamp"])

chart_col1, chart_col2 = st.columns(2)

with chart_col1:
    error_df = df.copy()
    error_df["minute"] = error_df["timestamp"].dt.floor("min")
    error_rate = (
        error_df.groupby("minute")
        .apply(lambda g: (g["level"] == "ERROR").mean() * 100, include_groups=False)
        .reset_index(name="error_rate_pct")
    )
    fig_error = px.line(
        error_rate,
        x="minute",
        y="error_rate_pct",
        title="Error Rate Over Time (%)",
    )
    _add_spike_markers(fig_error, anomalies, "error_rate")
    st.plotly_chart(fig_error, use_container_width=True)

with chart_col2:
    latency_df = df.dropna(subset=["latency_ms"]).copy()
    latency_df["minute"] = latency_df["timestamp"].dt.floor("min")
    latency_trend = latency_df.groupby("minute")["latency_ms"].mean().reset_index()
    fig_latency = px.line(
        latency_trend,
        x="minute",
        y="latency_ms",
        title="Average Latency Trend (ms)",
    )
    _add_spike_markers(fig_latency, anomalies, "latency")
    st.plotly_chart(fig_latency, use_container_width=True)

chart_col3, chart_col4 = st.columns(2)

with chart_col3:
    volume = df.groupby(df["timestamp"].dt.floor("min")).size().reset_index(name="count")
    volume.columns = ["minute", "count"]
    fig_volume = px.bar(volume, x="minute", y="count", title="Log Volume")
    st.plotly_chart(fig_volume, use_container_width=True)

with chart_col4:
    severity_counts = Counter(a.get("detector_type", "unknown") for a in anomalies)
    if severity_counts:
        fig_severity = px.pie(
            names=list(severity_counts.keys()),
            values=list(severity_counts.values()),
            title="Anomaly Detector Distribution",
        )
        st.plotly_chart(fig_severity, use_container_width=True)
    else:
        st.info("No anomalies detected yet.")

st.subheader("Active Incident Feed")
if alerts:
    alert_df = pd.DataFrame(alerts)[
        ["id", "severity", "message", "acknowledged", "created_at"]
    ].head(10)
    st.dataframe(alert_df, use_container_width=True)
else:
    st.info("No active alerts.")
