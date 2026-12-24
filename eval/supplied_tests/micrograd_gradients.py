"""Finite-difference checks for micrograd. Written for this audit; not part of micrograd.

The project's own tests compare against PyTorch. These need only the standard library.
"""
import math
import random
import pytest
from micrograd.engine import Value
from micrograd.nn import MLP

CASES = {"add": lambda a, b: a + b, "reuse": lambda a, b: a * a + a + b, "mul": lambda a, b: a * b, "pow": lambda a, b: a ** 3 + b,
         "relu": lambda a, b: (a * b).relu() + a, "div": lambda a, b: a / b, "deep": lambda a, b: ((a + b) * a).relu() * b + a}


@pytest.mark.parametrize("name", CASES)
@pytest.mark.parametrize("x,y", [(2.0, 3.0), (-1.5, 2.0), (0.5, -0.25)])
def test_gradient(name, x, y):
    f, h = CASES[name], 1e-6
    a, b = Value(x), Value(y)
    f(a, b).backward()
    num = lambda dx, dy: (f(Value(x + dx), Value(y + dy)).data - f(Value(x - dx), Value(y - dy)).data) / (2 * h)
    assert math.isclose(a.grad, num(h, 0), rel_tol=1e-4, abs_tol=1e-6)
    assert math.isclose(b.grad, num(0, h), rel_tol=1e-4, abs_tol=1e-6)


def test_network_runs():
    random.seed(1)
    m = MLP(2, [3, 1])
    out = m([1.0, -2.0])
    out.backward()
    assert len(m.parameters()) == 13
