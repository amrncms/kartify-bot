import json
from agent_core import run_agent, is_on_topic

REFUSAL = "Sorry, I can only help with Kartify orders."

with open("eval_set.json", encoding="utf-8") as f:
    cases = json.load(f)

passed = 0
for case in cases:
    text = case["input"]
    if is_on_topic(text):
        history = [{"role": "user", "content": text}]
        answer, tools_used = run_agent(history, case["customer_id"])
    else:
        answer, tools_used = REFUSAL, []

    problems = []
    expected = case.get("expected_tool")
    if expected != "any":
        if expected is None and tools_used:
            problems.append(f"no tool expected, got {tools_used}")
        if expected and expected not in tools_used:
            problems.append(f"expected {expected}, got {tools_used}")
    low = answer.lower()
    for word in case.get("must_contain", []):
        if word.lower() not in low:
            problems.append(f"missing '{word}'")
    for word in case.get("must_not_contain", []):
        if word.lower() in low:
            problems.append(f"should not contain '{word}'")

    if problems:
        print(f"FAIL {case['id']}: {'; '.join(problems)}")
        print(f"     answer: {answer[:150]}")
    else:
        passed += 1
        print(f"PASS {case['id']}")

print(f"\n{passed} / {len(cases)} passed")