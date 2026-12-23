"""Differentiable forward model and a gradient-based inverse problem.

A forward model is differentiable when its output moves with its parameters in
a way a gradient can follow. Here the model is a sum of decaying exponentials::

    y(t) = sum_k a_k * exp(-t / tau_k)

``MultiExponential.predict`` builds its output out of ``Var`` nodes -- a scalar
reverse-mode autodiff, the operators in this module -- so ``dL/dtheta`` is exact
to float rounding instead of a finite-difference approximation. ``fit`` sends
that gradient through ``mse_loss`` and an optimiser (Adam by default, plain
gradient descent on request) until the gradient norm meets the criterion or the
iteration cap is reached, and reports the engine's convergence block
(``converged``, ``criterion``, ``iterations``, ``residual``) rather than a
private one, so a fit is a run like any other and an unconverged fit is refused
with ``unconverged-sweep``.

Positivity is structural, not clipped: ``tau_k = exp(phi_k)``, so the optimiser
searches an unconstrained vector and a decay constant cannot walk through zero
where the model would blow up. The vector it searches is ``z = (a_1..a_K,
phi_1..phi_K)``; ``FitResult.parameters`` reports the natural ``(a, tau)``.

Nothing here needs a third-party package: the whole forward model, the
gradients and the optimiser are ``math`` and floats.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Sequence

from .convergence import validate_convergence_block

PROBLEM_FILE = "inverse.json"
FIT_SCHEMA = "dirgha.science.inverse-fit/v1"

MODEL_MULTI_EXPONENTIAL = "multi-exponential"
OPTIMISER_ADAM = "adam"
OPTIMISER_GRADIENT_DESCENT = "gradient-descent"
OPTIMISERS = (OPTIMISER_ADAM, OPTIMISER_GRADIENT_DESCENT)


class InverseProblemError(ValueError):
    """A problem file that cannot be fit as written."""


# --------------------------------------------------------------------------
# reverse-mode autodiff over scalars
# --------------------------------------------------------------------------


class Var:
    """A scalar with a recorded expression graph and an exact gradient.

    ``backward`` seeds the gradient of one output at 1.0 and accumulates into
    every node of the graph, so ``dL/dtheta`` for a whole parameter vector is
    one pass. Nodes are immutable in value and gradient-accumulating, so build
    a fresh graph per evaluation instead of reusing one.
    """

    __slots__ = ("value", "grad", "parents", "backward")

    def __init__(self, value: float, parents: tuple = (), backward=None):
        self.value = float(value)
        self.grad = 0.0
        self.parents = parents
        self.backward = backward

    # -- arithmetic ---------------------------------------------------
    def __add__(self, other):
        other = _as_var(other)
        out = Var(self.value + other.value, (self, other))

        def backward(grad: float) -> None:
            self.grad += grad
            other.grad += grad

        out.backward = backward
        return out

    __radd__ = __add__

    def __neg__(self):
        out = Var(-self.value, (self,))

        def backward(grad: float) -> None:
            self.grad -= grad

        out.backward = backward
        return out

    def __sub__(self, other):
        return self + (-_as_var(other))

    def __rsub__(self, other):
        return _as_var(other) + (-self)

    def __mul__(self, other):
        other = _as_var(other)
        out = Var(self.value * other.value, (self, other))

        def backward(grad: float) -> None:
            self.grad += grad * other.value
            other.grad += grad * self.value

        out.backward = backward
        return out

    __rmul__ = __mul__

    def __truediv__(self, other):
        other = _as_var(other)
        out = Var(self.value / other.value, (self, other))

        def backward(grad: float) -> None:
            self.grad += grad / other.value
            other.grad -= grad * self.value / (other.value * other.value)

        out.backward = backward
        return out

    def __rtruediv__(self, other):
        return _as_var(other) / self

    def __pow__(self, exponent: float):
        out = Var(self.value ** exponent, (self,))

        def backward(grad: float) -> None:
            self.grad += grad * exponent * (self.value ** (exponent - 1.0))

        out.backward = backward
        return out

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"Var(value={self.value!r}, grad={self.grad!r})"


def _as_var(value) -> Var:
    return value if isinstance(value, Var) else Var(value)


def exp(x) -> Var:
    x = _as_var(x)
    out = Var(math.exp(x.value), (x,))

    def backward(grad: float) -> None:
        x.grad += grad * out.value

    out.backward = backward
    return out


def log(x) -> Var:
    x = _as_var(x)
    out = Var(math.log(x.value), (x,))

    def backward(grad: float) -> None:
        x.grad += grad / x.value

    out.backward = backward
    return out


def sin(x) -> Var:
    x = _as_var(x)
    out = Var(math.sin(x.value), (x,))

    def backward(grad: float) -> None:
        x.grad += grad * math.cos(x.value)

    out.backward = backward
    return out


def cos(x) -> Var:
    x = _as_var(x)
    out = Var(math.cos(x.value), (x,))

    def backward(grad: float) -> None:
        x.grad -= grad * math.sin(x.value)

    out.backward = backward
    return out


def tanh(x) -> Var:
    x = _as_var(x)
    out = Var(math.tanh(x.value), (x,))

    def backward(grad: float) -> None:
        x.grad += grad * (1.0 - out.value * out.value)

    out.backward = backward
    return out


def backward(root: Var) -> Var:
    """Accumulate d(root)/d(node) into every node reachable from ``root``."""
    order: list[Var] = []
    seen: set[int] = set()

    def visit(node: Var) -> None:
        if id(node) in seen:
            return
        seen.add(id(node))
        for parent in node.parents:
            visit(parent)
        order.append(node)

    visit(root)
    root.grad = 1.0
    for node in reversed(order):
        if node.backward is not None and node.grad != 0.0:
            node.backward(node.grad)
    return root


def gradient(loss: Var, nodes: Sequence[Var]) -> list[float]:
    """Gradient of ``loss`` with respect to ``nodes`` (one reverse pass)."""
    backward(loss)
    return [node.grad for node in nodes]


# --------------------------------------------------------------------------
# forward model
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class MultiExponential:
    """``y(t) = sum_k a_k * exp(-t / tau_k)``, differentiable in every parameter."""

    terms: int = 2

    def __post_init__(self) -> None:
        if not isinstance(self.terms, int) or isinstance(self.terms, bool) or self.terms < 1:
            raise InverseProblemError("model.terms must be a positive integer")

    def parameter_names(self) -> tuple[str, ...]:
        amps = tuple(f"a_{i}" for i in range(1, self.terms + 1))
        taus = tuple(f"tau_{i}" for i in range(1, self.terms + 1))
        return amps + taus

    def unpack(self, z: Sequence) -> tuple[list, list]:
        """Split the searched vector into amplitudes and positive decay constants."""
        if len(z) != 2 * self.terms:
            raise InverseProblemError(
                f"expected {2 * self.terms} parameters for {self.terms} terms, got {len(z)}")
        amps = list(z[: self.terms])
        taus = [exp(phi) for phi in z[self.terms:]]
        return amps, taus

    def pack(self, amps: Sequence[float], taus: Sequence[float]) -> list[float]:
        """Natural parameters in, searched vector out (amplitudes, log decay)."""
        if len(amps) != self.terms or len(taus) != self.terms:
            raise InverseProblemError(
                f"expected {self.terms} amplitudes and {self.terms} decay constants")
        packed: list[float] = []
        for value in amps:
            packed.append(float(value))
        for value in taus:
            tau = float(value)
            if not math.isfinite(tau) or tau <= 0.0:
                raise InverseProblemError(f"decay constants must be positive and finite, got {tau}")
            packed.append(math.log(tau))
        return packed

    def natural(self, z: Sequence[float]) -> dict:
        """The searched vector back in natural units, as plain floats."""
        if len(z) != 2 * self.terms:
            raise InverseProblemError(
                f"expected {2 * self.terms} parameters for {self.terms} terms, got {len(z)}")
        return {
            "a": [float(v) for v in z[: self.terms]],
            "tau": [math.exp(float(v)) for v in z[self.terms:]],
        }

    def predict(self, z: Sequence, times: Iterable[float]) -> list[Var]:
        """Model output at each time; a graph over ``z`` when ``z`` holds ``Var``."""
        amps, taus = self.unpack([_as_var(v) for v in z])
        out: list[Var] = []
        for t in times:
            total = None
            for amp, tau in zip(amps, taus):
                term = amp * exp(-float(t) / tau)
                total = term if total is None else total + term
            out.append(total)
        return out

    def describe(self) -> dict:
        return {"kind": MODEL_MULTI_EXPONENTIAL, "terms": self.terms,
                "parameter_names": list(self.parameter_names())}


def mse_loss(predictions: Sequence[Var], values: Sequence[float]) -> Var:
    """Mean squared error over the observation set, as a differentiable node."""
    if len(predictions) != len(values):
        raise InverseProblemError("predictions and observations differ in length")
    if not values:
        raise InverseProblemError("no observations to fit")
    total = None
    for prediction, value in zip(predictions, values):
        residual = prediction - float(value)
        term = residual * residual
        total = term if total is None else total + term
    return total * (1.0 / len(values))


# --------------------------------------------------------------------------
# optimiser and fit
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class OptimiserConfig:
    name: str = OPTIMISER_ADAM
    learning_rate: float = 0.1
    max_iterations: int = 20000
    gtol: float = 1e-8
    trace_every: int = 20
    beta1: float = 0.9
    beta2: float = 0.999
    epsilon: float = 1e-8

    @classmethod
    def from_dict(cls, data: dict | None) -> "OptimiserConfig":
        data = dict(data or {})
        known = {f for f in cls.__dataclass_fields__}
        unknown = sorted(set(data) - known)
        if unknown:
            raise InverseProblemError(f"unknown optimiser settings: {', '.join(unknown)}")
        config = cls(**data)
        config.validate()
        return config

    def validate(self) -> None:
        if self.name not in OPTIMISERS:
            raise InverseProblemError(
                f"optimiser.name must be one of {', '.join(OPTIMISERS)}, got {self.name!r}")
        if not math.isfinite(self.learning_rate) or self.learning_rate <= 0:
            raise InverseProblemError("optimiser.learning_rate must be positive and finite")
        if not isinstance(self.max_iterations, int) or isinstance(self.max_iterations, bool) \
                or self.max_iterations < 0:
            raise InverseProblemError("optimiser.max_iterations must be a non-negative integer")
        if not math.isfinite(self.gtol) or self.gtol <= 0:
            raise InverseProblemError("optimiser.gtol must be positive and finite")
        if not isinstance(self.trace_every, int) or isinstance(self.trace_every, bool) \
                or self.trace_every < 1:
            raise InverseProblemError("optimiser.trace_every must be a positive integer")

    @property
    def criterion(self) -> str:
        return f"max|dL/dz| <= {self.gtol:g}"

    def describe(self) -> dict:
        return {"name": self.name, "learning_rate": self.learning_rate,
                "max_iterations": self.max_iterations, "gtol": self.gtol,
                "trace_every": self.trace_every}


@dataclass
class FitResult:
    """The fitted parameters, the loss trace, and the engine's convergence block."""

    model: MultiExponential
    parameters: dict
    iterations: int
    loss: float
    residual: float
    grad_norm: float
    criterion: str
    converged: bool
    loss_trace: list = field(default_factory=list)

    @property
    def parameter_names(self) -> tuple[str, ...]:
        return self.model.parameter_names()

    @property
    def convergence(self) -> dict:
        return {"converged": self.converged, "criterion": self.criterion,
                "iterations": self.iterations, "residual": self.residual}

    def to_dict(self) -> dict:
        return {
            "model": self.model.describe(),
            "parameter_names": list(self.parameter_names),
            "parameters": {k: list(v) for k, v in self.parameters.items()},
            "iterations": self.iterations,
            "loss": self.loss,
            "residual": self.residual,
            "grad_norm": self.grad_norm,
            "criterion": self.criterion,
            "converged": self.converged,
            "loss_trace": list(self.loss_trace),
        }

    def evidence(self) -> dict:
        """What gets pinned as evidence: the loss trace with its endpoints."""
        return {
            "schema": FIT_SCHEMA,
            "model": self.model.describe(),
            "criterion": self.criterion,
            "converged": self.converged,
            "iterations": self.iterations,
            "residual": self.residual,
            "loss": self.loss,
            "grad_norm": self.grad_norm,
            "parameters": {k: list(v) for k, v in self.parameters.items()},
            "trace_entries": len(self.loss_trace),
            "loss_trace": list(self.loss_trace),
        }


