import json
from datetime import datetime, timezone

LOG_FILE = "logs.jsonl"

def log_event(**fields):
    record = {"time": datetime.now(timezone.utc).isoformat(), **fields}
    line = json.dumps(record, ensure_ascii=False)
    print("LOG", line, flush=True)          # يظهر في logs بتوع Streamlit Cloud
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")                # سطر لكل سؤال