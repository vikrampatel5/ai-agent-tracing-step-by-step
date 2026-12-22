"""Step 3: wrap each model call.

Each call gets its own child span: "chat {model}", kind CLIENT, with the
provider, the model name and the tokens going in and out.

These attribute names come from the OpenTelemetry GenAI semantic conventions,
which are still in development, so names may change.
"""
from dataclasses import dataclass
from typing import Callable

from opentelemetry import trace
from opentelemetry.trace import SpanKind, Status, StatusCode


@dataclass
class ModelReply:
    text: str
    input_tokens: int
    output_tokens: int


def traced_chat(
    tracer: trace.Tracer,
    provider: str,
    model: str,
    call: Callable[[list[dict]], ModelReply],
    messages: list[dict],
) -> ModelReply:
    """Call the model inside a "chat {model}" span and record token usage.

    Message content is NOT recorded: it is sensitive and often large.
    """
    with tracer.start_as_current_span(
        f"chat {model}",
        kind=SpanKind.CLIENT,
        attributes={
            "gen_ai.operation.name": "chat",
            "gen_ai.provider.name": provider,
            "gen_ai.request.model": model,
        },
    ) as span:
        try:
            reply = call(messages)
        except Exception as exc:
            span.set_attribute("error.type", type(exc).__name__)
            raise  # the context manager records the exception and marks the span Error
        span.set_attribute("gen_ai.usage.input_tokens", reply.input_tokens)
        span.set_attribute("gen_ai.usage.output_tokens", reply.output_tokens)
        span.set_status(Status(StatusCode.OK))
        return reply
