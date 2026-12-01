from importlib.metadata import version

from hiagent_api.base import VERSION


def test_runtime_version_matches_installed_distribution():
    # VERSION goes into the User-Agent; it must name the release actually installed.
    assert VERSION == version("hiagent-api")
