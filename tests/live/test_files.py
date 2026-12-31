# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import sqlite3
import threading
import zipfile
from pathlib import Path

import pytest

from tests.live.harness import LiveClient, discover_server_jar


def database_catalog(cluster):
    with sqlite3.connect(cluster.directory / "subspace_db.sqlite") as connection:
        configuration = connection.execute("SELECT id, root, excludeRegex FROM FileConfiguration").fetchall()
        entries = connection.execute(
            "SELECT id, path, type, size, description FROM FileEntry ORDER BY path").fetchall()
        assert connection.execute("SELECT COUNT(*) FROM Property WHERE name = 'FileConfiguration'").fetchone()[0] == 0
        if not configuration:
            assert not entries
            return {"id": 0, "root": "", "excludeRegex": "", "entries": []}
        assert len(configuration) == 1
        id_, root, exclude_regex = configuration[0]
        return {"id": id_, "root": root, "excludeRegex": exclude_regex, "entries": [
            dict(zip(("id", "path", "type", "size", "description"), entry)) for entry in entries]}


def assert_saved(cluster, result):
    assert result["status"].startswith("Loaded")
    assert result["configuration"] == database_catalog(cluster)
    return result["configuration"]


def test_files_import_warns_when_filtered_and_publishes_reviewed_catalog(live_cluster):
    cluster = live_cluster
    admin, user, _ = cluster.clients
    root = cluster.directory / "published"
    root.mkdir()
    content = b"download from the imported catalog"
    (root / "shared.txt").write_bytes(content)
    (root / "excluded.tmp").write_bytes(b"excluded")

    help_text = admin.command("files_help")
    import_help, upload_help = help_text.split("Process file uploads")
    assert (import_help.index("Server root directory") < import_help.index("Import / Replace Catalog")
            < import_help.index("Submit / Save Changes"))
    assert (upload_help.index("Save Transfer Settings") < upload_help.index("Upload File...")
            < upload_help.rindex("Load Settings / Review Queue") < upload_help.index("Download for Review")
            < upload_help.index("Approve / Move to Directory") < upload_help.index("Delete Uploaded File"))

    blocked = admin.command("files_save", settings={"root_input": str(root)})
    assert "Click Import / Replace Catalog" in blocked["status"]
    assert database_catalog(cluster)["id"] == 0
    filtered = admin.command("files_import", root=str(root), exclude_regex=".*")
    assert [entry["path"] for entry in filtered["configuration"]["entries"]] == ["."]
    assert "No downloadable files found" in filtered["status"]
    assert "blank exclude regex" in filtered["status"]
    assert database_catalog(cluster)["id"] == 0

    preview = admin.command("files_import", root=str(root), exclude_regex=r"\.tmp$")
    assert [entry["path"] for entry in preview["configuration"]["entries"]] == [".", "shared.txt"]
    assert "No downloadable files found" not in preview["status"]
    assert database_catalog(cluster)["id"] == 0
    assert_saved(cluster, admin.command("files_save"))
    listing = user.command("client_files_list")
    assert [entry["path"] for entry in listing["entries"]] == ["shared.txt"]
    downloads = cluster.directory / "downloads"
    downloads.mkdir()
    result = user.command("client_files_download", path="shared.txt", directory=str(downloads))
    assert result["status"].startswith("Downloaded shared.txt")
    assert (downloads / "shared.txt").read_bytes() == content


