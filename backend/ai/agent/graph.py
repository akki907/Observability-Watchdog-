"""LangGraph incident investigation graph."""

import json
from typing import Any, Literal

import structlog
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.graph import END, StateGraph
from langgraph.prebuilt import ToolNode
from sqlalchemy.orm import Session

from backend.ai.agent.prompts import FINALIZE_PROMPT, INCIDENT_AGENT_SYSTEM_PROMPT
from backend.ai.agent.schemas import IncidentAnalysisOutput
from backend.ai.agent.state import AgentState
from backend.ai.agent.tools import create_agent_tools
from backend.app.config import Settings, get_settings

logger = structlog.get_logger(__name__)


def _build_anomaly_context(anomaly: Any, result: Any) -> dict[str, Any]:
    """Serialize anomaly and detection result for tools and prompts."""
    return {
        "anomaly_id": anomaly.id,
        "detector_type": result.detector_type,
        "metric_name": result.metric_name,
        "value": result.value,
        "threshold": result.threshold,
        "z_score": result.z_score,
        "window_start": result.window_start.isoformat(),
        "window_end": result.window_end.isoformat(),
    }


def _format_related_logs(related_entries: list[Any]) -> list[dict[str, Any]]:
    """Convert parsed log entries to serializable dicts."""
    return [
        {
            "timestamp": entry.timestamp.isoformat(),
            "level": entry.level,
            "service": entry.service,
            "message": entry.message,
            "latency_ms": entry.latency_ms,
            "status_code": entry.status_code,
            "trace_id": entry.trace_id,
        }
        for entry in related_entries
    ]


def _extract_tool_trace(messages: list[Any]) -> list[dict[str, Any]]:
    """Build tool trace from LangChain message history."""
    trace: list[dict[str, Any]] = []
    for message in messages:
        if isinstance(message, AIMessage) and message.tool_calls:
            for tool_call in message.tool_calls:
                trace.append(
                    {
                        "type": "tool_call",
                        "name": tool_call.get("name"),
                        "args": tool_call.get("args"),
                    }
                )
        elif isinstance(message, ToolMessage):
            content = message.content
            if not isinstance(content, str):
                content = str(content)
            trace.append(
                {
                    "type": "tool_result",
                    "name": message.name,
                    "content": content[:500],
                }
            )
    return trace


def build_incident_graph(
    session: Session,
    anomaly_context: dict[str, Any],
    settings: Settings | None = None,
):
    """Compile the LangGraph incident investigation workflow."""
    config = settings or get_settings()
    tools = create_agent_tools(session, anomaly_context)
    llm = ChatGoogleGenerativeAI(
        model=config.gemini_model,
        google_api_key=config.resolved_gemini_api_key,
        temperature=0.2,
    )
    llm_with_tools = llm.bind_tools(tools)
    structured_llm = llm.with_structured_output(IncidentAnalysisOutput)
    tool_node = ToolNode(tools)

    def prepare_context(state: AgentState) -> dict[str, Any]:
        """Seed the conversation with anomaly and related log context."""
        context_json = json.dumps(state["anomaly_context"], indent=2)
        logs_json = json.dumps(state["related_logs"][:15], indent=2)
        user_message = (
            "Investigate this anomaly and determine root cause.\n\n"
            f"Anomaly context:\n{context_json}\n\n"
            f"Sample related logs:\n{logs_json}\n\n"
            "Use tools as needed, then provide your assessment."
        )
        return {
            "messages": [
                SystemMessage(content=INCIDENT_AGENT_SYSTEM_PROMPT),
                HumanMessage(content=user_message),
            ]
        }

    def agent_node(state: AgentState) -> dict[str, Any]:
        """Invoke Gemini with tool-calling capability."""
        response = llm_with_tools.invoke(state["messages"])
        return {
            "messages": [response],
            "iterations": state.get("iterations", 0) + 1,
        }

    def finalize(state: AgentState) -> dict[str, Any]:
        """Produce structured incident output from investigation messages."""
        messages = list(state["messages"]) + [HumanMessage(content=FINALIZE_PROMPT)]
        output: IncidentAnalysisOutput = structured_llm.invoke(messages)
        trace = _extract_tool_trace(state["messages"])
        return {
            "final_output": output.model_dump(),
            "tool_trace": trace,
            "messages": [AIMessage(content=output.model_dump_json())],
        }

    def should_continue(state: AgentState) -> Literal["tools", "finalize"]:
        """Route to tools or finalize based on tool calls and iteration limit."""
        if state.get("iterations", 0) >= state.get("max_iterations", 5):
            return "finalize"
        last_message = state["messages"][-1]
        if isinstance(last_message, AIMessage) and last_message.tool_calls:
            return "tools"
        return "finalize"

    graph = StateGraph(AgentState)
    graph.add_node("prepare_context", prepare_context)
    graph.add_node("agent", agent_node)
    graph.add_node("tools", tool_node)
    graph.add_node("finalize", finalize)

    graph.set_entry_point("prepare_context")
    graph.add_edge("prepare_context", "agent")
    graph.add_conditional_edges(
        "agent",
        should_continue,
        {"tools": "tools", "finalize": "finalize"},
    )
    graph.add_edge("tools", "agent")
    graph.add_edge("finalize", END)

    return graph.compile()


def run_incident_graph(
    session: Session,
    anomaly: Any,
    result: Any,
    related_entries: list[Any],
    settings: Settings | None = None,
) -> tuple[IncidentAnalysisOutput, list[dict[str, Any]]]:
    """Execute the incident investigation graph and return structured output."""
    config = settings or get_settings()
    anomaly_context = _build_anomaly_context(anomaly, result)
    related_logs = _format_related_logs(related_entries)
    graph = build_incident_graph(session, anomaly_context, config)

    initial_state: AgentState = {
        "messages": [],
        "anomaly_context": anomaly_context,
        "related_logs": related_logs,
        "tool_trace": [],
        "iterations": 0,
        "max_iterations": config.agent_max_iterations,
        "final_output": None,
    }

    final_state = graph.invoke(initial_state)
    output_data = final_state.get("final_output")
    if output_data is None:
        raise RuntimeError("Agent graph did not produce structured output")

    output = IncidentAnalysisOutput.model_validate(output_data)
    trace = list(final_state.get("tool_trace", []))
    logger.info(
        "incident_agent_completed",
        anomaly_id=anomaly.id,
        severity=output.severity,
        tool_steps=len(trace),
    )
    return output, trace
