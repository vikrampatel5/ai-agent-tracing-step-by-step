"""Step 1: set up the tracer.

The smallest useful setup: OpenTelemetry printing every finished span to your
console. No account and no dashboard. Swap the exporter later (OTLP, a vendor,
your own collector) without touching the rest of your code.
"""
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import (
    BatchSpanProcessor,
    ConsoleSpanExporter,
    SimpleSpanProcessor,
    SpanExporter,
)

TRACER_NAME = "tracekit.order_agent"


def setup_tracing(exporter: SpanExporter | None = None, batch: bool = True) -> TracerProvider:
    """Create a TracerProvider that sends finished spans to `exporter`.

    batch=True  -> BatchSpanProcessor: buffers spans, right for production.
    batch=False -> SimpleSpanProcessor: exports each span at once, handy for tests.
    """
    exporter = exporter or ConsoleSpanExporter()
    provider = TracerProvider()
    processor = BatchSpanProcessor(exporter) if batch else SimpleSpanProcessor(exporter)
    provider.add_span_processor(processor)
    return provider


def install_globally(provider: TracerProvider) -> None:
    """Make `provider` the process-wide default (do this once, at startup)."""
    trace.set_tracer_provider(provider)


def get_tracer(provider: TracerProvider | None = None) -> trace.Tracer:
    """A tracer from `provider`, or from the global provider if none is given."""
    if provider is not None:
        return provider.get_tracer(TRACER_NAME)
    return trace.get_tracer(TRACER_NAME)
