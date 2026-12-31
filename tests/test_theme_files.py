# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import os
import stat

import pytest

from utils import theme_files
from utils.theme_files import (BUNDLED_THEME_DIRECTORY, COLOR_KEYS, find_theme, format_theme, list_themes,
                               load_theme, normalize_color, read_active_theme, set_active_theme,
                               theme_directories, write_theme)


@pytest.fixture
def colors():
    return load_theme("dark", (BUNDLED_THEME_DIRECTORY,))


def test_written_theme_round_trips_in_canonical_order(tmp_path, colors):
    colors = dict(colors, window="#ABCDEF")
    path = write_theme(tmp_path / "new", "custom", colors)
    assert path == tmp_path / "new" / "custom.properties"
    assert load_theme("custom", (tmp_path / "new",)) == dict(colors, window="#abcdef")
    lines = path.read_text().splitlines()
    assert lines[0] == "[colors]"
    assert [line.split(" = ")[0] for line in lines[1:]] == list(COLOR_KEYS)
    assert stat.S_IMODE(path.stat().st_mode) == 0o644
    assert not [name for name in os.listdir(path.parent) if name.startswith(".")]


@pytest.mark.parametrize("value", ["#12345", "123456", "#12345g", None, 7])
def test_invalid_colors_are_rejected(value):
    with pytest.raises(ValueError, match="#RRGGBB"):
        normalize_color(value)


def test_incomplete_themes_cannot_be_written(tmp_path, colors):
    colors.pop("outgoing")
    with pytest.raises(ValueError, match="missing colors: outgoing"):
        format_theme(colors)
    with pytest.raises(ValueError, match="base filename"):
        write_theme(tmp_path, "../escape", colors)


def test_failed_write_removes_temporary_file(tmp_path, colors, monkeypatch):
    monkeypatch.setattr(theme_files.os, "replace", lambda *args: (_ for _ in ()).throw(OSError("disk full")))
    with pytest.raises(OSError, match="disk full"):
        write_theme(tmp_path, "custom", colors)
    assert list(tmp_path.iterdir()) == []


def test_installed_themes_override_bundled_themes(tmp_path, colors):
    installed, bundled = tmp_path / "installed", tmp_path / "bundled"
    write_theme(bundled, "shared", colors)
    write_theme(bundled, "stock", colors)
    write_theme(installed, "shared", dict(colors, window="#010203"))
    (installed / "bad name.properties").write_text("ignored")
    (installed / "folder.properties").mkdir()
    directories = theme_directories(installed, bundled)
    assert directories == (installed, bundled)
    themes = {theme.name: theme for theme in list_themes(directories)}
    assert set(themes) == {"shared", "stock"}
    assert not themes["shared"].built_in and themes["shared"].path.parent == installed
    assert themes["stock"].built_in
    assert find_theme("shared", directories).parent == installed
    assert load_theme("shared", directories)["window"] == "#010203"


def test_same_installed_and_bundled_directory_is_searched_once(tmp_path):
    assert theme_directories(tmp_path, tmp_path / "." ) == (tmp_path,)
    assert list_themes(()) == []


def test_missing_theme_names_every_searched_path(tmp_path):
    with pytest.raises(FileNotFoundError, match="first.*nope.properties.*second"):
        find_theme("nope", (tmp_path / "first", tmp_path / "second"))
    with pytest.raises(FileNotFoundError):
        theme_files.read_theme(tmp_path / "absent.properties")


def test_activation_replaces_setting_and_preserves_other_lines(tmp_path):
    path = tmp_path / "application.properties"
    path.write_text("[connection]\nhost = x\n\n[appearance]\n# keep me\nColor_Scheme: light\n\n[files]\na = b")
    path.chmod(0o600)
    set_active_theme(path, "ocean")
    assert path.read_text() == ("[connection]\nhost = x\n\n[appearance]\n# keep me\ncolor_scheme = ocean\n\n"
                                "[files]\na = b")
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert read_active_theme(path) == "ocean"


def test_activation_adds_setting_to_existing_section(tmp_path):
    path = tmp_path / "application.properties"
    path.write_text("[appearance]\nother = 1\n; note\n\n[files]\na = b\n")
    set_active_theme(path, "ocean")
    assert path.read_text() == "[appearance]\nother = 1\ncolor_scheme = ocean\n; note\n\n[files]\na = b\n"


def test_activation_appends_missing_section(tmp_path):
    path = tmp_path / "application.properties"
    path.write_text("[connection]\nhost = x")
    assert read_active_theme(path) == "system"
    set_active_theme(path, "ocean")
    assert path.read_text() == "[connection]\nhost = x\n\n[appearance]\ncolor_scheme = ocean\n"


def test_activation_through_symlink_updates_target(tmp_path):
    target = tmp_path / "real.properties"
    target.write_text("[appearance]\ncolor_scheme = light\n")
    link = tmp_path / "application.properties"
    link.symlink_to(target)
    set_active_theme(link, "ocean")
    assert link.is_symlink()
    assert read_active_theme(target) == "ocean"


def test_activation_failures_are_explicit(tmp_path, monkeypatch):
    with pytest.raises(FileNotFoundError, match="Application properties"):
        set_active_theme(tmp_path / "missing.properties", "ocean")
    with pytest.raises(ValueError, match="base filename"):
        set_active_theme(tmp_path / "missing.properties", "a/b")
    path = tmp_path / "application.properties"
    path.write_text("[appearance]\ncolor_scheme = light\n")
    monkeypatch.setattr(theme_files, "read_active_theme", lambda path: "light")
    with pytest.raises(ValueError, match="Could not activate"):
        set_active_theme(path, "ocean")
    monkeypatch.setattr(theme_files, "_atomic_write", lambda *args: (_ for _ in ()).throw(OSError("denied")))
    with pytest.raises(OSError, match="denied"):
        set_active_theme(path, "ocean")


def test_missing_configuration_has_no_active_theme(tmp_path):
    assert read_active_theme(tmp_path / "missing.properties") is None


def test_system_name_is_reserved_for_the_operating_system_theme(tmp_path):
    colors = theme_files.read_theme(BUNDLED_THEME_DIRECTORY / "light.properties")
    with pytest.raises(ValueError, match="reserved"):
        write_theme(tmp_path, "system", colors)
    (tmp_path / "system.properties").write_text(format_theme(colors))
    assert [theme.name for theme in list_themes([tmp_path])] == []
