"""Step 2: wrap the whole run.

One parent span around the entire agent run. Every model call and tool call
made inside it becomes a child span in the same trace.

Span name follows the OpenTelemetry GenAI conventions (status: Development,
so names may still change): "invoke_agent {agent name}", kind INTERNAL.
"""
from contextlib import contextmanager

from opentelemetry import trace
from opentelemetry.trace import SpanKind


@contextmanager
def agent_span(tracer: trace.Tracer, agent_name: str):
    """Open the parent span for one agent run."""
    with tracer.start_as_current_span(
        f"invoke_agent {agent_name}",
        kind=SpanKind.INTERNAL,
        attributes={
            "gen_ai.operation.name": "invoke_agent",
            "gen_ai.agent.name": agent_name,
        },
    ) as span:
        yield span
