"""Alerts page."""

import pandas as pd
import streamlit as st

from streamlit_app.api_client import fetch_json, patch_json

st.set_page_config(page_title="Alerts", layout="wide")
st.title("Alerts")

filter_col1, filter_col2 = st.columns(2)
ack_filter = filter_col1.selectbox(
    "Acknowledgement",
    options=["All", "Unacknowledged", "Acknowledged"],
)
refresh = filter_col2.button("Refresh")

if refresh:
    st.cache_data.clear()

params: dict[str, str | int | bool] = {"limit": 200}
if ack_filter == "Unacknowledged":
    params["acknowledged"] = False
elif ack_filter == "Acknowledged":
    params["acknowledged"] = True

try:
    alerts = fetch_json("/api/v1/alerts", params)
except Exception as exc:
    st.error(f"Cannot reach API: {exc}")
    st.stop()

if not alerts:
    st.info("No alerts found.")
    st.stop()

for alert in alerts:
    with st.expander(f"#{alert['id']} — {alert['severity'].upper()} — {alert['message']}"):
        st.write(f"Created: {alert['created_at']}")
        st.write(f"Acknowledged: {alert['acknowledged']}")
        st.json(alert["payload"])
        if not alert["acknowledged"]:
            if st.button(f"Acknowledge #{alert['id']}", key=f"ack_{alert['id']}"):
                patch_json(f"/api/v1/alerts/{alert['id']}/ack")
                st.success("Alert acknowledged.")
                st.cache_data.clear()
                st.rerun()

st.subheader("Alert Table")
df = pd.DataFrame(alerts)
st.dataframe(df, use_container_width=True)
