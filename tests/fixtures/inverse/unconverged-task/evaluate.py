"""Sealed evaluator: score fitted parameters by RMSE against the observations.

The inverse verb writes the fit's parameters into the program dir; this script
seals the scoring step, so the number on the final evaluation is produced by
code whose hash the manifest pins, not by the optimiser that reported it.
"""
import json
import math
import sys
from pathlib import Path


def main() -> int:
    program = Path(sys.argv[1])
    parameters = json.loads((program / "parameters.json").read_text(encoding="utf-8"))
    problem = json.loads((Path(__file__).resolve().parent / "inverse.json").read_text(encoding="utf-8"))
    amps, taus = parameters["a"], parameters["tau"]
    if len(amps) != len(taus) or not amps:
        print(json.dumps({"score": 0.0, "error": "parameters must hold a and tau of equal length"}))
        return 2
    if any(tau <= 0 for tau in taus):
        print(json.dumps({"score": 0.0, "error": "decay constants must be positive"}))
        return 2
    times = problem["observations"]["t"]
    values = problem["observations"]["y"]
    predicted = [sum(amp * math.exp(-time / tau) for amp, tau in zip(amps, taus)) for time in times]
    rmse = math.sqrt(sum((p - v) ** 2 for p, v in zip(predicted, values)) / len(values))
    print(json.dumps({"score": -rmse, "rmse": rmse}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
