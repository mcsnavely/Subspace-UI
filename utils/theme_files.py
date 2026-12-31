# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

"""Qt-free reading, writing and discovery of SubSpace color theme files.

Shared by the Qt client (utils.color_scheme) and the PyQt theme builder, so
it must not import PyQt6.
"""
from configparser import ConfigParser
from dataclasses import dataclass
import logging
import os
from pathlib import Path
import re
import tempfile

from config import DEFAULT_CONFIG_PATH, SYSTEM_COLOR_SCHEME


logger = logging.getLogger(__name__)
THEME_SUFFIX = ".properties"
THEME_SECTION = "colors"
# Inside a frozen executable this is the read-only bundled copy.
BUNDLED_THEME_DIRECTORY = Path(__file__).resolve().parent.parent / "color_scheme"
# Beside the executable (or repository root when run from source); writable.
INSTALLED_THEME_DIRECTORY = DEFAULT_CONFIG_PATH.parent.resolve() / "color_scheme"
COLOR_DESCRIPTIONS = {
    "window": "Window and panel background",
    "window_text": "Labels and general text",
    "base": "Entry, list and table background",
    "alternate_base": "Alternating list/table rows",
    "text": "Entry, list and table text",
    "button": "Button and tab background",
    "button_text": "Button and tab text",
    "highlight": "Selection and active tab",
    "highlighted_text": "Selected item text",
    "tooltip_base": "Tooltip background",
    "tooltip_text": "Tooltip text",
    "link": "Hyperlinks",
    "link_visited": "Visited hyperlinks",
    "light": "Bevel highlight edge",
    "midlight": "Bevel, between light and button",
    "mid": "Borders and separators",
    "dark": "Bevel shadow edge",
    "shadow": "Darkest drop shadow",
    "bright_text": "High-contrast warning text",
    "disabled_text": "Disabled text",
    "attention": "Unread alerts, incoming messages",
    "attention_selected": "Unread alert on selected button",
    "outgoing": "Outgoing network messages",
}
COLOR_KEYS = tuple(COLOR_DESCRIPTIONS)
_NAME_PATTERN = re.compile(r"[A-Za-z0-9_-]+")
_COLOR_PATTERN = re.compile(r"#[0-9a-fA-F]{6}")


@dataclass(frozen=True)
class ThemeEntry:
    name: str
    path: Path
    built_in: bool


def validate_theme_name(name):
    if not isinstance(name, str) or not _NAME_PATTERN.fullmatch(name):
        raise ValueError("Color scheme must be a base filename, such as brown or dark")
    return name


def normalize_color(value):
    value = value.strip() if isinstance(value, str) else value
    if not isinstance(value, str) or not _COLOR_PATTERN.fullmatch(value):
        raise ValueError("Invalid color {!r}: expected #RRGGBB".format(value))
    return value.lower()


def theme_directories(installed=None, bundled=None):
    """Search order: user-installed themes override bundled themes of the same name."""
    installed = INSTALLED_THEME_DIRECTORY if installed is None else installed
    bundled = BUNDLED_THEME_DIRECTORY if bundled is None else bundled
    directories = [Path(installed)]
    if Path(bundled).resolve() != Path(installed).resolve():
        directories.append(Path(bundled))
    return tuple(directories)


def find_theme(name, directories=None):
    validate_theme_name(name)
    directories = theme_directories() if directories is None else directories
    candidates = [Path(directory) / (name + THEME_SUFFIX) for directory in directories]
    for path in candidates:
        if path.is_file():
            return path
    raise FileNotFoundError("Color scheme file not found: {}".format(
        ", ".join(str(path) for path in candidates)))


def read_theme(path):
    """Return every color key mapped to a normalized #rrggbb value."""
    path = Path(path)
    parser = ConfigParser(interpolation=None)
    if not parser.read(path, encoding="utf-8"):
        raise FileNotFoundError("Color scheme file not found: {}".format(path))
    colors = {}
    for key in COLOR_KEYS:
        value = parser.get(THEME_SECTION, key)
        try:
            colors[key] = normalize_color(value)
        except ValueError:
            raise ValueError("Invalid color for {} in {}: expected #RRGGBB".format(key, path)) from None
    return colors


