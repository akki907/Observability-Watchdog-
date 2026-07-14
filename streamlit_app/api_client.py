"""Shared Streamlit API client utilities."""

import os
from typing import Any

import httpx
import streamlit as st

DEFAULT_API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000")


@st.cache_data(ttl=30)
def fetch_json(path: str, params: dict[str, Any] | None = None) -> Any:
    """Fetch JSON from the FastAPI backend."""
    url = f"{DEFAULT_API_BASE_URL}{path}"
    response = httpx.get(url, params=params or {}, timeout=10.0)
    response.raise_for_status()
    return response.json()


def post_json(
    path: str,
    json_body: dict[str, Any] | None = None,
    params: dict[str, Any] | None = None,
) -> Any:
    """POST JSON to the FastAPI backend."""
    url = f"{DEFAULT_API_BASE_URL}{path}"
    response = httpx.post(url, json=json_body, params=params or {}, timeout=30.0)
    response.raise_for_status()
    return response.json()


def patch_json(path: str) -> Any:
    """PATCH request to the FastAPI backend."""
    url = f"{DEFAULT_API_BASE_URL}{path}"
    response = httpx.patch(url, timeout=10.0)
    response.raise_for_status()
    return response.json()
