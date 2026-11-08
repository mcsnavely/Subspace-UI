import argparse
from pathlib import Path
import shutil
import tempfile

from plugins.bundle import build_bundle


EXAMPLE = Path(__file__).resolve().parent


def prepare_client(destination):
    shutil.copytree(EXAMPLE / "client", destination, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    shutil.copyfile(EXAMPLE.parent / "zork1/client/ansi_terminal.py", destination / "ansi_terminal.py")
    shutil.copyfile(EXAMPLE / "README.md", destination / "README.md")


def build(jar, output):
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="system-graffiti-build-") as directory:
        client = Path(directory) / "client"
        prepare_client(client)
        return build_bundle(EXAMPLE / "plugin.json", Path(jar), client, Path(output))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build the self-contained System Graffiti plugin installer.")
    parser.add_argument("--jar", required=True)
    parser.add_argument("--output", default=str(EXAMPLE / "dist/system-graffiti.zip"))
    arguments = parser.parse_args()
    print(build(arguments.jar, arguments.output))
