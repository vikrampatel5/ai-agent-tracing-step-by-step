"""The silent killer: your trace can store private data.

Even with prompt and tool content switched off, a failed span keeps the
exception message (and the status description) - and error messages often
contain an email, a phone number or an address.

MaskingExporter wraps any exporter and masks private data in span attributes,
event attributes (that is where exception messages live) and the status
description, BEFORE the trace leaves your process.
"""
import re
from typing import Sequence

from opentelemetry.sdk.trace import Event, ReadableSpan
from opentelemetry.sdk.trace.export import SpanExporter, SpanExportResult
from opentelemetry.trace import Status

PATTERNS = [
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"), "[email]"),
    (re.compile(r"\+?\d[\d -]{8,}\d"), "[phone]"),
]


def mask(text: str) -> str:
    """Replace emails and phone-like numbers in `text`."""
    for pattern, label in PATTERNS:
        text = pattern.sub(label, text)
    return text


def _mask_value(value):
    if isinstance(value, str):
        return mask(value)
    if isinstance(value, (list, tuple)):
        return type(value)(_mask_value(v) for v in value)
    return value


def _mask_attrs(attrs) -> dict:
    return {k: _mask_value(v) for k, v in (attrs or {}).items()}


def masked_copy(span: ReadableSpan) -> ReadableSpan:
    """A copy of `span` with private data masked everywhere text can hide."""
    events = [Event(e.name, _mask_attrs(e.attributes), e.timestamp) for e in span.events]
    status = span.status
    if status.description:
        status = Status(status.status_code, mask(status.description))
    return ReadableSpan(
        name=span.name,
        context=span.context,
        parent=span.parent,
        resource=span.resource,
        attributes=_mask_attrs(span.attributes),
        events=events,
        links=span.links,
        kind=span.kind,
        status=status,
        start_time=span.start_time,
        end_time=span.end_time,
        instrumentation_scope=span.instrumentation_scope,
    )


class MaskingExporter(SpanExporter):
    """Wrap any exporter: spans are masked, then passed on."""

    def __init__(self, inner: SpanExporter):
        self.inner = inner

    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        return self.inner.export([masked_copy(s) for s in spans])

    def shutdown(self) -> None:
        self.inner.shutdown()

    def force_flush(self, timeout_millis: int = 30000) -> bool:
        return self.inner.force_flush(timeout_millis)


def find_private(spans: Sequence[ReadableSpan]) -> list[str]:
    """Where in these spans an email or phone number survives (for audits and tests)."""
    hits = []
    for s in spans:
        texts = [(f"{s.name} attribute {k}", v) for k, v in (s.attributes or {}).items()]
        for e in s.events:
            texts += [(f"{s.name} event attribute {k}", v) for k, v in (e.attributes or {}).items()]
        texts.append((f"{s.name} status", s.status.description or ""))
        for where, value in texts:
            if not isinstance(value, str):
                continue
            for line in value.splitlines():
                if mask(line) != line:
                    hits.append(f"{where}: {line.strip()}")
                    break
    return hits
