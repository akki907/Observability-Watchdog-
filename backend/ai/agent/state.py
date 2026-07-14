"""LangGraph agent state definition."""

from typing import Annotated, Any, TypedDict

from langgraph.graph.message import add_messages


class AgentState(TypedDict):
    """State passed between LangGraph nodes."""

    messages: Annotated[list, add_messages]
    anomaly_context: dict[str, Any]
    related_logs: list[dict[str, Any]]
    tool_trace: list[dict[str, Any]]
    iterations: int
    max_iterations: int
    final_output: dict[str, Any] | None
