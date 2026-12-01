# Copyright (c) 2024 Bytedance Ltd. and/or its affiliates
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

# The file name carries the package prefix: libs/*/tests have no __init__.py, so
# two test modules with the same basename break `pytest libs` collection.
import email
import tarfile
import zipfile
from pathlib import Path, PurePosixPath

import hatchling.build
import pytest
from hiagent_observe import VERSION

PACKAGE_DIR = Path(__file__).resolve().parents[1]
DIST_VERSION = VERSION.removeprefix("v")


@pytest.fixture(scope="module")
def distributions(tmp_path_factory):
    output = tmp_path_factory.mktemp("observe-distributions")
    # Call the PEP 517 hooks of the hatchling locked in the dev group, from the
    # package's own directory: no uv binary, cache or network needed, and it works
    # in the repository (libs/observe) as well as in an unpacked sdist.
    with pytest.MonkeyPatch.context() as patch:
        patch.chdir(PACKAGE_DIR)
        hatchling.build.build_wheel(str(output))
        hatchling.build.build_sdist(str(output))
    return output


def test_wheel_paths_version_and_license(distributions):
    (wheel,) = distributions.glob("*.whl")
    with zipfile.ZipFile(wheel) as archive:
        names = archive.namelist()
        for entry in archive.infolist():
            path = PurePosixPath(entry.filename)
            normalized = path.as_posix() + ("/" if entry.is_dir() else "")
            assert not path.is_absolute() and ".." not in path.parts
            assert "\\" not in entry.filename
            assert entry.filename == normalized, entry.filename
        (metadata_path,) = (n for n in names if n.endswith(".dist-info/METADATA"))
        dist_info = metadata_path.removesuffix("METADATA")
        assert dist_info == f"hiagent_observe-{DIST_VERSION}.dist-info/"
        # Anything else would land at the top of site-packages.
        stray = [n for n in names if not n.startswith(("hiagent_observe/", dist_info))]
        assert stray == []
        assert "hiagent_observe/__init__.py" in names
        assert "hiagent_observe/helper.py" in names
        assert "hiagent_observe/semconv/__init__.py" in names

        metadata = email.message_from_bytes(archive.read(metadata_path))
        assert metadata["Name"] == "hiagent-observe"
        # VERSION is the runtime version; it must name the release being built.
        assert metadata["Version"] == DIST_VERSION
        assert metadata["License-Expression"] == "Apache-2.0"
        assert "LICENSE" in metadata.get_all("License-File", [])
        packaged_license = archive.read(f"{dist_info}licenses/LICENSE")
        assert packaged_license == (PACKAGE_DIR / "LICENSE").read_bytes()


def test_source_archive_paths(distributions):
    (source,) = distributions.glob("*.tar.gz")
    with tarfile.open(source) as archive:
        names = archive.getnames()
    for name in names:
        path = PurePosixPath(name)
        assert not path.is_absolute() and ".." not in path.parts
        assert "\\" not in name
        assert name == path.as_posix(), name
    roots = {PurePosixPath(name).parts[0] for name in names}
    assert roots == {f"hiagent_observe-{DIST_VERSION}"}
    (root,) = roots
    assert f"{root}/LICENSE" in names
    assert f"{root}/hiagent_observe/__init__.py" in names
    assert not any(name.startswith(f"{root}/samples/") for name in names)
