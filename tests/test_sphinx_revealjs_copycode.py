from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from typing import TYPE_CHECKING
from unittest import mock
from urllib.error import URLError

import pytest
from sphinx.errors import ExtensionError, SphinxError

from sphinx_revealjs_copycode import prepare_copycode_plugin

from .helpers import (
    assert_html_has_script_tag_with_src,
    assert_revealjs_script_tag_with_code,
)

if TYPE_CHECKING:
    from pathlib import Path

    from sphinx.testing.util import SphinxTestApp


def assert_directory_exists(expected_directory: Path) -> None:
    assert expected_directory.exists()
    assert expected_directory.is_dir()


def assert_file_exists(expected_file: Path) -> None:
    assert expected_file.exists()
    assert expected_file.is_file()


def assert_copycode_static_files_exist(
    expected_copycode_directory: Path,
) -> None:
    assert_file_exists(expected_copycode_directory / "copycode.js")
    assert_file_exists(expected_copycode_directory / "copycode.css")
    assert_file_exists(expected_copycode_directory / "copycode.mjs")


@pytest.mark.sphinx("revealjs", testroot="single-plugin-copycode")
def test_arrange_copycode_plugin(
    app: SphinxTestApp,
) -> None:
    app.build()

    expected_copycode_directory = (
        app.outdir / "_static/revealjs/plugin/copycode"
    )
    assert_directory_exists(expected_copycode_directory)
    assert_copycode_static_files_exist(expected_copycode_directory)


@pytest.mark.sphinx("revealjs", testroot="single-plugin-copycode")
def test_script_src_copycode_plugin(app: SphinxTestApp) -> None:
    # ref: https://github.com/attakei/sphinx-revealjs/blob/v3.2.0/tests/test_configurations/test_scripts.py#L21  # noqa: E501
    app.build()

    contents = (app.outdir / "index.html").read_text()
    assert_html_has_script_tag_with_src(
        contents, "_static/revealjs/plugin/copycode/copycode.js"
    )


@pytest.mark.sphinx("revealjs", testroot="single-plugin-copycode")
def test_script_refer_copycode(app: SphinxTestApp) -> None:
    # ref: https://github.com/attakei/sphinx-revealjs/blob/v3.2.0/tests/test_configurations/test_scripts.py#L50  # noqa: E501
    app.build()

    contents = (app.outdir / "index.html").read_text()
    assert_revealjs_script_tag_with_code(contents, "CopyCode,")


@pytest.mark.sphinx("revealjs", testroot="with-other-revealjs-plugins")
def test_script_src_copycode_plugin_with_other_plugins(
    app: SphinxTestApp,
) -> None:
    app.build()

    contents = (app.outdir / "index.html").read_text()
    assert_html_has_script_tag_with_src(
        contents, "_static/revealjs/plugin/copycode/copycode.js"
    )


@pytest.mark.sphinx("revealjs", testroot="with-other-revealjs-plugins")
def test_script_refer_copycode_with_other_plugins(app: SphinxTestApp) -> None:
    app.build()

    contents = (app.outdir / "index.html").read_text()
    assert_revealjs_script_tag_with_code(contents, "CopyCode,")


@pytest.mark.sphinx("revealjs", testroot="custom-copycode-version")
def test_custom_copycode_version(app: SphinxTestApp) -> None:
    app.build()

    expected_copycode_directory = (
        app.outdir / "_static/revealjs/plugin/copycode"
    )
    assert_directory_exists(expected_copycode_directory)
    assert_file_exists(expected_copycode_directory / "copycode.js")
    assert_file_exists(expected_copycode_directory / "copycode.css")
    assert_file_exists(expected_copycode_directory / "copycode.esm.js")


@pytest.mark.sphinx("html", testroot="single-plugin-copycode")
def test_non_revealjs_builder_does_not_download_plugin(
    make_app,
    app_params,
    monkeypatch: pytest.MonkeyPatch,
    copycode_cache: Path,
) -> None:
    mock_urlopen = mock.MagicMock(side_effect=URLError("offline"))
    monkeypatch.setattr("sphinx_revealjs_copycode.urlopen", mock_urlopen)

    args, kwargs = app_params
    app = make_app(*args, **kwargs)
    app.build()

    mock_urlopen.assert_not_called()
    assert not copycode_cache.exists()
    assert not (app.outdir / "_static/revealjs/plugin/copycode").exists()


