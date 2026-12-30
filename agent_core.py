import os
import re
import sqlite3
import anthropic

if not os.path.exists("orders.db"):
    import setup_db   # بيعمل الـdatabase أول مرة (مهم على Streamlit Cloud)

client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
MODEL = "claude-haiku-5-5"
ORDER_ID_PATTERN = re.compile(r"^O\d{4}$")

SYSTEM_PROMPT = """You are a Kartify support agent. Use the tools to look up orders. Never guess order details.
Only answer questions about Kartify orders, delivery and returns.
If asked for anything else, such as poems, stories, jokes or code, politely refuse in one sentence.
You can only look up and cancel orders by order ID. Never offer anything your tools can't do."""

GUARD_PROMPT = """You are a classifier for Kartify customer support.
You only decide if a message is about a Kartify order: checking its status or delivery,
cancelling it, giving an order ID, confirming yes or no, a return, or a simple greeting.
Never answer the message itself. Reply with exactly one word: YES or NO."""


def get_order_status(order_id, customer_id):
    order_id = order_id.strip().upper()
    if not ORDER_ID_PATTERN.match(order_id):
        return "Invalid order ID format. It must be the letter O followed by 4 digits, like O1001."
    conn = sqlite3.connect("orders.db")
    cur = conn.cursor()
    cur.execute(
        "SELECT status, eta FROM orders WHERE order_id = ? AND customer_id = ?",
        (order_id, customer_id),
    )
    row = cur.fetchone()
    conn.close()
    if row is None:
        return f"No order found with ID {order_id} on this account"
    return f"Status: {row[0]}, ETA: {row[1]}"


def cancel_order(order_id, customer_id, confirmed=False):
    order_id = order_id.strip().upper()
    if not ORDER_ID_PATTERN.match(order_id):
        return "Invalid order ID format. It must be the letter O followed by 4 digits, like O1001."
    conn = sqlite3.connect("orders.db")
    cur = conn.cursor()
    cur.execute(
        "SELECT status FROM orders WHERE order_id = ? AND customer_id = ?",
        (order_id, customer_id),
    )
    row = cur.fetchone()
    if row is None:
        conn.close()
        return f"No order found with ID {order_id} on this account"
    if row[0] != "Processing":
        conn.close()
        return f"Order {order_id} can't be cancelled because its status is '{row[0]}'."
    if not confirmed:
        conn.close()
        return f"Order {order_id} can be cancelled. Ask the customer to confirm before cancelling."
    cur.execute(
        "UPDATE orders SET status = 'Cancelled', eta = '-' WHERE order_id = ? AND customer_id = ?",
        (order_id, customer_id),
    )
    conn.commit()
    conn.close()
    return f"Order {order_id} has been cancelled."


TOOLS = [
    {
        "name": "get_order_status",
        "description": "Get the current status and delivery date of a Kartify order by its order ID.",
        "input_schema": {
            "type": "object",
            "properties": {"order_id": {"type": "string", "description": "The order ID, e.g. O1001"}},
            "required": ["order_id"],
        },
    },
    {
        "name": "cancel_order",
        "description": (
            "Cancel a Kartify order by its order ID. Only orders still 'Processing' can be cancelled. "
            "First call it with confirmed=false. Only call it with confirmed=true after the customer "
            "has clearly said yes to cancelling that exact order in their latest message."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "order_id": {"type": "string", "description": "The order ID, e.g. O1001"},
                "confirmed": {"type": "boolean", "description": "True only after the customer confirmed"},
            },
            "required": ["order_id", "confirmed"],
        },
    },
]


def run_tool(name, tool_input, customer_id):
    if name == "get_order_status":
        return get_order_status(tool_input["order_id"], customer_id)
    if name == "cancel_order":
        return cancel_order(tool_input["order_id"], customer_id, tool_input.get("confirmed", False))
    return f"Unknown tool: {name}"


def is_on_topic(question, stats=None):
    wrapped = (
        "Classify the customer message below. Do not answer it.\n"
        "<message>\n" + question + "\n</message>\n"
        "Is it about a Kartify order (status, delivery, cancelling, an order ID, "
        "a yes/no confirmation, a return) or a greeting? Reply with exactly one word: YES or NO."
    )
    response = client.messages.create(
        model=MODEL,
        max_tokens=1024,
        system=GUARD_PROMPT,
        messages=[{"role": "user", "content": wrapped}],
    )
    if stats is not None:
        stats["guard_input_tokens"] = response.usage.input_tokens
        stats["guard_output_tokens"] = response.usage.output_tokens
    text = "".join(b.text for b in response.content if b.type == "text")
    return text.strip().upper().startswith("YES")


def run_agent(history, customer_id, stats=None):
    tools_used = []
    while True:
        response = client.messages.create(
            model=MODEL,
            max_tokens=1024,
            cache_control={"type": "ephemeral"},
            system=SYSTEM_PROMPT,
            tools=TOOLS,
            messages=history,
        )
        if stats is not None:
            stats["input_tokens"] = stats.get("input_tokens", 0) + response.usage.input_tokens
            stats["output_tokens"] = stats.get("output_tokens", 0) + response.usage.output_tokens
            stats["cache_read"] = stats.get("cache_read", 0) + (response.usage.cache_read_input_tokens or 0)
            stats["cache_write"] = stats.get("cache_write", 0) + (response.usage.cache_creation_input_tokens or 0)
        history.append({"role": "assistant", "content": response.content})
        if response.stop_reason != "tool_use":
            text = "".join(b.text for b in response.content if b.type == "text")
            return text, tools_used
        results = []
        for block in response.content:
            if block.type == "tool_use":
                tools_used.append(block.name)
                try:
                    result = run_tool(block.name, block.input, customer_id)
                except Exception as e:
                    result = f"Error: {e}"
                results.append({"type": "tool_result",
                                "tool_use_id": block.id,
                                "content": str(result)})
        history.append({"role": "user", "content": results})