def test_files_ui_crud_reimport_reconnect_and_server_restart(live_cluster):
    cluster = live_cluster
    admin, peer, _ = cluster.clients
    root = cluster.directory / "accessible"
    root.mkdir()
    (root / "directory").mkdir()
    (root / "directory" / 'quoted "name".txt').write_bytes(b"file contents are never imported")
    (root / "excluded.tmp").write_text("private")
    (root / "empty").mkdir()
    # A relative root resolves against the server process's directory, not the UI's workspace.
    preview = admin.command("files_import", root="accessible", exclude_regex=r"\.tmp$")
    assert "Nothing has been saved" in preview["status"]
    assert database_catalog(cluster)["entries"] == []
    catalog = preview["configuration"]
    assert catalog["root"] == str(root)
    assert [entry["path"] for entry in catalog["entries"]] == [
        ".", "directory", 'directory/quoted "name".txt', "empty"]
    assert catalog["entries"][2]["size"] == len(b"file contents are never imported")
    catalog = assert_saved(cluster, admin.command("files_save", edits=[
        {"path": ".", "description": "Root description"},
        {"path": 'directory/quoted "name".txt', "description": "File description", "size": 123}]))
    assert catalog["entries"][0]["description"] == "Root description"
    assert catalog["entries"][2]["size"] == 123
    assert_saved(cluster, peer.command("files_reload"))
    catalog = assert_saved(cluster, admin.command(
        "files_update_entry", path="empty", description="Directory description"))
    assert catalog["entries"][3]["description"] == "Directory description"
    catalog = assert_saved(cluster, admin.command(
        "files_new_entry", path="manual.txt", size=4294967296, description="Metadata only"))
    assert catalog["entries"][-1]["size"] == 4294967296
    assert not (root / "manual.txt").exists()
    deleted = assert_saved(cluster, admin.command("files_delete_entry", path="manual.txt"))
    assert "manual.txt" not in [entry["path"] for entry in deleted["entries"]]
    missing_path = root / "directory" / 'quoted "name".txt'
    missing_path.unlink()
    displayed = admin.command("files_reload")
    assert 'directory/quoted "name".txt' in displayed["missing_entries"]
    compacted = admin.command("files_compact")
    assert "directory/quoted \"name\".txt" not in [
        entry["path"] for entry in compacted["configuration"]["entries"]]
    assert compacted["missing_entries"] == []
    compacted_catalog = database_catalog(cluster)
    assert 'directory/quoted "name".txt' not in [
        entry["path"] for entry in compacted_catalog["entries"]]
    assert (root / "directory").is_dir()

    config = {**cluster.users[1], "host": "127.0.0.1", "port": cluster.server.port,
              "use_encryption": cluster.server.encrypted, "color_scheme": "light",
              "system_status_refresh_interval_seconds": 1}
    peer.close()
    with_client = LiveClient(config, cluster.directory / "reconnected", visible=False)
    try:
        with_client.ready()
        assert_saved(cluster, with_client.command("files_reload"))
    finally:
        with_client.close()

    failure = admin.command("files_import", root=str(root / "missing"))
    assert "Import failed" in failure["status"]
    assert database_catalog(cluster)["root"] == str(root)
    (root / "new.txt").write_bytes(b"new")
    previous = database_catalog(cluster)
    preview = admin.command("files_import", root=str(root), exclude_regex=r"\.tmp$")
    assert "Nothing has been saved" in preview["status"]
    assert database_catalog(cluster) == previous
    preview = admin.command("files_delete_entry", path="empty")
    assert "empty" not in [entry["path"] for entry in preview["configuration"]["entries"]]
    assert database_catalog(cluster) == previous
    replaced = assert_saved(cluster, admin.command("files_save", edits=[
        {"path": "new.txt", "description": "Reviewed description"}]))
    assert [entry["path"] for entry in replaced["entries"]] == [".", "directory", "new.txt"]
    assert replaced["entries"][-1]["description"] == "Reviewed description"

    for client in cluster.clients:
        client.close()
    cluster.server.close()
    cluster.server.start()
    restarted = LiveClient(config, cluster.directory / "after-server-restart", visible=False)
    try:
        restarted.ready()
        assert assert_saved(cluster, restarted.command("files_reload")) == replaced
        empty = assert_saved(cluster, restarted.command("files_delete_configuration"))
        assert empty["entries"] == [] and empty["root"] == ""
        assert (root / "new.txt").read_bytes() == b"new"
    finally:
        restarted.close()


@pytest.fixture
def live_database_seed(request):
    def seed(database, users):
        if "super_admin" in request.node.name:
            with sqlite3.connect(database) as connection:
                roles = connection.execute(
                    "SELECT Property.id, value FROM Property JOIN PropertyGroup ON Property.groupId=PropertyGroup.id "
                    "WHERE PropertyGroup.name='roles'").fetchall()
                for role_id, value in roles:
                    role = json.loads(base64.b64decode(value))
                    if role.get("superAdmin"):
                        role.update(uploadFiles=False, downloadFiles=False, viewFiles=False)
                        connection.execute("UPDATE Property SET value=? WHERE id=?", (encode(role), role_id))
        if "permissions" not in request.node.name:
            return
        with sqlite3.connect(database) as connection:
            groups = dict(connection.execute("SELECT name, id FROM PropertyGroup"))
            for index, allowed in ((1, True), (2, False)):
                role = {"name": f"files-view-{allowed}", "enabled": True, "superAdmin": False,
                        "connectRemotely": True, "viewFiles": allowed, "viewMessages": True,
                        "uploadFiles": allowed, "downloadFiles": allowed}
                role_id = connection.execute(
                    "INSERT INTO Property (groupId, name, value) VALUES (?, ?, ?)",
                    (groups["roles"], role["name"], encode(role))).lastrowid
                user_id = users[index]["user_id"]
                value = connection.execute("SELECT value FROM Property WHERE id = ?", (user_id,)).fetchone()[0]
                user = json.loads(base64.b64decode(value))
                user["assignedRoleIds"] = [str(role_id)]
                connection.execute("UPDATE Property SET value = ? WHERE id = ?", (encode(user), user_id))
    return seed