def load_theme(name, directories=None):
    return read_theme(find_theme(name, directories))


def list_themes(directories=None):
    """List themes by name; the first directory containing a name wins."""
    directories = theme_directories() if directories is None else tuple(directories)
    writable = Path(directories[0]).resolve() if directories else None
    themes = {}
    for directory in directories:
        directory = Path(directory)
        if not directory.is_dir():
            continue
        for path in sorted(directory.glob("*" + THEME_SUFFIX)):
            name = path.name[:-len(THEME_SUFFIX)]
            if (name in themes or name == SYSTEM_COLOR_SCHEME or not _NAME_PATTERN.fullmatch(name)
                    or not path.is_file()):
                continue
            themes[name] = ThemeEntry(name, path, directory.resolve() != writable)
    return [themes[name] for name in sorted(themes, key=str.lower)]


def format_theme(colors):
    missing = [key for key in COLOR_KEYS if key not in colors]
    if missing:
        raise ValueError("Theme is missing colors: {}".format(", ".join(missing)))
    lines = ["[{}]".format(THEME_SECTION)]
    lines.extend("{} = {}".format(key, normalize_color(colors[key])) for key in COLOR_KEYS)
    return "\n".join(lines) + "\n"


def write_theme(directory, name, colors):
    validate_theme_name(name)
    if name == SYSTEM_COLOR_SCHEME:
        raise ValueError("{} is reserved for the operating system's colors; choose another name".format(name))
    text = format_theme(colors)
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / (name + THEME_SUFFIX)
    logger.info("Saving color theme %s to %s.", name, path)
    try:
        _atomic_write(path, text, 0o644)
    except OSError:
        logger.exception("Failed to save color theme %s to %s.", name, path)
        raise
    logger.info("Saved color theme %s.", name)
    return path


def read_active_theme(config_path=DEFAULT_CONFIG_PATH):
    parser = ConfigParser(interpolation=None)
    if not parser.read(config_path, encoding="utf-8"):
        return None
    return parser.get("appearance", "color_scheme", fallback=SYSTEM_COLOR_SCHEME).strip()


def set_active_theme(config_path, name):
    """Select a theme in the client properties, preserving every other line."""
    validate_theme_name(name)
    path = Path(config_path).resolve()
    if not path.is_file():
        raise FileNotFoundError("Application properties file not found: {}".format(path))
    logger.info("Activating color theme %s in %s.", name, path)
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    setting = "color_scheme = {}\n".format(name)
    section = None
    insert_at = None
    replaced = False
    for index, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            section = stripped[1:-1].strip()
            if section == "appearance":
                insert_at = index + 1
            continue
        if section != "appearance":
            continue
        if stripped and not stripped.startswith(("#", ";")):
            insert_at = index + 1
        if re.match(r"\s*color_scheme\s*[=:]", line, re.IGNORECASE):
            lines[index] = setting
            replaced = True
    if not replaced:
        if insert_at is None:
            if lines and not lines[-1].endswith("\n"):
                lines[-1] += "\n"
            lines.extend(["\n", "[appearance]\n", setting])
        else:
            lines.insert(insert_at, setting)
    try:
        _atomic_write(path, "".join(lines), path.stat().st_mode & 0o777)
    except OSError:
        logger.exception("Failed to activate color theme %s in %s.", name, path)
        raise
    if read_active_theme(path) != name:
        raise ValueError("Could not activate color theme {} in {}".format(name, path))
    logger.info("Activated color theme %s.", name)


def _atomic_write(path, text, mode):
    descriptor, temporary = tempfile.mkstemp(prefix=".{}-".format(path.name), dir=path.parent)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as output:
            output.write(text)
            output.flush()
            os.fsync(output.fileno())
        os.chmod(temporary, mode)
        os.replace(temporary, path)
    except BaseException:
        if os.path.exists(temporary):
            os.unlink(temporary)
        raise