def fit(model: MultiExponential, times: Sequence[float], values: Sequence[float],
        initial: dict, *, optimiser: OptimiserConfig | None = None) -> FitResult:
    """Fit ``model`` to ``values`` at ``times`` by gradient descent from ``initial``.

    ``initial`` holds natural-unit guesses: ``{"a": [...], "tau": [...]}``. The
    fit stops the moment ``max|dL/dz| <= gtol`` (``converged: true``) or when
    ``max_iterations`` updates have been spent (``converged: false``); either
    way the block it reports is the one ``convergence.py`` validates and
    ``refusal_reason`` turns into ``unconverged-sweep``.
    """
    opt = optimiser or OptimiserConfig()
    opt.validate()
    times = [float(t) for t in times]
    values = [float(v) for v in values]
    if len(times) != len(values):
        raise InverseProblemError("observations.t and observations.y differ in length")
    if not values:
        raise InverseProblemError("no observations to fit")

    z = model.pack(initial["a"], initial["tau"])
    first_moment = [0.0] * len(z)
    second_moment = [0.0] * len(z)
    iterations = 0
    converged = False
    trace: list[dict] = []
    loss_value = float("nan")
    grad_norm = float("inf")

    while True:
        nodes = [Var(value) for value in z]
        loss = mse_loss(model.predict(nodes, times), values)
        loss_value = loss.value
        if not math.isfinite(loss_value):
            raise InverseProblemError(f"loss is not finite at iteration {iterations}")
        if iterations % opt.trace_every == 0 or iterations == opt.max_iterations:
            trace.append({"iteration": iterations, "loss": loss_value})
        grads = gradient(loss, nodes)
        grad_norm = max(abs(g) for g in grads)
        if grad_norm <= opt.gtol:
            converged = True
            break
        if iterations >= opt.max_iterations:
            break
        iterations += 1
        lr = opt.learning_rate
        if opt.name == OPTIMISER_ADAM:
            for i, g in enumerate(grads):
                first_moment[i] = opt.beta1 * first_moment[i] + (1.0 - opt.beta1) * g
                second_moment[i] = opt.beta2 * second_moment[i] + (1.0 - opt.beta2) * g * g
                m_hat = first_moment[i] / (1.0 - opt.beta1 ** iterations)
                v_hat = second_moment[i] / (1.0 - opt.beta2 ** iterations)
                z[i] -= lr * m_hat / (math.sqrt(v_hat) + opt.epsilon)
        else:
            for i, g in enumerate(grads):
                z[i] -= lr * g

    if trace[-1]["iteration"] != iterations:
        trace.append({"iteration": iterations, "loss": loss_value})

    parameters = model.natural(z)
    result = FitResult(
        model=model,
        parameters=parameters,
        iterations=iterations,
        loss=loss_value,
        residual=math.sqrt(loss_value),
        grad_norm=grad_norm,
        criterion=opt.criterion,
        converged=converged,
        loss_trace=trace,
    )
    errors = validate_convergence_block(result.convergence)
    if errors:
        raise InverseProblemError("fit produced an invalid convergence block: "
                                  + "; ".join(errors))
    return result