def encode(value):
    return base64.b64encode(json.dumps(value).encode("utf-8")).decode("ascii")


def test_files_permissions_protect_metadata_configuration(live_cluster):
    cluster = live_cluster
    admin, viewer, denied = cluster.clients
    configuration = {"root": "/local/root", "excludeRegex": "", "entries": [
        {"path": "file", "type": "file", "size": 1, "description": "Public metadata"}]}
    created = admin.command("files_api", target_action="CREATE_FILE_CONFIGURATION",
                            payload={"configuration": configuration})
    assert created["code"] == "OK"
    entry = created["payload"]["entries"][0]
    root = cluster.directory / "server-scan"
    root.mkdir()
    (root / "server.txt").write_text("Server contents")
    scanned = admin.command("files_api", target_action="SCAN_FILE_DIRECTORY",
                            payload={"root": "server-scan", "excludeRegex": ""})
    assert scanned["code"] == "OK"
    assert scanned["payload"]["root"] == str(root)
    assert [entry["path"] for entry in scanned["payload"]["entries"]] == [".", "server.txt"]
    assert viewer.command("files_api", target_action="GET_FILE_ENTRIES")["payload"] == [entry]
    assert viewer.command("files_api", target_action="GET_FILE_ENTRY", payload={"id": entry["id"]})["code"] == "OK"
    assert denied.command("files_api", target_action="GET_FILE_ENTRIES")["code"] == "NOT_AUTHORIZED"
    for action, payload in (
            ("SCAN_FILE_DIRECTORY", {"root": str(root), "excludeRegex": ""}),
            ("GET_FILE_CONFIGURATION", None),
            ("CREATE_FILE_CONFIGURATION", {"configuration": configuration}),
            ("UPDATE_FILE_CONFIGURATION", {"configuration": configuration}),
            ("DELETE_FILE_CONFIGURATION", None),
            ("CREATE_FILE_ENTRY", {"entry": dict(entry, id=0, path="new")}),
            ("UPDATE_FILE_ENTRY", {"entry": dict(entry, description="unauthorized")}),
            ("DELETE_FILE_ENTRY", {"id": entry["id"]})):
        response = viewer.command("files_api", target_action=action, payload=payload)
        assert response["code"] == "NOT_AUTHORIZED", action
    assert database_catalog(cluster)["entries"] == [entry]


def test_files_migration_is_repeatable_and_preserves_existing_data(request, tmp_path):
    jar_option = request.config.getoption("--live-server-jar")
    jar_path = Path(jar_option) if jar_option else discover_server_jar(
        Path(request.config.getoption("--live-server-project")))
    with zipfile.ZipFile(jar_path) as jar:
        migration = jar.read("BOOT-INF/classes/script/migrate_file_configuration.sql").decode("utf-8")
        transfers = jar.read("BOOT-INF/classes/script/migrate_file_transfers.sql").decode("utf-8")
    # Use a separate old-style database, never the live application database.
    with sqlite3.connect(tmp_path / "migration.sqlite") as connection:
        connection.executescript("CREATE TABLE RoleFieldMapping (id INTEGER PRIMARY KEY, component TEXT, action TEXT, fieldName TEXT);"
                                 "INSERT INTO RoleFieldMapping VALUES (1, 'Existing', 'Existing', 'ViewProps');")
        connection.executescript(migration)
        connection.execute("INSERT INTO FileConfiguration VALUES (1, '/saved/root', '')")
        connection.execute("INSERT INTO FileEntry (configurationId, path, type, size, description) VALUES (1, 'file', 'file', 7, 'Keep')")
        connection.executescript(migration)
        assert connection.execute("SELECT COUNT(*) FROM RoleFieldMapping").fetchone()[0] == 11
        assert connection.execute("SELECT root FROM FileConfiguration").fetchone()[0] == "/saved/root"
        assert connection.execute("SELECT description FROM FileEntry").fetchone()[0] == "Keep"
        connection.executescript("CREATE TABLE AvailableServices (id INTEGER PRIMARY KEY, componentName TEXT, targetAction TEXT, description TEXT);"
                                 "CREATE UNIQUE INDEX IDX_AVSVC_NAME_ACTION ON AvailableServices(componentName, targetAction);")
        connection.executescript(transfers)
        connection.execute("INSERT INTO FileTransferSettings VALUES (1, '/staging', 1024)")
        connection.execute("INSERT INTO PendingFileUpload (name,size,description,owner,storagePath,sha256) "
                           "VALUES ('pending',3,'Keep pending','user','/staging/file','checksum')")
        connection.executescript(transfers)
        assert connection.execute("SELECT COUNT(*) FROM RoleFieldMapping").fetchone()[0] == 24
        assert connection.execute("SELECT COUNT(*) FROM AvailableServices").fetchone()[0] == 3
        assert connection.execute("SELECT stagingRoot,chunkSize FROM FileTransferSettings").fetchone() == ("/staging", 1024)
        assert connection.execute("SELECT description FROM PendingFileUpload").fetchone()[0] == "Keep pending"


