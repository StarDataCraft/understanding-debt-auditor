import json
import os
import textwrap

import pytest

from uda import audit as A
from uda.assess import Assessor
from uda.evidence import Store

FILES = {
    "shop/__init__.py": "",
    "shop/price.py": '''
        """Prices."""
        import time


        class Pricer:
            """Works out prices.

            :param rate: tax rate. Defaults to 0.2.
            """

            def __init__(self, rate=0.1, floor=5, bonus=3):
                self.rate = rate
                self.floor = floor
                self.bonus = bonus

            def total(self, amount):
                # Reject refunds because the ledger cannot store negative totals.
                if amount < 0:
                    raise ValueError("negative")
                return amount * (1.0 + self.rate) + 0.5

            def discount(self, n):
                if n > self.floor:
                    return 10
                return 0

            def loyalty(self, years):
                return self.bonus * years

            def quote(self, amount):
                return {"total": self.total(amount), "at": time.time()}


        def unused(x):
            if x >= 7:
                return x * 3.5 + 1
            return x
        ''',
    "tests/test_price.py": '''
        import pytest
        from shop.price import Pricer

        def test_total():
            assert Pricer().total(100) == pytest.approx(110.5)

        def test_negative():
            with pytest.raises(ValueError):
                Pricer().total(-1)

        def test_discount():
            assert Pricer().discount(1) == 0
            assert Pricer().discount(50) == 10

        def test_loyalty_runs():
            Pricer().loyalty(2)

        def test_quote():
            assert Pricer().quote(10)["total"] > 0
        ''',
    "README.md": '''
        # Shop

        This library is always faster than doing sums by hand.

        ```python
        from shop.price import unused
        unused(9)
        ```
        ''',
}


def write(root, files):
    for name, text in files.items():
        p = root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(textwrap.dedent(text).lstrip("\n"), encoding="utf-8")
    return root


@pytest.fixture(scope="session")
def home(tmp_path_factory):
    d = tmp_path_factory.mktemp("home")
    os.environ["UDA_HOME"] = str(d)
    return d


@pytest.fixture(scope="session")
def shop(tmp_path_factory):
    return write(tmp_path_factory.mktemp("src") / "shop_project", FILES)


@pytest.fixture(scope="session")
def audit(home, shop):
    return A.run_audit(shop, name="shop")


class Clock:
    def __init__(self):
        self.t = 1_800_000_000.0

    def __call__(self):
        return self.t

    def days(self, n):
        self.t += n * 86400


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def a(audit, clock):
    return Assessor(audit, Store(":memory:", now=clock))


def by(a, **kw):
    """The single decision or experiment matching all given substrings."""
    hits = [d for d in a.decisions.values() if all(v in str(getattr(d, k)) for k, v in kw.items())]
    assert len(hits) == 1, [d.title for d in hits]
    return hits[0]


def exp(a, d, *types):
    return next(e for e in a.audit["experiments"] if (e["decision_id"] or a.sealed[e["id"]].get("decision_id")) == d.id and e["type"] in types)