@pytest.mark.sphinx("revealjs", testroot="single-plugin-copycode")
def test_cache_is_reused_in_a_fresh_build_offline(
    make_app, app_params, tmp_path: Path, copycode_download
) -> None:
    args, kwargs = app_params
    first = make_app(*args, **dict(kwargs, builddir=tmp_path / "first"))
    first.build()
    copycode_download.assert_called_once()
    copycode_download.reset_mock(side_effect=True)
    copycode_download.side_effect = URLError("offline")

    second = make_app(*args, **dict(kwargs, builddir=tmp_path / "second"))
    second.build()

    copycode_download.assert_not_called()
    assets = second.outdir / "_static/revealjs/plugin/copycode"
    assert_copycode_static_files_exist(assets)
    assert (assets / "copycode.js").read_text() == "v1.3.0"
    assert_html_has_script_tag_with_src(
        (second.outdir / "index.html").read_text(),
        "_static/revealjs/plugin/copycode/copycode.js",
    )


@pytest.mark.sphinx("revealjs", testroot="single-plugin-copycode")
def test_cache_is_keyed_by_tag(
    make_app, app_params, tmp_path: Path, copycode_download
) -> None:
    args, kwargs = app_params
    versions = [
        ("v1.3.0", "copycode.mjs"),
        ("v1.2.0", "copycode.esm.js"),
        ("v1.3.0", "copycode.mjs"),
    ]
    for build, (tag, module) in enumerate(versions):
        app = make_app(
            *args,
            **dict(
                kwargs,
                builddir=tmp_path / str(build),
                confoverrides={"revealjs_copycode_tag": tag},
            ),
        )
        app.build()
        assets = app.outdir / "_static/revealjs/plugin/copycode"
        for filename in ("copycode.js", "copycode.css", module):
            assert (assets / filename).read_text() == tag

    archive_url = (
        "https://github.com/Martinomagnifico/reveal.js-copycode/"
        "archive/refs/tags/"
    )
    assert copycode_download.call_args_list == [
        mock.call(f"{archive_url}v1.3.0.zip"),
        mock.call(f"{archive_url}v1.2.0.zip"),
    ]


@pytest.mark.sphinx("revealjs", testroot="single-plugin-copycode")
@pytest.mark.parametrize("failure", ["download", "missing_assets"])
def test_failed_cache_fill_is_retried(
    make_app,
    app_params,
    tmp_path: Path,
    copycode_cache: Path,
    copycode_archive,
    copycode_download,
    failure: str,
) -> None:
    args, kwargs = app_params
    complete_download = copycode_download.side_effect
    expected_error: type[SphinxError]
    if failure == "download":
        copycode_download.side_effect = URLError("offline")
        expected_error = ExtensionError
    else:
        copycode_download.side_effect = lambda url: copycode_archive(
            "v1.3.0", missing_css=True
        )
        expected_error = SphinxError

    with pytest.raises(expected_error):
        make_app(*args, **dict(kwargs, builddir=tmp_path / "failed"))

    assert not (copycode_cache / "v1.3.0").exists()
    assert not list(copycode_cache.glob("*"))

    copycode_download.side_effect = complete_download
    app = make_app(*args, **dict(kwargs, builddir=tmp_path / "retry"))
    app.build()

    assert copycode_download.call_count == 2
    assert_copycode_static_files_exist(
        app.outdir / "_static/revealjs/plugin/copycode"
    )


def test_concurrent_cache_misses_download_once(copycode_download) -> None:
    app = mock.Mock(
        builder=mock.Mock(name="builder"),
        config=mock.Mock(revealjs_copycode_tag="v1.3.0"),
    )
    app.builder.name = "revealjs"
    barrier = Barrier(2, timeout=5)

    def prepare() -> None:
        barrier.wait()
        prepare_copycode_plugin(app)

    with ThreadPoolExecutor(max_workers=2) as pool:
        builds = [pool.submit(prepare) for _ in range(2)]
        for build in builds:
            build.result()

    copycode_download.assert_called_once()
