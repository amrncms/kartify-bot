import os
import anthropic
import sqlite3

client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

# 1) الـtool نفسها
# ORDERS = {
#     "O1001": {"status": "Out for delivery", "eta": "Today"},
#     "O1002": {"status": "Delivered", "eta": "Dec 20"},
# }

# def get_order_status(order_id):
#     order = ORDERS.get(order_id)
#     if order is None:
#         return f"No order found with ID {order_id}"
#     return f"Status: {order['status']}, ETA: {order['eta']}"

def get_order_status(order_id):
    conn = sqlite3.connect("orders.db")
    cur = conn.cursor()
    cur.execute(
        "SELECT status, eta FROM orders WHERE order_id = ?",
        (order_id,),
    )
    row = cur.fetchone()
    conn.close()
    if row is None:
        return f"No order found with ID {order_id}"
    status, eta = row
    return f"Status: {status}, ETA: {eta}"


# 2) الـtool definition
tools = [{
    "name": "get_order_status",
    "description": "Get the current status and delivery date of a Kartify order by its order ID.",
    "input_schema": {
        "type": "object",
        "properties": {
            "order_id": {"type": "string", "description": "The order ID, e.g. O1001"}
        },
        "required": ["order_id"],
    },
}]

SYSTEM_PROMPT = "You are a Kartify support agent. Use the tool to look up orders. Never guess order details."
history = []

# 3) الـReAct loop
while True:
    user_input = input("You: ")
    if user_input.lower() in ["exit", "quit"]:
        break
    history.append({"role": "user", "content": user_input})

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
            break

        tool_results = []
        for block in response.content:
            if block.type == "tool_use":
                print(f"[Action: {block.name}({block.input})]")
                result = get_order_status(**block.input)
                print(f"[Observation: {result}]")
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": result,
                })
        history.append({"role": "user", "content": tool_results})

    for block in response.content:
        if block.type == "text":
            print("Claude:", block.text)