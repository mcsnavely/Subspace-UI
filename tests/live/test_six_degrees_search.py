# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

"""Six degrees search across a full mesh of real SubSpace servers.

Three servers each hold users with similar names and an address book entry plus remote login for
every other server. A UI client on one server runs the search and must see matches from all three,
each labelled with the server it lives on. The searching client and the peer accounts hold the
normal (non-super-admin) role, so the search also proves its permission mappings.

A second mesh mimics servers installed on separate machines with default settings: every server has
the same name and configured address, and the client and peers connect over the network address.
"""
import base64
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, closing
import json
import secrets
import socket
import sqlite3
from threading import Barrier

import pytest

from controller.data_transfer_objects.user_model import UserBuilder
from tests.live.harness import LiveClient, LiveServer, seed_database

SYSTEMS = ("Alpha", "Bravo", "Charlie")
USERS = {
    "Alpha": (("John", "Smith", "10.1.0.1"), ("Jane", "Smith", "10.1.0.2"), ("Robert", "Jones", "10.1.0.3")),
    "Bravo": (("Jon", "Smithers", "10.2.0.1"), ("Joan", "Smithson", "10.2.0.2"), ("Alice", "Brown", "10.2.0.3")),
    "Charlie": (("Jack", "Smithee", "10.3.0.1"), ("Jill", "Smithfield", "10.3.0.2"),
                ("John", "Smith", "10.3.0.3"), ("Carl", "White", "10.3.0.4")),
}
DEFAULT_NAME = "Electric Gypsy"
DEFAULT_ADDRESS = "127.0.0.1:1776"
TWIN_USERS = {
    "First": (("Joe", "Schmoe", "127.0.0.1"), ("Joe", "Blow", "10.1.0.2")),
    "Second": (("Joe", "Schmoe", "127.0.0.1"), ("Joseph", "Smith", "10.2.0.1")),
    "Third": (("Joey", "Jones", "10.3.0.1"), ("Mary", "Brown", "10.3.0.2")),
}


def insert_user(connection, first_name, last_name, password, ip_address="", role="NormalUsersRole"):
    groups = dict(connection.execute("SELECT name, id FROM PropertyGroup"))
    role_id, = connection.execute("SELECT id FROM Property WHERE groupId = ? AND name = ?",
                                  (groups["roles"], role)).fetchone()
    user = UserBuilder().with_first_name(first_name).with_last_name(last_name).with_ip_address(
        ip_address).with_password(UserBuilder.hash_password(password)).with_role_ids([str(role_id)]).build()
    payload = vars(user).copy()
    payload.pop("id")
    cursor = connection.execute(
        "INSERT INTO Property (groupId, name, value) VALUES (?, ?, ?)",
        (groups["users"], f"{first_name}.{last_name}",
         base64.b64encode(json.dumps(payload).encode("utf-8")).decode("ascii")))
    return str(cursor.lastrowid)


def lan_address():
    """This machine's outward-facing address, so traffic is not loopback; 127.0.0.1 when there is no network."""
    with closing(socket.socket(socket.AF_INET, socket.SOCK_DGRAM)) as probe:
        try:
            probe.connect(("192.0.2.1", 9))
            return probe.getsockname()[0]
        except OSError:
            return "127.0.0.1"


def start_mesh(request, tmp_path, live_server_jar, users, server_properties, host,
               self_entry=None, peer_hosts=None, searchers=("Searcher",)):
    """Seed and start one server per entry in ``users``, each with a remote login to every other server at
    ``host``, then connect the normal-role clients to the first server through ``host``."""
    encrypted = not request.config.getoption("--live-no-encryption")
    systems = tuple(users)
    servers = {name: LiveServer(live_server_jar, tmp_path / name, encrypted, server_properties(name))
               for name in systems}
    peer_hosts = peer_hosts or {}
    for name, peer_host in peer_hosts.items():
        servers[name].properties["subspace.system.address"] = f"{peer_host}:{servers[name].port}"
    peer_logins = {}
    client_users = []
    for name, server in servers.items():
        server.directory.mkdir()
        seed_database(live_server_jar, server.directory / "subspace_db.sqlite", client_count=1)
        with closing(sqlite3.connect(server.directory / "subspace_db.sqlite")) as connection, connection:
            if name == systems[0]:
                for searcher in searchers:
                    password = secrets.token_urlsafe(16)
                    client_users.append({
                        "user_id": insert_user(connection, "Normal", searcher, password),
                        "user_name": f"Normal {searcher}", "password": password,
                    })
            for first_name, last_name, ip_address in users[name]:
                insert_user(connection, first_name, last_name, secrets.token_urlsafe(16), ip_address)
            # Each simultaneously connected peer needs its own account.
            for peer in systems:
                if peer != name:
                    password = secrets.token_urlsafe(16)
                    peer_logins[peer, name] = (insert_user(connection, "Peer", peer, password),
                                               f"Peer {peer}", password)

    for name, server in servers.items():
        with closing(sqlite3.connect(server.directory / "subspace_db.sqlite")) as connection, connection:
            connection.execute("DELETE FROM RemoteLogin")
            connection.execute("DELETE FROM AddressBook")
            logins = [(f"Server {target}", f"{peer_hosts.get(target, host)}:{servers[target].port}", peer_logins[name, target])
                      for target in systems if target != name]
            if self_entry:
                logins.append((*self_entry, peer_logins[systems[1], systems[0]]))
            for system_name, address, login in logins:
                address_id = connection.execute(
                    "INSERT INTO AddressBook (systemName, ipAddress) VALUES (?, ?)", (system_name, address)).lastrowid
                connection.execute(
                    "INSERT INTO RemoteLogin (addressId, userId, userName, password) VALUES (?, ?, ?, ?)",
                    (address_id, *login))

    print(f"\nSix degrees mesh logs and databases: {tmp_path}", flush=True)
    cleanup = ExitStack()
    with cleanup:
        for server in servers.values():
            cleanup.callback(server.close)
            server.start()
        clients = []
        for index, user in enumerate(client_users, 1):
            directory = tmp_path / ("client" if index == 1 else f"client-{index}")
            client = LiveClient({
                **user, "host": host, "port": servers[systems[0]].port, "use_encryption": encrypted,
                "system_status_refresh_interval_seconds": 1, "color_scheme": "light",
                "message_poll_interval_seconds": 300, "plugin_path": str(directory / "plugin-modules"),
            }, directory, request.config.getoption("--live-visible"))
            cleanup.callback(client.close)
            assert client.ready()["connected"] is True
            clients.append(client)
        return clients, servers, cleanup.pop_all()


