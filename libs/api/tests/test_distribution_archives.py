import email
import subprocess
import tarfile
import zipfile
from pathlib import Path, PurePosixPath

import pytest


@pytest.fixture(scope="module")
def distributions(tmp_path_factory):
    repository = Path(__file__).resolve().parents[3]
    output = tmp_path_factory.mktemp("api-distributions")
    subprocess.run(
        ["uv", "build", "--offline", "--package", "hiagent-api", "--out-dir", str(output)],
        cwd=repository,
        check=True,
        capture_output=True,
        text=True,
    )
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
        assert "hiagent_api/__init__.py" in names
        assert "hiagent_api/up.py" in names
        assert "hiagent_api/_up_signer.py" in names
        # Anything else would land at the top of site-packages (tests/, README.md...).
        assert all(
            name.startswith("hiagent_api/") or ".dist-info/" in name for name in names
        ), [n for n in names if not n.startswith("hiagent_api/")]
        (metadata_path,) = (n for n in names if n.endswith(".dist-info/METADATA"))
        metadata = email.message_from_bytes(archive.read(metadata_path))
        assert metadata["Name"] == "hiagent-api"


def test_source_archive_paths(distributions):
    (source,) = distributions.glob("*.tar.gz")
    with tarfile.open(source) as archive:
        names = archive.getnames()
    for name in names:
        path = PurePosixPath(name)
        assert not path.is_absolute() and ".." not in path.parts
        assert name == path.as_posix(), name
    roots = {PurePosixPath(name).parts[0] for name in names}
    assert len(roots) == 1
    (root,) = roots
    assert f"{root}/hiagent_api/up.py" in names
    assert not any(name.startswith(f"{root}/examples/") for name in names)
