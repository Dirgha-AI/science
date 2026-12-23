"""Sealed evaluator: score a program's one-parameter sweep, with its convergence.

The program prints one JSON line with the sweep's score and how it ended; the
evaluator passes both through so the run records whether the sweep converged.
"""
import json
import subprocess
import sys
from pathlib import Path

CRITERION = "max|delta| <= 1e-6 over 3 consecutive iterations"


def main() -> int:
    program = Path(sys.argv[1])
    proc = subprocess.run([sys.executable, str(program / "main.py")],
                          capture_output=True, text=True, timeout=30)
    if proc.returncode != 0:
        print(json.dumps({"score": 0.0, "error": proc.stderr[-200:]}))
        return 2
    result = json.loads(proc.stdout.strip().splitlines()[-1])
    print(json.dumps({
        "score": result["score"],
        "convergence": {
            "converged": result["converged"],
            "criterion": CRITERION,
            "iterations": result["iterations"],
            "residual": result["residual"],
        },
    }))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
