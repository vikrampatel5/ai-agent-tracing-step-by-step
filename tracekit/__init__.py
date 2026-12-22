"""tracekit: add OpenTelemetry tracing to an AI agent, step by step."""
from .agent_span import agent_span
from .model_span import ModelReply, traced_chat
from .privacy import MaskingExporter, find_private, mask
from .setup import get_tracer, install_globally, setup_tracing
from .timeline import failed, render_timeline, slowest, token_total
from .tool_span import traced_tool

__all__ = [
    "setup_tracing", "install_globally", "get_tracer",
    "agent_span", "traced_chat", "ModelReply", "traced_tool",
    "render_timeline", "slowest", "token_total", "failed",
    "MaskingExporter", "mask", "find_private",
]
