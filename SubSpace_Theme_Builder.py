# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import argparse
import logging
from pathlib import Path
import sys

from config import DEFAULT_CONFIG_PATH, SYSTEM_COLOR_SCHEME
from theme_builder.app import run
from theme_builder.workspace import ThemeWorkspace
from utils.legal_notice import log_startup_notice
from utils.theme_files import BUNDLED_THEME_DIRECTORY, INSTALLED_THEME_DIRECTORY
from utils.version import UI_VERSION


logger = logging.getLogger("theme_builder")


def parse_arguments(argv):
    parser = argparse.ArgumentParser(
        description="Build, edit and install SubSpace client color themes.")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG_PATH,
                        help="Client properties whose [appearance] color_scheme is set when activating "
                             "(default: %(default)s).")
    parser.add_argument("--theme-dir", type=Path, default=INSTALLED_THEME_DIRECTORY,
                        help="Writable folder for saved themes (default: %(default)s).")
    parser.add_argument("--log-file", type=Path,
                        help="Log file (default: theme-builder.log beside the client properties).")
    parser.add_argument("--list", action="store_true", help="Print the available themes and exit.")
    return parser, parser.parse_args(argv)


def print_themes(workspace):
    active = workspace.active_theme()
    flags = ["active"] if active == SYSTEM_COLOR_SCHEME else []
    print("{}\t{}\t{}".format(SYSTEM_COLOR_SCHEME, ",".join(flags + ["built-in"]), "(operating system)"))
    for theme in workspace.themes():
        flags = ["active"] if theme.name == active else []
        flags.append("built-in" if theme.built_in else "installed")
        print("{}\t{}\t{}".format(theme.name, ",".join(flags), theme.path))


def main(argv=None):
    parser, arguments = parse_arguments(argv)
    log_file = arguments.log_file or arguments.config.parent / "theme-builder.log"
    # Keep application logs out of the graphical interface.
    logging.basicConfig(filename=log_file, level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    log_startup_notice(logger, "SubSpace Theme Builder", UI_VERSION)
    workspace = ThemeWorkspace(arguments.theme_dir, BUNDLED_THEME_DIRECTORY, arguments.config)
    if arguments.list:
        print_themes(workspace)
        return 0
    try:
        return run(workspace)
    except Exception as error:
        logger.error("Theme builder failed (%s).", type(error).__name__)
        raise


if __name__ == "__main__":
    sys.exit(main())