def test_files_transfers_permissions_and_review(live_cluster):
    cluster = live_cluster
    admin, user, denied = cluster.clients
    root = cluster.directory / "published"
    staging = cluster.directory / "staging"
    local = cluster.directory / "local"
    for directory in (root, staging, local):
        directory.mkdir()
    (root / "approved").mkdir()
    content = bytes(range(256)) * 103 + b"\x00\xfflast chunk"
    source = local / "binary.dat"
    source.write_bytes(content)
    admin.command("files_import", root=str(root))
    assert_saved(cluster, admin.command("files_save"))
    rejected = admin.command("files_review_settings", staging=str(root / "approved"), chunk_size=1024)
    assert rejected["status"].startswith("Could not save transfer settings:")
    assert "must be separate directories" in rejected["status"]
    assert admin.command("files_review_list")["staging"] == ""
    blocked = user.command("client_files_upload", path=str(source))
    assert "Uploads are disabled until an admin configures staging" in blocked["status"]
    assert admin.command("files_review_list")["entries"] == []
    settings = admin.command("files_review_settings", staging=str(staging / ".." / staging.name), chunk_size=1024)
    assert settings["status"] == "Transfer settings saved."
    assert settings["staging"] == str(staging)
    listing = user.command("client_files_list")
    assert listing["upload_enabled"]
    uploaded = user.command("client_files_upload", path=str(source), description="Binary upload for review")
    assert uploaded["status"].startswith("Uploaded binary.dat")
    assert not (root / "binary.dat").exists()
    with sqlite3.connect(cluster.directory / "subspace_db.sqlite") as connection:
        pending = connection.execute("SELECT id, name, size, description, storagePath FROM PendingFileUpload").fetchone()
        assert pending[1:4] == ("binary.dat", len(content), "Binary upload for review")
        assert Path(pending[4]).read_bytes() == content
    assert all(entry["type"] == "directory" for entry in user.command("client_files_list")["entries"])
    for action, payload in (
        ("GET_PENDING_UPLOADS", None),
        ("PUBLISH_FILE_UPLOAD", {"id": pending[0], "directory": "approved"}),
        ("DELETE_FILE_UPLOAD", {"id": pending[0]}),
        ("BEGIN_UPLOAD_REVIEW_DOWNLOAD", {"id": pending[0]}),
        ("GET_FILE_TRANSFER_SETTINGS", None),
        ("UPDATE_FILE_TRANSFER_SETTINGS", {"stagingRoot": str(staging), "chunkSize": 1024})):
        assert user.command("files_api", target_action=action, payload=payload)["code"] == "NOT_AUTHORIZED"
    for action, payload in (
        ("BEGIN_FILE_UPLOAD", {"name": "x", "size": 0, "description": ""}),
        ("BEGIN_FILE_DOWNLOAD", {"id": 1}), ("READ_FILE_CHUNK", {"transferId": "x"}),
        ("WRITE_FILE_CHUNK", {"transferId": "x", "data": ""}),
        ("COMPLETE_FILE_UPLOAD", {"transferId": "x"}),
        ("CANCEL_FILE_UPLOAD", {"transferId": "x"}),
        ("CANCEL_FILE_DOWNLOAD", {"transferId": "x"})):
        assert denied.command("files_api", target_action=action, payload=payload)["code"] == "NOT_AUTHORIZED"
    assert denied.command("client_files_available") is False
    queue = admin.command("files_review_list")
    assert queue["entries"][0]["description"] == "Binary upload for review"
    review_directory = local / "review"
    review_directory.mkdir()
    inspected = admin.command("files_review_download", id=pending[0], directory=str(review_directory))
    assert inspected["status"].startswith("Downloaded binary.dat")
    assert (review_directory / "binary.dat").read_bytes() == content
    published = admin.command("files_review_publish", id=pending[0], directory="approved")
    assert published["status"].startswith("Published approved/binary.dat")
    assert (root / "approved" / "binary.dat").read_bytes() == content
    assert not Path(pending[4]).exists()
    downloaded = user.command("client_files_download", path="approved/binary.dat", directory=str(local / "missing"))
    assert downloaded["status"].startswith("File operation failed")
    downloads = local / "downloads"
    downloads.mkdir()
    downloaded = user.command("client_files_download", path="approved/binary.dat", directory=str(downloads))
    assert downloaded["status"].startswith("Downloaded binary.dat")
    assert (downloads / "binary.dat").read_bytes() == content
    assert list(downloads.iterdir()) == [downloads / "binary.dat"]
    repeated = user.command("client_files_download", path="approved/binary.dat", directory=str(downloads))
    assert "already exists" in repeated["status"]
    assert (downloads / "binary.dat").read_bytes() == content
    user.command("client_files_upload", path=str(source), description="Duplicate filename")
    queue = admin.command("files_api", target_action="GET_PENDING_UPLOADS")["payload"]
    duplicate = queue[0]["id"]
    conflict = admin.command("files_api", target_action="PUBLISH_FILE_UPLOAD",
                             payload={"id": duplicate, "directory": "approved"})
    assert conflict["code"] == "BAD_REQUEST"
    assert (root / "approved" / "binary.dat").read_bytes() == content
    assert admin.command("files_review_delete", id=duplicate)["status"] == "Uploaded file and metadata deleted."
    assert admin.command("files_api", target_action="GET_PENDING_UPLOADS")["payload"] == []
    assert list(staging.iterdir()) == []

    user.command("client_files_upload", path=str(source), description="Survives restart")
    persisted = admin.command("files_api", target_action="GET_PENDING_UPLOADS")["payload"]
    for client in cluster.clients:
        client.close()
    cluster.server.close()
    cluster.server.start()
    config = {**cluster.users[0], "host": "127.0.0.1", "port": cluster.server.port,
              "use_encryption": cluster.server.encrypted, "color_scheme": "light",
              "system_status_refresh_interval_seconds": 1}
    restarted = LiveClient(config, cluster.directory / "transfer-restart", visible=False)
    try:
        restarted.ready()
        restored = restarted.command("files_review_list")
        assert restored["staging"] == str(staging) and restored["chunk_size"] == 1024
        assert restored["entries"][0]["id"] == persisted[0]["id"]
        assert restored["entries"][0]["description"] == "Survives restart"
        assert restarted.command("files_review_delete", id=persisted[0]["id"])["status"] == "Uploaded file and metadata deleted."
        assert list(staging.iterdir()) == []
    finally:
        restarted.close()


