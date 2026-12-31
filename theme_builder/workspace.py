# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

"""Theme workspace (file access) and the in-memory theme being edited."""
import logging
from pathlib import Path

from theme_builder.terminal_colors import adjust_channel
from utils.theme_files import (COLOR_KEYS, list_themes, load_theme, normalize_color, read_active_theme,
                               set_active_theme, theme_directories, validate_theme_name, write_theme)


logger = logging.getLogger(__name__)


class ThemeWorkspace:
    """Lists, loads, saves and activates themes for one SubSpace installation.

    Themes are always saved to the writable theme directory. Bundled themes are
    read-only; saving one under its own name creates an installed override.
    """

    def __init__(self, theme_directory, bundled_directory, config_path):
        self.theme_directory = Path(theme_directory)
        self.config_path = Path(config_path)
        self.directories = theme_directories(self.theme_directory, bundled_directory)

    def themes(self):
        return list_themes(self.directories)

    def names(self):
        return {theme.name for theme in self.themes()}

    def load(self, name):
        logger.info("Loading color theme %s.", name)
        return load_theme(name, self.directories)

    def save(self, name, colors):
        return write_theme(self.theme_directory, name, colors)

    def active_theme(self):
        return read_active_theme(self.config_path)

    def activate(self, name):
        set_active_theme(self.config_path, name)


class ThemeDraft:
    """Colors being edited, tracked against the last saved values."""

    def __init__(self, name, colors, saved=True):
        self.name = validate_theme_name(name)
        self.colors = {key: normalize_color(colors[key]) for key in COLOR_KEYS}
        self.saved_colors = dict(self.colors) if saved else None
        self.selected = 0

    @property
    def selected_key(self):
        return COLOR_KEYS[self.selected]

    @property
    def dirty(self):
        return self.saved_colors is None or self.colors != self.saved_colors

    def is_changed(self, key):
        return self.saved_colors is None or self.colors[key] != self.saved_colors[key]

    def move(self, delta):
        self.selected = (self.selected + delta) % len(COLOR_KEYS)

    def set_color(self, value):
        self.colors[self.selected_key] = normalize_color(value)

    def adjust(self, channel, delta):
        self.colors[self.selected_key] = adjust_channel(self.colors[self.selected_key], channel, delta)

    def revert_selected(self):
        if self.saved_colors is not None:
            self.colors[self.selected_key] = self.saved_colors[self.selected_key]

    def mark_saved(self, name):
        self.name = validate_theme_name(name)
        self.saved_colors = dict(self.colors)
