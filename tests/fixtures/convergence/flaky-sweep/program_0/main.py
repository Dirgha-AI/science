import json
from pathlib import Path

state = Path(__file__).with_name("state.json")
invocations = json.loads(state.read_text(encoding="utf-8"))["invocations"] if state.is_file() else 0
state.write_text(json.dumps({"invocations": invocations + 1}), encoding="utf-8")
if invocations == 0:
    print(json.dumps({"score": 0.91, "converged": True, "iterations": 34, "residual": 2.4e-07}))
else:
    print(json.dumps({"score": 0.93, "converged": False, "iterations": 4000, "residual": 0.31}))