def test_files_transfer_protocol_permissions_and_validation(live_cluster):
    import hashlib
    cluster = live_cluster
    admin, user, denied = cluster.clients
    root = cluster.directory / "published"
    staging = cluster.directory / "staging"
    root.mkdir()
    staging.mkdir()
    admin.command("files_import", root=str(root))
    admin.command("files_save")

    def api(client, action, payload=None):
        return client.command("files_api", target_action=action, payload=payload)

    assert api(admin, "UPDATE_FILE_TRANSFER_SETTINGS",
               {"stagingRoot": str(root), "chunkSize": 1024})["code"] == "BAD_REQUEST"
    assert api(admin, "UPDATE_FILE_TRANSFER_SETTINGS",
               {"stagingRoot": str(staging), "chunkSize": 1048577})["code"] == "BAD_REQUEST"
    assert api(admin, "UPDATE_FILE_TRANSFER_SETTINGS",
               {"stagingRoot": str(staging), "chunkSize": 1024})["code"] == "OK"
    for name in ("../escape", "/absolute", "back\\slash", "C:drive", ".", ".."):
        assert api(user, "BEGIN_FILE_UPLOAD", {"name": name, "size": 0, "description": ""})["code"] == "BAD_REQUEST"
    begun = api(user, "BEGIN_FILE_UPLOAD", {"name": "chunk.bin", "size": 3, "description": "Testing"})["payload"]
    transfer = {"transferId": begun["transferId"]}
    assert api(admin, "WRITE_FILE_CHUNK", dict(transfer, data="YWJj", offset=0))["code"] == "NOT_FOUND"
    assert api(admin, "CANCEL_FILE_UPLOAD", transfer)["code"] == "NOT_FOUND"
    assert api(user, "WRITE_FILE_CHUNK", dict(transfer, data="YWJj", offset=1))["code"] == "BAD_REQUEST"
    assert api(user, "WRITE_FILE_CHUNK", dict(transfer, data=base64.b64encode(b"x" * 1025).decode(),
                                            offset=0))["code"] == "BAD_REQUEST"
    assert api(user, "WRITE_FILE_CHUNK", dict(transfer, data="!!!!", offset=0))["code"] == "BAD_REQUEST"
    assert api(user, "COMPLETE_FILE_UPLOAD", dict(transfer, sha256=hashlib.sha256(b"abc").hexdigest()))["code"] == "BAD_REQUEST"
    assert api(user, "WRITE_FILE_CHUNK", dict(transfer, data="YWJj", offset=0))["code"] == "OK"
    assert api(user, "WRITE_FILE_CHUNK", dict(transfer, data="YWJj", offset=0))["code"] == "BAD_REQUEST"
    assert api(user, "COMPLETE_FILE_UPLOAD", dict(transfer, sha256="0" * 64))["code"] == "BAD_REQUEST"
    assert api(admin, "GET_PENDING_UPLOADS")["payload"] == []
    completed = api(user, "COMPLETE_FILE_UPLOAD", dict(transfer, sha256=hashlib.sha256(b"abc").hexdigest()))
    assert completed["code"] == "OK"
    pending_id = completed["payload"]["id"]
    assert api(admin, "PUBLISH_FILE_UPLOAD", {"id": pending_id, "directory": "../staging"})["code"] == "BAD_REQUEST"
    (root / "link").symlink_to(staging, target_is_directory=True)
    assert api(admin, "PUBLISH_FILE_UPLOAD", {"id": pending_id, "directory": "link"})["code"] == "BAD_REQUEST"
    with sqlite3.connect(cluster.directory / "subspace_db.sqlite") as connection:
        storage = Path(connection.execute("SELECT storagePath FROM PendingFileUpload WHERE id=?", (pending_id,)).fetchone()[0])
    storage.write_bytes(b"xyz")
    assert api(admin, "PUBLISH_FILE_UPLOAD", {"id": pending_id, "directory": "."})["code"] == "BAD_REQUEST"
    assert not (root / "chunk.bin").exists()
    storage.write_bytes(b"abc")
    published = api(admin, "PUBLISH_FILE_UPLOAD", {"id": pending_id, "directory": "."})
    assert published["code"] == "OK"
    entry_id = published["payload"]["id"]
    download = api(user, "BEGIN_FILE_DOWNLOAD", {"id": entry_id})["payload"]
    assert api(admin, "READ_FILE_CHUNK", {"transferId": download["transferId"], "offset": 0})["code"] == "NOT_FOUND"
    assert api(user, "READ_FILE_CHUNK", {"transferId": download["transferId"], "offset": 1})["code"] == "BAD_REQUEST"
    chunk = api(user, "READ_FILE_CHUNK", {"transferId": download["transferId"], "offset": 0})["payload"]
    assert base64.b64decode(chunk["data"]) == b"abc" and chunk["done"]
    assert chunk["sha256"] == hashlib.sha256(b"abc").hexdigest()
    upload = api(user, "BEGIN_FILE_UPLOAD", {"name": "empty.bin", "size": 0, "description": ""})["payload"]
    empty = api(user, "COMPLETE_FILE_UPLOAD",
                {"transferId": upload["transferId"], "sha256": hashlib.sha256(b"").hexdigest()})["payload"]
    entry = api(admin, "PUBLISH_FILE_UPLOAD", {"id": empty["id"], "directory": "."})["payload"]
    download = api(user, "BEGIN_FILE_DOWNLOAD", {"id": entry["id"]})["payload"]
    result = api(user, "READ_FILE_CHUNK", {"transferId": download["transferId"], "offset": 0})["payload"]
    assert result["data"] == "" and result["done"] and result["sha256"] == hashlib.sha256(b"").hexdigest()
    upload = api(user, "BEGIN_FILE_UPLOAD", {"name": "cancelled.bin", "size": 99, "description": ""})["payload"]
    assert api(user, "CANCEL_FILE_UPLOAD", {"transferId": upload["transferId"]})["code"] == "OK"
    assert list(staging.iterdir()) == []


