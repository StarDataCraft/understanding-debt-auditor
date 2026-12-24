"""Hand-written tests for unprotected decisions: at least the five highest-queued in each project.

Key: (project, file:line, name or ""). A test that passes on the original and
fails on UDA's change proves that the reported gap in the test suite is real.
`None` marks a change argued to be behaviourally equivalent.
"""
BM = "import math\nfrom rank_bm25 import *\nC=[['a','b'],['a','c'],['d','e'],['a','a','f','g','h']]\n"
TS = "import pytest\nfrom itsdangerous import *\nclass Fixed(TimestampSigner):\n    now=1000\n    def get_timestamp(self): return self.now\n"
CHECKS = {
 ("rank_bm25", "rank_bm25.py:96", ""): BM + "def test_x():\n    m=BM25Okapi(C)\n    assert math.isclose(m.idf['d'], math.log(3.5)-math.log(1.5))\n",
 ("rank_bm25", "rank_bm25.py:147", ""): BM + "def test_x():\n    assert math.isclose(BM25L(C).idf['d'], math.log(5)-math.log(1.5))\n",
 ("rank_bm25", "rank_bm25.py:185", ""): BM + "def test_x():\n    m=BM25Plus(C)\n    assert m.idf['a'] < m.idf['d']   # common terms must weigh less\n",
 ("rank_bm25", "rank_bm25.py:79", "epsilon"): BM + "def test_x():\n    m=BM25Okapi(C)\n    assert math.isclose(m.idf['a'], 0.25*m.average_idf)\n",
 ("rank_bm25", "rank_bm25.py:79", "k1"): BM + "def test_x():\n    assert list(BM25Okapi(C).get_scores(['d'])) == list(BM25Okapi(C, k1=1.5).get_scores(['d']))\n",
 ("itsdangerous", "src/itsdangerous/timed.py:103", ""): TS + "def test_x():\n    with pytest.raises(BadSignature) as e: TimestampSigner('k').unsign(b'no-separator')\n    assert type(e.value) is BadSignature\n",
 ("itsdangerous", "src/itsdangerous/signer.py:231", ""): TS + "def test_x():\n    with pytest.raises(BadSignature): Signer('k').unsign(b'value.a')   # 'a' is not valid base64\n",
 ("itsdangerous", "src/itsdangerous/timed.py:141", ""): TS + "def test_x():\n    s=Fixed('k'); t=s.sign(b'v'); s.now+=10\n    assert s.unsign(t, max_age=10)==b'v'   # exactly at the limit is still valid\n",
 ("itsdangerous", "src/itsdangerous/timed.py:148", ""): TS + "def test_x():\n    s=Fixed('k')\n    assert s.unsign(s.sign(b'v'), max_age=10)==b'v'   # verified in the same second\n",
 ("itsdangerous", "src/itsdangerous/signer.py:28", ""): None,
 ("tenacity", "tenacity/_utils.py:77", ""): "from tenacity._utils import to_ordinal\ndef test_x():\n    assert to_ordinal(31)=='31st' and to_ordinal(32)=='32nd'\n",
 ("tenacity", "tenacity/wait.py:83", "min"): "import tenacity as t\ndef test_x():\n    w=t.wait_random()\n    assert min(w(None) for _ in range(200)) < 0.5\n",
 ("tenacity", "tenacity/wait.py:83", "max"): "import tenacity as t\ndef test_x():\n    w=t.wait_random()\n    assert max(w(None) for _ in range(200)) <= 1\n",
 ("tenacity", "tenacity/wait.py:187", "start"): "import types, tenacity as t\ndef test_x():\n    assert t.wait_incrementing()(types.SimpleNamespace(attempt_number=1))==0\n",
 ("tenacity", "tenacity/wait.py:188", "increment"): "import types, tenacity as t\ndef test_x():\n    assert t.wait_incrementing()(types.SimpleNamespace(attempt_number=2))==100\n",
 ("cachetools", "src/cachetools/__init__.py:814", ""): "from cachetools import TLRUCache\ndef test_x():\n    c=TLRUCache(9, ttu=lambda k,v,n:v, timer=lambda:0)\n    c['a']=10; c['a']=5; c.expire()   # the stale entry expires later, so it stays in the heap\n    assert len(c._TLRUCache__order)==2\n",
 ("cachetools", "src/cachetools/__init__.py:708", "__HEAP_CLEANUP_FACTOR"): "from cachetools import TLRUCache\ndef test_x():\n    c=TLRUCache(9, ttu=lambda k,v,n:v, timer=lambda:0)\n    for v in (10,9,5): c['a']=v\n    c.expire()\n    assert len(c._TLRUCache__order)==1\n",
 ("cachetools", "src/cachetools/__init__.py:593", ""): None,
 ("cachetools", "src/cachetools/func.py:39", "maxsize"): "from cachetools.func import fifo_cache\ndef test_x():\n    f=fifo_cache()(lambda x:x)\n    for i in range(200): f(i)\n    assert f.cache_info().currsize==128\n",
 ("cachetools", "src/cachetools/func.py:95", "ttl"): "from cachetools.func import ttl_cache\ndef test_x():\n    now=[0]\n    f=ttl_cache(timer=lambda:now[0])(lambda x:x)\n    f(1); now[0]=700; f(1)\n    assert f.cache_info().misses==2\n",
 ("rank_bm25", "rank_bm25.py:79", "b"): BM + "def test_x():\n    assert list(BM25Okapi(C).get_scores(['d'])) == list(BM25Okapi(C, b=0.75).get_scores(['d']))\n",
 ("rank_bm25", "rank_bm25.py:138", "delta"): BM + "def test_x():\n    assert list(BM25L(C).get_scores(['d'])) == list(BM25L(C, delta=0.5).get_scores(['d']))\n",
 ("rank_bm25", "rank_bm25.py:176", "delta"): BM + "def test_x():\n    assert list(BM25Plus(C).get_scores(['d'])) == list(BM25Plus(C, delta=1).get_scores(['d']))\n",
 ("tenacity", "tenacity/_utils.py:92", ""): "import functools\nfrom tenacity._utils import get_callback_name\ndef test_x():\n    assert get_callback_name(functools.partial(print))   # a partial has no __qualname__\n",
 ("tenacity", "tenacity/__init__.py:491", ""): "import pytest, tenacity as t\ndef test_x():\n    seen=[]\n    r=t.Retrying(stop=lambda rs: seen.append(rs.idle_for) or len(seen)==3, wait=t.wait_fixed(2), sleep=lambda s: None)\n    with pytest.raises(t.RetryError): r(lambda: 1/0)\n    assert seen==[0,2,4]   # total time spent waiting, as a stop rule sees it\n",
 ("cachetools", "src/cachetools/__init__.py:720", ""): "from cachetools import TLRUCache\ndef test_x():\n    c=TLRUCache(9, ttu=lambda k,v,n:5, timer=lambda:0)\n    c['a']=1; c['b']=2\n    assert [k for k,_ in c.expire(9)]==['a','b']   # ties leave in insertion order\n",
}
