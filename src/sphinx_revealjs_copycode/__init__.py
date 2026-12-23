from __future__ import annotations

import shutil
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING
from urllib.request import urlopen
from zipfile import ZipFile

from filelock import FileLock
from platformdirs import user_cache_path
from sphinx.errors import SphinxError
from sphinx.util import logging
from sphinx.util.fileutil import copy_asset
from sphinx.util.typing import ExtensionMetadata

if TYPE_CHECKING:
    from sphinx.application import Sphinx
    from sphinx.config import Config

__version__ = "0.4.5"
logger = logging.getLogger(__name__)


def get_copycode_cache_dir(tag: str) -> Path:
    if Path(tag).name != tag or tag in ("", ".", ".."):
        raise SphinxError(f"Invalid Reveal.js CopyCode plugin tag: {tag!r}")
    return user_cache_path("sphinx-revealjs-copycode") / "copycode" / tag


def has_copycode_assets(directory: Path) -> bool:
    return all(
        (directory / filename).is_file()
        for filename in ("copycode.js", "copycode.css")
    )


def download_copycode_plugin(tag: str, version_dir: Path) -> None:
    logger.info("Downloading Reveal.js CopyCode plugin version %s", tag)
    url = (
        "https://github.com/Martinomagnifico/reveal.js-copycode/"
        f"archive/refs/tags/{tag}.zip"
    )
    with urlopen(url) as response:
        bytes_stream = BytesIO(response.read())

    version_number = tag.removeprefix("v")
    archive_dir = f"reveal.js-copycode-{version_number}/plugin/copycode"
    version_dir.parent.mkdir(parents=True, exist_ok=True)
    with (
        ZipFile(bytes_stream) as archive,
        TemporaryDirectory(dir=version_dir.parent) as tmpdir,
    ):
        archive.extractall(
            tmpdir,
            (
                member
                for member in archive.namelist()
                if member.startswith(f"{archive_dir}/")
            ),
        )
        src_dir = Path(tmpdir) / archive_dir
        if not has_copycode_assets(src_dir):
            raise SphinxError(
                f"Missing assets in Reveal.js CopyCode plugin version {tag}"
            )
        src_dir.rename(version_dir)

    logger.info("✅ Installed Reveal.js CopyCode plugin version %s", tag)


def tweak_builder_config(app: Sphinx, config: Config) -> None:
    revealjs_script_plugins = [
        plugin
        for plugin in config.revealjs_script_plugins
        if plugin["name"] != "CopyCode"
    ]
    revealjs_script_plugins.append(
        {
            "name": "CopyCode",
            "src": "revealjs/plugin/copycode/copycode.js",
        }
    )
    config.revealjs_script_plugins = revealjs_script_plugins


def prepare_copycode_plugin(app: Sphinx) -> None:
    if app.builder.name != "revealjs":
        return

    tag = app.config.revealjs_copycode_tag
    version_dir = get_copycode_cache_dir(tag)
    if not has_copycode_assets(version_dir):
        lock_path = version_dir.parent.parent / "locks" / f"{tag}.lock"
        with FileLock(lock_path):
            if not has_copycode_assets(version_dir):
                if version_dir.is_dir() and not version_dir.is_symlink():
                    shutil.rmtree(version_dir)
                else:
                    version_dir.unlink(missing_ok=True)
                download_copycode_plugin(tag, version_dir)
                return
    logger.info("✅ Using cached Reveal.js CopyCode plugin version %s", tag)


def copy_copycode_assets(app: Sphinx, exc):
    if app.builder.name != "revealjs":
        return
    if exc is not None:  # Build failed
        return

    tag = app.config.revealjs_copycode_tag

    src_dir = get_copycode_cache_dir(tag)

    dest_dir = app.outdir / "_static" / "revealjs" / "plugin" / "copycode"
    dest_dir.mkdir(parents=True, exist_ok=True)

    copy_asset(src_dir, dest_dir)


def setup(app: Sphinx) -> ExtensionMetadata:
    metadata = ExtensionMetadata(
        version=__version__, parallel_read_safe=False, parallel_write_safe=True
    )

    app.add_config_value("revealjs_copycode_tag", "v1.3.0", "html")

    app.connect("config-inited", tweak_builder_config)
    app.connect("builder-inited", prepare_copycode_plugin)
    app.connect("build-finished", copy_copycode_assets)

    return metadata
