# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import argparse
import logging
from pathlib import Path
import sys


def parse_arguments(argv=None):
    parser = argparse.ArgumentParser(description="SubSpace Server menu-bar manager.")
    parser.add_argument("--run-server", nargs=2, metavar=("KIND", "PATH"),
                        help="Run one server in the foreground (used by launchd).")
    parser.add_argument("--version", action="store_true", help="Print the manager version and exit.")
    return parser.parse_args(argv)


def main(argv=None):
    arguments = parse_arguments(argv)
    if arguments.version:
        from server_manager import __version__
        print(f"SubSpace Server {__version__}")
        return 0
    if arguments.run_server:
        # The supervisor must stay free of Qt so it can run headless under launchd.
        from server_manager import supervisor
        from server_manager.runtime import ServerTarget
        logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
        kind, path = arguments.run_server
        return supervisor.run(ServerTarget(kind, Path(path)))
    from server_manager.ui.app import main as run_application
    return run_application()


if __name__ == "__main__":
    sys.exit(main())