@pytest.mark.parametrize("mode", ["uploads", "downloads", "mixed"])
def test_files_multiple_clients_transfer_concurrently(live_cluster, mode):
    cluster = live_cluster
    admin = cluster.clients[0]
    root = cluster.directory / "published"
    staging = cluster.directory / "staging"
    root.mkdir()
    staging.mkdir()
    shared_content = bytes(range(256)) * 257 + b"\x00\xffshared-tail"
    (root / "shared.bin").write_bytes(shared_content)
    for index in range(len(cluster.clients)):
        (root / f"client-{index}").mkdir()
    admin.command("files_import", root=str(root))
    assert_saved(cluster, admin.command("files_save"))
    assert admin.command("files_review_settings", staging=str(staging), chunk_size=1024)["status"] == (
        "Transfer settings saved.")

    jobs = []
    for index, client in enumerate(cluster.clients):
        local = cluster.directory / f"transfer-client-{index}"
        local.mkdir()
        upload = mode == "uploads" or (mode == "mixed" and index == 2)
        content = bytes((byte + index) % 256 for byte in range(256)) * (259 + index) + bytes([index, 255, 0])
        if upload:
            # Same basename, distinct contents: staging must not collide or mix clients' bytes.
            source = local / "same-name.bin"
            source.write_bytes(content)
            parameters = {"path": str(source), "description": f"Concurrent upload from client {index}"}
        else:
            parameters = {"path": "shared.bin", "directory": str(local)}
            content = shared_content
        jobs.append({"client": client, "index": index, "upload": upload,
                     "content": content, "local": local, "parameters": parameters})

    started = []
    try:
        for job in jobs:
            response = job["client"].command(
                "client_files_start_upload" if job["upload"] else "client_files_start_download",
                **job["parameters"])
            job["transfer"] = response["transfer"]
            started.append(job)
            assert response["busy"]
            assert response["transfer"]["size"] == len(job["content"])
            assert response["transfer"]["chunkSize"] == 1024
        # Each real server BEGIN has succeeded, but no client may send/read its first
        # chunk until all clients are active. This proves overlap without timing guesses.
        assert len({job["transfer"]["transferId"] for job in started}) == len(cluster.clients)
        with sqlite3.connect(cluster.directory / "subspace_db.sqlite") as connection:
            assert connection.execute("SELECT COUNT(*) FROM PendingFileUpload").fetchone()[0] == 0
        assert len(list(staging.iterdir())) == sum(job["upload"] for job in jobs)
        for index, job in enumerate(jobs):
            other = jobs[(index + 1) % len(jobs)]["client"]
            payload = {"transferId": job["transfer"]["transferId"], "offset": 0}
            if job["upload"]:
                payload["data"] = base64.b64encode(b"wrong-client").decode("ascii")
            denied = other.command(
                "files_api", target_action="WRITE_FILE_CHUNK" if job["upload"] else "READ_FILE_CHUNK",
                payload=payload)
            assert denied["code"] == "NOT_FOUND"
    finally:
        # Release every accepted transfer even if an overlap/isolation assertion fails.
        if started:
            barrier = threading.Barrier(len(started))

            def finish(job):
                barrier.wait(timeout=10)
                return job["client"].command("client_files_finish_transfer")

            with ThreadPoolExecutor(max_workers=len(started)) as executor:
                futures = [executor.submit(finish, job) for job in started]
                results = [future.result(timeout=45) for future in futures]

    for job, result in zip(jobs, results):
        if job["upload"]:
            assert result["status"].startswith("Uploaded same-name.bin"), result["status"]
        else:
            assert result["status"].startswith("Downloaded shared.bin"), result["status"]
            assert (job["local"] / "shared.bin").read_bytes() == shared_content
            assert list(job["local"].iterdir()) == [job["local"] / "shared.bin"]

    with sqlite3.connect(cluster.directory / "subspace_db.sqlite") as connection:
        pending = connection.execute(
            "SELECT id,name,size,description,owner,storagePath,sha256 FROM PendingFileUpload ORDER BY id").fetchall()
    upload_jobs = [job for job in jobs if job["upload"]]
    assert len(pending) == len(upload_jobs)
    assert len({row[5] for row in pending}) == len(upload_jobs)
    assert len({row[4] for row in pending}) == len(upload_jobs)
    assert set(staging.iterdir()) == {Path(row[5]) for row in pending}
    for job in upload_jobs:
        row = next(row for row in pending if row[3] == f"Concurrent upload from client {job['index']}")
        assert row[1:4] == ("same-name.bin", len(job["content"]),
                           f"Concurrent upload from client {job['index']}")
        assert row[6] == hashlib.sha256(job["content"]).hexdigest()
        assert Path(row[5]).read_bytes() == job["content"]
        directory = f"client-{job['index']}"
        result = admin.command("files_review_publish", id=row[0], directory=directory)
        assert result["status"].startswith(f"Published {directory}/same-name.bin")
        assert (root / directory / "same-name.bin").read_bytes() == job["content"]
        assert not Path(row[5]).exists()
    assert (root / "shared.bin").read_bytes() == shared_content
    assert list(staging.iterdir()) == []
    catalog = database_catalog(cluster)
    files = {entry["path"]: entry for entry in catalog["entries"] if entry["type"] == "file"}
    assert set(files) == {"shared.bin", *(f"client-{job['index']}/same-name.bin" for job in upload_jobs)}
    assert admin.command("files_api", target_action="GET_PENDING_UPLOADS")["payload"] == []


