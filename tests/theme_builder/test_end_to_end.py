"""Drives the real theme builder in a pseudo-terminal, as a user would."""
import fcntl
import os
from pathlib import Path
import pty
import re
import struct
import subprocess
import sys
import termios
import time

from utils.color_scheme import load_color_scheme
from utils.theme_files import BUNDLED_THEME_DIRECTORY, load_theme, read_active_theme

ROOT = Path(__file__).resolve().parents[2]
ANSI = re.compile(rb"\x1b(\[[0-9;?]*[ -/]*[@-~]|[()][0-9A-Za-z]|[=>78])")


class Terminal:
    def __init__(self, command, rows=30, columns=110):
        self.master, slave = pty.openpty()
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", rows, columns, 0, 0))
        environment = dict(os.environ, TERM="xterm-256color", ESCDELAY="25")
        environment.pop("LINES", None)
        environment.pop("COLUMNS", None)
        self.process = subprocess.Popen(command, stdin=slave, stdout=slave, stderr=slave, cwd=ROOT,
                                        env=environment, close_fds=True)
        os.close(slave)
        self.output = b""

    def read(self, timeout=0.2):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                os.set_blocking(self.master, False)
                chunk = os.read(self.master, 65536)
            except (BlockingIOError, OSError):
                time.sleep(0.02)
                continue
            if not chunk:
                break
            self.output += chunk

    def wait_for(self, text, timeout=10):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            self.read(0.1)
            if text.encode() in ANSI.sub(b"", self.output):
                return
        raise AssertionError("Timed out waiting for {!r}; screen text: {!r}".format(
            text, ANSI.sub(b"", self.output)[-2000:]))

    def send(self, *keys):
        for key in keys:
            os.write(self.master, key.encode() if isinstance(key, str) else key)
            time.sleep(0.05)
            self.read(0.05)

    def close(self):
        if self.process.poll() is None:
            self.process.kill()
        self.process.wait(10)
        os.close(self.master)


def test_user_creates_edits_saves_and_activates_a_theme(tmp_path):
    config = tmp_path / "application.properties"
    config.write_text("[connection]\nhost = 127.0.0.1\n\n[appearance]\ncolor_scheme = brown\n")
    themes = tmp_path / "color_scheme"
    terminal = Terminal([sys.executable, "SubSpace_Theme_Builder.py", "--config", str(config),
                         "--theme-dir", str(themes)])
    down = b"\x1bOB"  # xterm application-cursor Down, as sent after curses enables keypad mode
    try:
        terminal.wait_for("Select a theme to edit")
        terminal.wait_for("SubSpace - Dashboard")
        terminal.send("n")
        terminal.wait_for("New theme name")
        terminal.send("ocean", "\r")
        terminal.wait_for("Press s to save")
        terminal.send(down, "\r")
        terminal.wait_for("window_text (#RRGGBB)")
        terminal.send(b"\x7f" * 7, "#123456", "\r", "R", "s")
        terminal.wait_for("Saved ocean")
        terminal.send("i")
        terminal.wait_for("Restart SubSpace-client")
        terminal.send("q")
        terminal.wait_for("Select a theme to edit")
        terminal.send("q")
        assert terminal.process.wait(10) == 0
    finally:
        terminal.close()
    base = load_theme("aurora", (BUNDLED_THEME_DIRECTORY,))
    saved = load_theme("ocean", (themes,))
    assert saved == dict(base, window_text="#1a3456")
    assert read_active_theme(config) == "ocean"
    assert load_color_scheme("ocean", themes)["window_text"].name() == "#1a3456"
    assert "Saved color theme ocean." in (tmp_path / "theme-builder.log").read_text()