@pytest.fixture
def six_degrees_mesh(request, tmp_path, live_server_jar):
    (client,), servers, cleanup = start_mesh(request, tmp_path, live_server_jar, USERS,
                                             lambda name: {"subspace.system.name": name}, "127.0.0.1",
                                             peer_hosts={"Bravo": "localhost"})
    with cleanup:
        yield client, servers


@pytest.fixture
def default_identity_mesh(request, tmp_path, live_server_jar):
    # Like servers installed on separate machines with default settings: all share the seeded name and the
    # configured address, peers and the client connect over the network, and one address book entry points
    # back at the server itself.
    (client,), servers, cleanup = start_mesh(
        request, tmp_path, live_server_jar, TWIN_USERS, lambda name: {"subspace.system.address": DEFAULT_ADDRESS,
                      "logging.level.app.mikoshi.sixdegreessearch": "debug"},
        lan_address(), self_entry=("Blue Tile Lounge", DEFAULT_ADDRESS))
    with cleanup:
        yield client, servers


def test_six_degrees_search_finds_similar_names_on_every_server(six_degrees_mesh):
    client, servers = six_degrees_mesh
    term = "sMiTh"
    matches = {name: [f"{first},{last}:{ip}" for first, last, ip in USERS[name]
                      if term.lower() in (first + last).lower()]
               for name in SYSTEMS}

    result = client.command("six_degrees_search", term=term, timeout=60)

    print(json.dumps(result, indent=2), flush=True)
    payload, = result["payloads"]
    addresses = {name: f"127.0.0.1:{server.port}" for name, server in servers.items()}
    addresses["Bravo"] = f"localhost:{servers['Bravo'].port}"
    expected = sorted(match for server_matches in matches.values() for match in server_matches)
    # Several paths reach each server, so each match must still appear exactly once.
    assert sorted(payload["matchingIps"]) == expected
    assert (payload["respondingSystemName"], payload["respondingIpAddress"]) == ("Alpha", addresses["Alpha"])
    assert sorted((match["systemName"], match["systemAddress"], match["firstName"], match["lastName"])
                  for match in payload["matches"]) == sorted(
        (name, addresses[name], first, last) for name in SYSTEMS for first, last, _ in USERS[name]
        if term.lower() in (first + last).lower())
    assert sorted(result["items"]) == sorted(
        f"[ {addresses[name]} ]  [ {name} ]  [ {match} ]" for name in SYSTEMS for match in matches[name])
    # Finishing before Alpha's 7 second timer proves every peer answered rather than the search timing out.
    assert result["seconds"] < 7

    forwards = {}
    for name in SYSTEMS:
        log = (servers[name].directory / "server.log").read_text(encoding="utf-8")
        assert f"identifies this system as '{name}' at {addresses[name]}" in log, name
        assert f"Found {len(matches[name])} local user(s)" in log, name
        forwards[name] = sorted(int(line.split(" to ")[1].split()[0])
                                for line in log.splitlines() if "Forwarding search" in line)
        for failure in ("Socket listener failed", "No request found", "however no matching request",
                        "Unauthorized ISC request", "no longer waiting on that system"):
            assert failure not in log, (name, failure)
    # Alpha asks both peers and each peer asks both others once; systems already on a search's path recognise
    # their own id and answer at once, so nothing is searched twice along a path or kept going to max depth.
    assert forwards == {"Alpha": [2], "Bravo": [2, 2], "Charlie": [2, 2]}


