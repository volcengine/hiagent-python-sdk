# The file name carries the package prefix: libs/*/tests have no __init__.py, so
# two test modules with the same basename break `pytest libs` collection.
import email
import tarfile
import zipfile
from pathlib import Path, PurePosixPath

import hatchling.build
import pytest
from hiagent_api.base import VERSION
from packaging.requirements import Requirement

PACKAGE_DIR = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def distributions(tmp_path_factory):
    output = tmp_path_factory.mktemp("api-distributions")
    # Call the PEP 517 hooks of the hatchling locked in the dev group, from the
    # package's own directory: no uv binary, cache or network needed, and it works
    # in the repository (libs/api) as well as in an unpacked sdist.
    with pytest.MonkeyPatch.context() as patch:
        patch.chdir(PACKAGE_DIR)
        hatchling.build.build_wheel(str(output))
        hatchling.build.build_sdist(str(output))
    return output


def test_wheel_installs_only_the_package(distributions):
    (wheel,) = distributions.glob("*.whl")
    with zipfile.ZipFile(wheel) as archive:
        names = archive.namelist()
        for entry in archive.infolist():
            path = PurePosixPath(entry.filename)
            normalized = path.as_posix() + ("/" if entry.is_dir() else "")
            assert not path.is_absolute() and ".." not in path.parts
            assert entry.filename == normalized, entry.filename
        (metadata_path,) = (n for n in names if n.endswith(".dist-info/METADATA"))
        dist_info = metadata_path.removesuffix("METADATA")
        assert dist_info == f"hiagent_api-{VERSION}.dist-info/"
        # Anything else would land at the top of site-packages (tests/, README.md...).
        stray = [n for n in names if not n.startswith(("hiagent_api/", dist_info))]
        assert stray == []
        assert "hiagent_api/up.py" in names
        assert "hiagent_api/_up_signer.py" in names

        metadata = email.message_from_bytes(archive.read(metadata_path))
        assert metadata["Name"] == "hiagent-api"
        assert metadata["Version"] == VERSION
        assert metadata["Summary"] == "HiAgent API SDK"
        assert metadata["License-Expression"] == "Apache-2.0"
        assert "LICENSE" in metadata.get_all("License-File", [])
        packaged_license = archive.read(f"{dist_info}licenses/LICENSE")
        assert packaged_license == (PACKAGE_DIR / "LICENSE").read_bytes()


def test_wheel_keeps_httpx_below_1(distributions):
    (wheel,) = distributions.glob("*.whl")
    with zipfile.ZipFile(wheel) as archive:
        (metadata_path,) = (
            n for n in archive.namelist() if n.endswith(".dist-info/METADATA")
        )
        metadata = email.message_from_bytes(archive.read(metadata_path))
    requirements = [Requirement(r) for r in metadata.get_all("Requires-Dist", [])]
    (httpx,) = (r for r in requirements if r.name == "httpx")
    # httpx 1.0 pre-releases drop TransportError, which httpx-sse 0.4 subclasses, so
    # `pip install --pre hiagent-api` must not resolve to them.
    assert httpx.specifier.contains("0.29.0", prereleases=True)
    assert not httpx.specifier.contains("1.0.dev6", prereleases=True)
    assert not httpx.specifier.contains("1.0.0", prereleases=True)


def test_source_archive_paths(distributions):
    (source,) = distributions.glob("*.tar.gz")
    with tarfile.open(source) as archive:
        names = archive.getnames()
    for name in names:
        path = PurePosixPath(name)
        assert not path.is_absolute() and ".." not in path.parts
        assert name == path.as_posix(), name
    roots = {PurePosixPath(name).parts[0] for name in names}
    assert roots == {f"hiagent_api-{VERSION}"}
    (root,) = roots
    assert f"{root}/LICENSE" in names
    assert f"{root}/hiagent_api/up.py" in names
    assert not any(name.startswith(f"{root}/examples/") for name in names)
