import email
import re
import zipfile
from pathlib import Path

import hatchling.build
import pytest
from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet

PACKAGE_DIR = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def metadata(tmp_path_factory):
    # Build from the source under test, not the installed metadata, which keeps the
    # old requirements until the environment is synced again.
    output = tmp_path_factory.mktemp("hibot-wheel")
    with pytest.MonkeyPatch.context() as patch:
        patch.chdir(PACKAGE_DIR)
        wheel = output / hatchling.build.build_wheel(str(output))
    with zipfile.ZipFile(wheel) as archive:
        (path,) = (n for n in archive.namelist() if n.endswith(".dist-info/METADATA"))
        return email.message_from_bytes(archive.read(path))


def _httpx(metadata):
    requirements = [Requirement(r) for r in metadata.get_all("Requires-Dist", [])]
    (httpx,) = (r for r in requirements if r.name == "httpx")
    return httpx.specifier


def test_httpx_stays_below_1(metadata):
    specifier = _httpx(metadata)
    # httpx 1.0 pre-releases drop USE_CLIENT_DEFAULT, which hibot's client uses, so
    # `pip install --pre hibot` must not resolve to them.
    assert specifier.contains("0.29.0", prereleases=True)
    assert not specifier.contains("1.0.dev6", prereleases=True)
    assert not specifier.contains("1.0.0", prereleases=True)


def test_readme_states_the_declared_httpx_range(metadata):
    # The README is the PyPI project description; it must not promise another range.
    stated = re.search(r"`httpx([^`]*)`", metadata.get_payload())
    assert stated, "README no longer states the httpx requirement"
    assert SpecifierSet(stated.group(1)) == _httpx(metadata)
