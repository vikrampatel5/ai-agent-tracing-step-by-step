"""The reel's example: an order-support agent with one hidden bug.

Everything here is fake and offline: a scripted model, two tools and made-up
customer data. The check_delivery tool times out, the agent swallows the error,
and the model guesses "Your order arrives today."
"""
import time

from opentelemetry import trace

from .agent_span import agent_span
from .model_span import ModelReply, traced_chat
from .tool_span import traced_tool

ORDERS = {
    "A-1042": {"order_id": "A-1042", "customer": "Priya (sample)", "email": "priya@example.com"},
}


def get_order(order_id: str) -> dict:
    time.sleep(0.05)
    return ORDERS[order_id]


def check_delivery(order_id: str, email: str) -> dict:
    time.sleep(0.30)  # the courier API hangs...
    raise TimeoutError(f"no reply for {email}")  # ...and the message carries an email


def stale_check_delivery(order_id: str, email: str) -> dict:
    """Succeeds, but returns yesterday's cached status. No error, no red bar."""
    time.sleep(0.02)
    return {"status": "out for delivery", "as_of": "yesterday"}


class FakeModel:
    """Answers like an over-confident model: no data? It guesses."""

    provider, name = "example-provider", "example-model"

    def __call__(self, messages: list[dict]) -> ModelReply:
        time.sleep(0.08)
        tool_msgs = [m for m in messages if m["role"] == "tool"]
        words = sum(len(m["content"].split()) for m in messages) * 4
        if not tool_msgs:
            return ModelReply("call get_order, then check_delivery", words, 12)
        status = next((m for m in tool_msgs if "status" in m["content"]), None)
        if status is None:
            return ModelReply("Your order arrives today.", words, 6)  # a confident guess
        return ModelReply(f"Latest update: {status['content']}", words, 9)


class OrderAgent:
    def __init__(self, tracer: trace.Tracer, delivery_tool=check_delivery, capture_content=False):
        self.tracer = tracer
        self.model = FakeModel()
        self.delivery_tool = delivery_tool
        self.capture_content = capture_content

    def _chat(self, messages):
        return traced_chat(self.tracer, self.model.provider, self.model.name, self.model, messages)

    def run(self, question: str, order_id: str = "A-1042") -> str:
        with agent_span(self.tracer, "order_agent"):
            messages = [{"role": "user", "content": question}]
            self._chat(messages)
            order = traced_tool(self.tracer, "get_order", get_order,
                                capture_content=self.capture_content, order_id=order_id)
            messages.append({"role": "tool", "content": f"order {order['order_id']} found"})
            try:
                delivery = traced_tool(self.tracer, "check_delivery", self.delivery_tool,
                                       capture_content=self.capture_content,
                                       order_id=order_id, email=order["email"])
                messages.append({"role": "tool", "content": f"status {delivery['status']}"})
            except TimeoutError:
                pass  # THE BUG: the failure is swallowed, so the user never sees an error
            return self._chat(messages).text
