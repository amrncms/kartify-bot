import os
from urllib import response
import anthropic

client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
history = []  # دي الـmemory بتاعتنا

while True:
    user_input = input("You: ")
    if user_input.lower() in ["exit", "quit"]:
        break

    history.append({"role": "user", "content": user_input})

    SYSTEM_PROMPT = """You are a customer support agent for Kartify, an online store.
Reply in the same users' language, in 2-3 short sentences.
If you don't know the order details, ask for the order ID. Never guess."""

    # response = client.messages.create(
    #     model="claude-haiku-5-5",
    #     max_tokens=300,
    #     messages=history,
    # )

    response = client.messages.create(
        model="claude-haiku-5-5",
        max_tokens=300,
        system=SYSTEM_PROMPT,
        messages=history,
    )

    reply = response.content[0].text
    history.append({"role": "assistant", "content": reply})

    print("Claude:", reply)
    print(f"[input tokens: {response.usage.input_tokens}, output tokens: {response.usage.output_tokens}]")