def test_files_super_admin_all_operations_without_individual_file_permissions(live_cluster):
    from controller.services.files_service import FilesService
    from controller.services.file_transfer_client import TRANSFER_ACTIONS
    cluster = live_cluster
    admin = cluster.clients[0]
    root = cluster.directory / "published"
    staging = cluster.directory / "staging"
    local = cluster.directory / "local"
    for directory in (root, staging, local):
        directory.mkdir()
    content = bytes(range(256)) * 9
    source = local / "super-admin.bin"
    source.write_bytes(content)
    admin.command("files_import", root=str(root))
    assert_saved(cluster, admin.command("files_save"))
    assert admin.command("files_review_settings", staging=str(staging), chunk_size=1024)["status"] == (
        "Transfer settings saved.")
    assert admin.command("client_files_list")["upload_enabled"]
    assert admin.command("client_files_upload", path=str(source), description="Admin upload")["status"].startswith("Uploaded")
    pending = admin.command("files_api", target_action="GET_PENDING_UPLOADS")["payload"][0]
    assert admin.command("files_review_publish", id=pending["id"], directory=".")["status"].startswith("Published")
    downloads = local / "downloads"
    downloads.mkdir()
    assert admin.command("client_files_download", path=source.name, directory=str(downloads))["status"].startswith("Downloaded")
    assert (downloads / source.name).read_bytes() == content
    for action in (*FilesService.ACTIONS, *TRANSFER_ACTIONS):
        # Invalid/missing inputs may fail validation, but must never fail authorization.
        response = admin.command("files_api", target_action=action)
        assert response["code"] != "NOT_AUTHORIZED", action