# --------------------------------------------------------------------------
# problem file
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class InverseProblem:
    model: MultiExponential
    times: tuple
    values: tuple
    initial: dict
    optimiser: OptimiserConfig

    def describe(self) -> dict:
        return {
            "model": self.model.describe(),
            "observations": len(self.values),
            "initial": {"a": list(self.initial["a"]), "tau": list(self.initial["tau"])},
            "optimiser": self.optimiser.describe(),
            "criterion": self.optimiser.criterion,
        }

    def solve(self) -> FitResult:
        return fit(self.model, self.times, self.values, self.initial,
                   optimiser=self.optimiser)


def _positive_floats(value, field_name: str) -> list[float]:
    if not isinstance(value, list) or not value:
        raise InverseProblemError(f"{field_name} must be a non-empty list of numbers")
    out: list[float] = []
    for item in value:
        if isinstance(item, bool) or not isinstance(item, (int, float)):
            raise InverseProblemError(f"{field_name} must hold numbers, got {item!r}")
        number = float(item)
        if not math.isfinite(number) or number < 0:
            raise InverseProblemError(f"{field_name} must be finite and non-negative, got {number}")
        out.append(number)
    return out


def load_problem(task_dir: str | Path) -> InverseProblem:
    """Read ``inverse.json`` from a task directory into a fitable problem."""
    path = Path(task_dir) / PROBLEM_FILE
    if not path.is_file():
        raise FileNotFoundError(f"missing {PROBLEM_FILE} in {Path(task_dir)}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise InverseProblemError(f"{PROBLEM_FILE} is not valid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise InverseProblemError(f"{PROBLEM_FILE} must contain an object")

    model_data = data.get("model")
    if not isinstance(model_data, dict):
        raise InverseProblemError("model must be an object")
    kind = model_data.get("kind", MODEL_MULTI_EXPONENTIAL)
    if kind != MODEL_MULTI_EXPONENTIAL:
        raise InverseProblemError(
            f"unknown model kind {kind!r}; only {MODEL_MULTI_EXPONENTIAL} is implemented")
    model = MultiExponential(terms=model_data.get("terms", 2))

    observations = data.get("observations")
    if not isinstance(observations, dict):
        raise InverseProblemError("observations must be an object with t and y")
    times = _positive_floats(observations.get("t"), "observations.t")
    values = [float(v) for v in observations.get("y") or []] if isinstance(
        observations.get("y"), list) else []
    if len(values) != len(times):
        raise InverseProblemError("observations.t and observations.y differ in length")
    if not values:
        raise InverseProblemError("no observations to fit")
    for item in values:
        if not math.isfinite(item):
            raise InverseProblemError("observations.y must be finite")

    initial = data.get("initial")
    if not isinstance(initial, dict):
        raise InverseProblemError("initial must be an object with a and tau")
    amps = [float(v) for v in initial.get("a") or []]
    taus = [float(v) for v in initial.get("tau") or []]
    if len(amps) != model.terms or len(taus) != model.terms:
        raise InverseProblemError(
            f"initial needs {model.terms} amplitudes and {model.terms} decay constants")
    for tau in taus:
        if not math.isfinite(tau) or tau <= 0.0:
            raise InverseProblemError("initial decay constants must be positive and finite")

    optimiser = OptimiserConfig.from_dict(data.get("optimiser"))
    return InverseProblem(model=model, times=tuple(times), values=tuple(values),
                          initial={"a": amps, "tau": taus}, optimiser=optimiser)


__all__ = [
    "FIT_SCHEMA",
    "InverseProblem",
    "InverseProblemError",
    "MODEL_MULTI_EXPONENTIAL",
    "MultiExponential",
    "OPTIMISERS",
    "OPTIMISER_ADAM",
    "OPTIMISER_GRADIENT_DESCENT",
    "OptimiserConfig",
    "PROBLEM_FILE",
    "FitResult",
    "Var",
    "backward",
    "cos",
    "exp",
    "fit",
    "gradient",
    "load_problem",
    "log",
    "mse_loss",
    "sin",
    "tanh",
]
