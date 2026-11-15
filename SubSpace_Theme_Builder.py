import argparse
import logging
from pathlib import Path
import sys

from config import DEFAULT_CONFIG_PATH
from theme_builder.app import run
from theme_builder.workspace import ThemeWorkspace
from utils.theme_files import BUNDLED_THEME_DIRECTORY, INSTALLED_THEME_DIRECTORY


logger = logging.getLogger("theme_builder")


def parse_arguments(argv):
    parser = argparse.ArgumentParser(
        description="Build, edit and install SubSpace client color themes in a terminal.")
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
    for theme in workspace.themes():
        flags = ["active"] if theme.name == active else []
        flags.append("built-in" if theme.built_in else "installed")
        print("{}\t{}\t{}".format(theme.name, ",".join(flags), theme.path))


def main(argv=None):
    parser, arguments = parse_arguments(argv)
    log_file = arguments.log_file or arguments.config.parent / "theme-builder.log"
    # Logging to the terminal would corrupt the curses screen.
    logging.basicConfig(filename=log_file, level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    workspace = ThemeWorkspace(arguments.theme_dir, BUNDLED_THEME_DIRECTORY, arguments.config)
    if arguments.list:
        print_themes(workspace)
        return 0
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        parser.error("the interactive theme builder needs a terminal; use --list for scripts")
    try:
        return run(workspace)
    except Exception:
        logger.exception("Theme builder failed.")
        raise


if __name__ == "__main__":
    sys.exit(main())
