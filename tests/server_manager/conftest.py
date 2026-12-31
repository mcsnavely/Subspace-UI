# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from contextlib import closing
import json
import socket
import sqlite3
import sys
import textwrap

import pytest

from server_manager.runtime import INSTALLED, ServerRuntime, ServerTarget


SMTP = {
    "email.smtp.host": "smtp.example.invalid",
    "email.smtp.port": "587",
    "email.smtp.username": "manager-test@example.invalid",
    "email.smtp.password": "manager-test-password",
}

# Stands in for `java -jar server.jar`: listens on the configured port and exits 143 on SIGTERM.
FAKE_JAVA = textwrap.dedent("""\
    #!{python}
    import json, os, signal, socket, sys, time
    if os.environ.get("FAKE_JAVA_EXIT"):
        print("fake server failed", flush=True)
        sys.exit(int(os.environ["FAKE_JAVA_EXIT"]))
    if "--create-db" in sys.argv or "--load-db" in sys.argv:
        print("database " + sys.argv[-1], flush=True)
        sys.exit(0)
    signal.signal(signal.SIGTERM, lambda *_: (print("fake server stopping", flush=True), sys.exit(143)))
    if os.environ.get("FAKE_JAVA_HANG_AFTER_FAILURE"):
        print("ERROR Application run", end="", flush=True)
        time.sleep(0.2)
        print(" failed", flush=True)
        while True:
            time.sleep(0.1)
    if os.environ.get("FAKE_JAVA_IGNORE_TERM"):
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
    port = int(json.loads(os.environ["SPRING_APPLICATION_JSON"])["server.port"])
    listener = socket.socket()
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind(("127.0.0.1", port))
    listener.listen()
    print("fake server listening " + " ".join(sys.argv[1:]), flush=True)
    while True:
        time.sleep(0.1)
""")


@pytest.fixture
def fake_java(tmp_path):
    path = tmp_path / "fake-java"
    path.write_text(FAKE_JAVA.format(python=sys.executable))
    path.chmod(0o755)
    return path


def create_tables(database):
    with closing(sqlite3.connect(database)) as connection, connection:
        connection.executescript("""
            CREATE TABLE PropertyGroup (id INTEGER PRIMARY KEY, name TEXT);
            CREATE TABLE Property (id INTEGER PRIMARY KEY AUTOINCREMENT, groupId INTEGER, name TEXT, value TEXT);
            INSERT INTO PropertyGroup VALUES (1, 'users'), (2, 'roles');
        """)


@pytest.fixture
def installed_home(tmp_path, fake_java):
    home = tmp_path / "SubSpace"
    home.mkdir()
    settings = {"java": str(fake_java),
                "spring": {"server.port": 1776, "spring.datasource.url": f"jdbc:sqlite:{home / 'subspace_db.sqlite'}",
                           **SMTP}}
    (home / "installation.json").write_text(json.dumps(settings))
    (home / "server.jar").write_bytes(b"jar")
    create_tables(home / "subspace_db.sqlite")
    return home


def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


@pytest.fixture
def port(installed_home):
    value = free_port()
    (installed_home / "server.properties").write_text(f"server.port={value}\n")
    return value


@pytest.fixture
def target(installed_home):
    return ServerTarget(INSTALLED, installed_home)


@pytest.fixture
def runtime(target):
    return ServerRuntime(target)
