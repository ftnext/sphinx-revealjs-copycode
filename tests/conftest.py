from io import BytesIO
from pathlib import Path
from unittest import mock
from zipfile import ZipFile

import pytest

pytest_plugins = ["sphinx.testing.fixtures"]
collect_ignore = ["roots"]


@pytest.fixture(scope="session")
def rootdir() -> Path:
    return Path(__file__).parent / "roots"


@pytest.fixture(autouse=True)
def copycode_cache(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    cache = tmp_path / "user-cache"
    monkeypatch.setattr(
        "sphinx_revealjs_copycode.user_cache_path", lambda appname: cache
    )
    return cache / "copycode"


@pytest.fixture
def copycode_archive():
    def make_archive(tag: str, *, missing_css: bool = False) -> BytesIO:
        archive = BytesIO()
        directory = (
            f"reveal.js-copycode-{tag.removeprefix('v')}/plugin/copycode"
        )
        module = "copycode.mjs" if tag == "v1.3.0" else "copycode.esm.js"
        with ZipFile(archive, "w") as zip_file:
            zip_file.writestr(f"{directory}/copycode.js", tag)
            zip_file.writestr(f"{directory}/{module}", tag)
            if not missing_css:
                zip_file.writestr(f"{directory}/copycode.css", tag)
        archive.seek(0)
        return archive

    return make_archive


@pytest.fixture(autouse=True)
def copycode_download(monkeypatch: pytest.MonkeyPatch, copycode_archive):
    def download(url: str) -> BytesIO:
        tag = url.removesuffix(".zip").rsplit("/", 1)[-1]
        return copycode_archive(tag)

    mock_urlopen = mock.Mock(side_effect=download)
    monkeypatch.setattr("sphinx_revealjs_copycode.urlopen", mock_urlopen)
    return mock_urlopen