def test_files_system_statistics_count_completed_transfers_and_survive_restart(live_cluster):
    cluster = live_cluster
    admin, user, _ = cluster.clients
    root = cluster.directory / "published"
    staging = cluster.directory / "staging"
    local = cluster.directory / "local"
    downloads = cluster.directory / "downloads"
    for directory in (root, staging, local, downloads):
        directory.mkdir()
    (root / "directory").mkdir()
    source = local / "content.bin"
    source.write_bytes(bytes(range(256)) * 17)
    admin.command("files_import", root=str(root))
    admin.command("files_save")
    admin.command("files_review_settings", staging=str(staging), chunk_size=1024)

    def statistics(client, files, uploads, downloaded):
        expected = {"totalFiles": files, "uploadsToday": uploads, "downloadsToday": downloaded}
        result = client.command("system_statistics", expected=expected)
        assert {key: result["rendered"][key] for key in expected} == {
            key: str(value) for key, value in expected.items()}

    statistics(admin, 0, 0, 0)
    # Prior dates must not contribute to today's counts.
    with sqlite3.connect(cluster.directory / "subspace_db.sqlite") as connection:
        connection.execute("INSERT INTO FileTransferCompletion(direction,completedDate) VALUES ('upload','2000-01-01')")
        connection.execute("INSERT INTO FileTransferCompletion(direction,completedDate) VALUES ('download','2000-01-01')")
    user.command("client_files_upload", path=str(source), description="Counted upload")
    statistics(admin, 0, 1, 0)
    pending = admin.command("files_api", target_action="GET_PENDING_UPLOADS")["payload"][0]
    admin.command("files_review_publish", id=pending["id"], directory=".")
    statistics(admin, 1, 1, 0)
    user.command("client_files_download", path=source.name, directory=str(downloads))
    statistics(admin, 1, 1, 1)
    user.command("client_files_download", path=source.name, directory=str(downloads))
    statistics(admin, 1, 1, 1)  # A local filename conflict cancels the transfer.
    begun = user.command("files_api", target_action="BEGIN_FILE_UPLOAD",
                         payload={"name": "cancelled.bin", "size": 1, "description": ""})["payload"]
    user.command("files_api", target_action="CANCEL_FILE_UPLOAD", payload={"transferId": begun["transferId"]})
    statistics(admin, 1, 1, 1)
    user.command("client_files_upload", path=str(source))
    pending = admin.command("files_api", target_action="GET_PENDING_UPLOADS")["payload"][0]
    review = local / "review"
    review.mkdir()
    admin.command("files_review_download", id=pending["id"], directory=str(review))
    admin.command("files_review_delete", id=pending["id"])
    statistics(admin, 1, 2, 2)  # Deleting pending metadata does not erase completion history.
    for client in cluster.clients:
        client.close()
    cluster.server.close()
    cluster.server.start()
    config = {**cluster.users[0], "host": "127.0.0.1", "port": cluster.server.port,
              "use_encryption": cluster.server.encrypted, "system_status_refresh_interval_seconds": 1}
    restarted = LiveClient(config, cluster.directory / "statistics-restart", visible=False)
    try:
        restarted.ready()
        statistics(restarted, 1, 2, 2)
    finally:
        restarted.close()
