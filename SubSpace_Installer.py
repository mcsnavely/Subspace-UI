import argparse
import logging
from pathlib import Path
import sys
import json
import subprocess
import tempfile

from PyQt5 import QtWidgets

from installer.wizard import InstallerWizard
from installer.core import child_environment, extract_client, verify_payload
from utils.color_scheme import apply_color_scheme


def main():
    parser = argparse.ArgumentParser(description="Install a new SubSpace server and desktop client.")
    parser.add_argument("--payload", type=Path, help="Development payload directory (bundled when frozen).")
    parser.add_argument("--verify-bundle", action="store_true",
                        help="Verify embedded checksums and frozen client startup without installing.")
    arguments = parser.parse_args()
    if sys.platform not in ("darwin", "linux"):
        parser.error("This installer supports macOS and Linux.")
    payload = arguments.payload or Path(__file__).resolve().parent / "payload"
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    if arguments.verify_bundle:
        manifest = verify_payload(payload)
        with tempfile.TemporaryDirectory(prefix="subspace-verify-") as temporary:
            client = Path(temporary) / "SubSpace-client"
            extract_client(payload / "client.zip", client)
            subprocess.run([str(client), "--help"], check=True,
                           capture_output=True, env=child_environment(), timeout=60)
        print(json.dumps(manifest, indent=2))
        return 0
    app = QtWidgets.QApplication(sys.argv)
    apply_color_scheme(app, "brown")
    wizard = InstallerWizard(payload)
    wizard.show()
    return app.exec_()


if __name__ == "__main__":
    sys.exit(main())
