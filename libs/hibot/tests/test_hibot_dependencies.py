from importlib.metadata import requires

from packaging.requirements import Requirement


def test_httpx_stays_below_1():
    (httpx,) = (Requirement(r) for r in requires("hibot") if r.startswith("httpx"))
    # httpx 1.0 pre-releases drop USE_CLIENT_DEFAULT, which hibot's client uses, so
    # `pip install --pre hibot` must not resolve to them.
    assert httpx.specifier.contains("0.29.0", prereleases=True)
    assert not httpx.specifier.contains("1.0.dev6", prereleases=True)
    assert not httpx.specifier.contains("1.0.0", prereleases=True)
