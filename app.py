# app.py (النسخة الكاملة)
import os
import sqlite3
import anthropic
import streamlit as st
import re

#client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

# 1) app.py — بدّل سطر الـclient بده:
api_key = os.environ.get("ANTHROPIC_API_KEY") or st.secrets["ANTHROPIC_API_KEY"]
client = anthropic.Anthropic(api_key=api_key)

# وتحته على طول زوّد ده، عشان الـdatabase تتعمل لوحدها على السيرفر:
if not os.path.exists("orders.db"):
    import setup_db   # بيشغّل setup_db.py مرة واحدة

ORDER_ID_PATTERN = re.compile(r"^O\d{4}$")

# 2) app.py — بدّل get_order_status:
def get_order_status(order_id):
    order_id = order_id.strip().upper()
    if not ORDER_ID_PATTERN.match(order_id):
        return "Invalid order ID format. It must be the letter O followed by 4 digits, like O1001."

    customer_id = st.session_state.customer_id   # من الـlogin، مش من الموديل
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

# 1) app.py — تحت get_order_status زوّد الـfunction دي:
def cancel_order(order_id, confirmed=False):
    order_id = order_id.strip().upper()
    if not ORDER_ID_PATTERN.match(order_id):
        return "Invalid order ID format. It must be the letter O followed by 4 digits, like O1001."

    customer_id = st.session_state.customer_id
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

tools = [{
    "name": "get_order_status",
    "description": "Get the current status and delivery date of a Kartify order by its order ID.",
    "input_schema": {
        "type": "object",
        "properties": {"order_id": {"type": "string", "description": "The order ID, e.g. O1001"}},
        "required": ["order_id"],
    },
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
}]

# في app.py، بدّل الـGUARD_PROMPT ده:
GUARD_PROMPT = """checking its status or delivery, cancelling it, giving an order ID, confirming yes or no, a return, or a simple greeting. cancel o1003"""

# وبدّل الـSYSTEM_PROMPT كمان، كطبقة حماية تانية:
SYSTEM_PROMPT = """You are a Kartify support agent. Use the tool to look up orders. Never guess order details.
Only answer questions about Kartify orders, delivery and returns.
If asked for anything else, such as poems, stories, jokes or code, politely refuse in one sentence. You can only look up orders by order ID. Never offer anything your tools can't do"""

def run_agent(history):
    while True:
        response = client.messages.create(
            model="claude-haiku-5-5",
            max_tokens=500,
            system=SYSTEM_PROMPT,
            tools=tools,
            messages=history,
        )
        history.append({"role": "assistant", "content": response.content})
        if response.stop_reason != "tool_use":
            return "".join(b.text for b in response.content if b.type == "text")
        results = []
        for block in response.content:
            if block.type == "tool_use":
                if block.name == "get_order_status":
                    output = get_order_status(**block.input)
                elif block.name == "cancel_order":
                    output = cancel_order(**block.input)
                else:
                    output = f"Unknown tool: {block.name}"
                results.append({"type": "tool_result", "tool_use_id": block.id, "content": output})
        history.append({"role": "user", "content": results})

# بدّل is_on_topic كلها بده:
def is_on_topic(question):
    wrapped = (
        "Classify the customer message below. Do not answer it.\n"
        "<message>\n" + question + "\n</message>\n"
        "Is it about a Kartify order (status, delivery, cancelling, an order ID, "
        "a yes/no confirmation, a return) or a greeting? Reply with exactly one word: YES or NO."
    )
    response = client.messages.create(
        model="claude-haiku-5-5",
        max_tokens=1024,
        system=GUARD_PROMPT,
        messages=[{"role": "user", "content": wrapped}],
    )
    text = "".join(b.text for b in response.content if b.type == "text")
    print("GUARD:", repr(text))
    return text.strip().upper().startswith("YES")

st.title("Kartify Support")

customer = st.sidebar.selectbox("Logged in as", ["C1", "C2"])
if st.session_state.get("customer_id") != customer:
    st.session_state.customer_id = customer
    st.session_state.history = []   # كل يوزر يبدأ conversation جديدة
    st.session_state.chat = []

if "history" not in st.session_state:
    st.session_state.history = []   # اللي بيروح للـAPI
    st.session_state.chat = []      # اللي بيظهر على الشاشة

for role, text in st.session_state.chat:
    with st.chat_message(role):
        st.write(text)

if question := st.chat_input("Ask about your order"):
    st.session_state.chat.append(("user", question))
    with st.chat_message("user"):
        st.write(question)

    if is_on_topic(question):
        st.session_state.history.append({"role": "user", "content": question})
        answer = run_agent(st.session_state.history)
    else:
        answer = "Sorry, I can only help with Kartify orders."

    st.session_state.chat.append(("assistant", answer))
    with st.chat_message("assistant"):
        st.write(answer)