def test_six_degrees_search_reaches_servers_sharing_the_default_identity(default_identity_mesh):
    client, servers = default_identity_mesh
    term = "Jo"
    expected = sorted((first, last, ip) for name in TWIN_USERS for first, last, ip in TWIN_USERS[name]
                      if term in first + last)

    result = client.command("six_degrees_search", term=term, timeout=60)

    print(json.dumps(result, indent=2), flush=True)
    payload, = result["payloads"]
    matches = payload["matches"]
    assert sorted((match["firstName"], match["lastName"], match["ipAddress"]) for match in matches) == expected
    assert {(match["systemName"], match["systemAddress"]) for match in matches} == {(DEFAULT_NAME, DEFAULT_ADDRESS)}
    # Joe Schmoe exists on two servers; only the system id tells the two apart.
    assert len({match["systemId"] for match in matches}) == len(TWIN_USERS)
    assert sorted(result["items"]) == sorted(
        f"[ {DEFAULT_ADDRESS} ]  [ {DEFAULT_NAME} ]  [ {first},{last}:{ip} ]" for first, last, ip in expected)
    assert result["seconds"] < 7

    host = lan_address()
    for name, server in servers.items():
        log = (server.directory / "server.log").read_text(encoding="utf-8")
        assert f"identifies this system as '{DEFAULT_NAME}' at {DEFAULT_ADDRESS}" in log, name
        for peer, peer_server in servers.items():
            if peer != name:
                assert f"to 'Server {peer}' at {host}:{peer_server.port} as remote request" in log, (name, peer)
        assert f"Not forwarding searches to address book entry 'Blue Tile Lounge': {DEFAULT_ADDRESS}" in log, name
        assert f"at {DEFAULT_ADDRESS} as remote request" not in log, name
        for failure in ("Socket listener failed", "Unauthorized ISC request", "no longer waiting on that system"):
            assert failure not in log, (name, failure)


def test_concurrent_searches_share_one_logon_per_peer(request, tmp_path, live_server_jar):
    clients, servers, cleanup = start_mesh(
        request, tmp_path, live_server_jar, USERS, lambda name: {"subspace.system.name": name},
        "127.0.0.1", searchers=("Searcher", "Researcher"),
    )
    with cleanup:
        start = Barrier(len(clients), timeout=5)

        def search(client, term):
            start.wait()
            return client.command("six_degrees_search", term=term)

        terms = ("sMiTh", "Jo")
        with ThreadPoolExecutor(max_workers=len(clients)) as pool:
            results = list(pool.map(search, clients, terms))

        for name, server in servers.items():
            log = (server.directory / "server.log").read_text(encoding="utf-8")
            for failure in ("Rejected duplicate logon", "Connection is no longer available for logon",
                            "Unauthorized ISC request", "no longer waiting on that system"):
                assert failure not in log, (name, failure)
            # Every peer has two inbound server connections; Alpha also hosts both UI clients.
            assert log.count("Logon request received") == (4 if name == "Alpha" else 2), name
        for result, term in zip(results, terms, strict=True):
            payload, = result["payloads"]
            expected = sorted((name, first, last, ip) for name, users in USERS.items()
                              for first, last, ip in users if term.lower() in (first + last).lower())
            assert sorted((match["systemName"], match["firstName"], match["lastName"], match["ipAddress"])
                          for match in payload["matches"]) == expected
            assert sorted(result["items"]) == sorted(
                f"[ 127.0.0.1:{servers[name].port} ]  [ {name} ]  [ {first},{last}:{ip} ]"
                for name, first, last, ip in expected)
            assert result["seconds"] < 7


@pytest.fixture
def repeated_search_mesh(request, tmp_path, live_server_jar):
    (client,), servers, cleanup = start_mesh(
        request, tmp_path, live_server_jar, TWIN_USERS,
        lambda name: {"subspace.system.address": DEFAULT_ADDRESS}, "127.0.0.1")
    with cleanup:
        yield client, servers


def test_six_degrees_search_can_repeat_on_the_same_connection(repeated_search_mesh):
    client, _ = repeated_search_mesh
    for term in ("Jo", "Brown", "NoSuchUser", "Jo", "Jo"):
        expected = sorted((first, last, ip) for users in TWIN_USERS.values() for first, last, ip in users
                          if term in first + last)
        result = client.command("six_degrees_search", term=term, timeout=60)
        payload, = result["payloads"]
        assert sorted((match["firstName"], match["lastName"], match["ipAddress"])
                      for match in payload["matches"]) == expected, (term, result)
        assert sorted(result["items"]) == sorted(
            f"[ {DEFAULT_ADDRESS} ]  [ {DEFAULT_NAME} ]  [ {first},{last}:{ip} ]"
            for first, last, ip in expected), (term, result)
        assert result["seconds"] < 7, (term, result)
