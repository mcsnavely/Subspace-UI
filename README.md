# SubSpace UI

[![UI CI](https://github.com/mcsnavely/Subspace-UI/actions/workflows/ui-ci.yml/badge.svg)](https://github.com/mcsnavely/Subspace-UI/actions/workflows/ui-ci.yml)
[![License: GPL v3](https://img.shields.io/badge/license-GPL--3.0--only-blue.svg)](LICENSE)

The PyQt6 desktop client for SubSpace: your own little corner of the internet, run by you, for your people.
It connects to a [SubSpace Server](https://github.com/mcsnavely/SubSpace-Server) for chat, messaging,
notifications, the Welcome page and feed, file sharing, administration and plugins. It also includes the
SubSpace Server menu-bar app, the Theme Builder and the installer.

> 🚀 **New to SubSpace?** Start with the illustrated, step-by-step [User Guide](USER_GUIDE.md).

## Documentation

| Audience | Document | What it covers |
| --- | --- | --- |
| **Users** | [User Guide](USER_GUIDE.md) | Every end-user feature, step by step, with screenshots |
| | [Theme Builder](theme_builder/README.md) | Creating, editing and installing color themes |
| **Administrators** | [Installer](installer/README.md) | Installing and upgrading the server and client, and building the installer |
| | [Installing and using plugins](docs/plugins-admin.md) | Uploading, enabling and granting access to plugin bundles |
| | [SubSpace Server](https://github.com/mcsnavely/SubSpace-Server#readme) | Server setup, configuration and API (separate repository) |
| **Developers** | [Developer Documentation](DEVELOPER_DOCUMENTATION.md) ⭐ | Architecture, components, data flow, testing and guidelines; start here |
| | [Quick Reference](QUICK_REFERENCE.md) | Project layout, common patterns, key classes and debugging tips |
| | [Technical Analysis](TECHNICAL_ANALYSIS.md) | Architecture diagrams, threading, security and performance |
| | [Improvement Roadmap](IMPROVEMENT_ROADMAP.md) | Phased plan for future improvements |
| | [Developer Documentation Index](DOCUMENTATION_INDEX.md) | Reading paths through the developer documents |
| | [Developing plugins](docs/plugins-developer.md) | The plugin contract, bundle layout and the Java and Python sides |
| **Testing** | [Live Testing](LIVE_TESTING.md) | End-to-end tests with a real server and several UI clients |
| | [Sample Welcome screens](tests/resources/welcome/README.md) | Mock Welcome pages used in demos and tests |
| **Examples** | [System Graffiti plugin](examples/system-graffiti/README.md) | A shared, server-persisted wall of user-submitted sites |
| **Legal** | [License](LICENSE) and [Notice](NOTICE) | GPL v3 with additional terms; see [License](#license) below |

## Contents of this README

* [Connectivity](#connectivity) and [version compatibility](#version-compatibility)
* [Run Application](#run-application): [server menu-bar app](#subspace-server-menu-bar-app),
  [database cleanup](#database-cleanup), [addressed-message alerts](#addressed-message-alerts),
  [live message-board updates](#live-message-board-updates)
* [Continuous integration](#continuous-integration)
* [Live multi-client tests](#live-multi-client-tests)
* [Setup](#setup): [responsive action buttons](#responsive-action-buttons),
  [admin file configuration](#admin-file-configuration), [client files and upload review](#client-files-and-upload-review)
* [Pip Packages](#pip-packages)
* [Tips](#tips)
* [License](#license)

## Connectivity
Peer-to-Peer (P2P) in all cases.  While private connections will search to connect thru contacts sharing the same name
across multiple instances (if the saved IP in the contact doesn't work), Some instances may choose to serve only as 
public directories where users can auto connect once they are on-line.  

### Version compatibility
The UI version lives in [utils/version.py](utils/version.py) (`UI_VERSION`, format `MAJOR.MINOR.PATCH`). Before
every logon, including guest connections to remote systems, the UI calls the open
`AdminComponent` / `GET_SERVER_VERSION` endpoint (server 0.40.0-SNAPSHOT or newer) and compares the major and
minor numbers with the server's build version; the patch number and suffixes such as `-SNAPSHOT` are ignored.
On a mismatch, or when the server cannot report its version (older servers answer `NOT_AUTHORIZED`), the UI
does not log on: the connection fails, an **Incompatible Server Version** dialog and status-bar message name
both versions, and the error is logged. Keep `UI_VERSION` in step with the server's `build.gradle` major and
minor numbers. The verified server version is shown read-only as **Server version** in Main / System Status.
The old `SubspaceVersion` system property is no longer shown in Admin > System.

## Run Application

User names in **Admin > Users** must be unique, ignoring capitalization and
surrounding spaces in first/last names. Duplicate saves are rejected. The
access-request form displays an existing-name error without clearing entries;
correct the name and submit again. Approval rechecks the name on the server.
Creating and editing users uses the users property-group ID returned by the server,
not a fixed database ID. Wait for the user list to load before saving; if the group
cannot be resolved, the client reports an error without sending the save.
**Admin > Properties**, **Plug-ins**, and **User Roles** also use the loaded server
group IDs. Creating the first item in an empty group sends the group name instead,
which the server resolves (server 0.39.3 or newer). Deleting an item uses the
group ID from the loaded list.

**Welcome Feed (UI and server 0.43):** A superadmin can add one **Feed** resource
in **Edit Welcome** and manage its cards. Anyone with Welcome access can read
cards and comments; **Admin > User Roles > Post to Feed** grants commenting and
reactions. Cards and comments show timestamps and support image attachments.
See [Design your Welcome page](USER_GUIDE.md#design-your-welcome-page).

For a self-contained server/client installation or upgrade, see the
[Python/Qt installer and automatic packaging guide](installer/README.md).

### SubSpace Server menu-bar app

`SubSpace_Server_Manager.py` (package `server_manager/`) runs SubSpace servers in the
background and manages them from the macOS menu bar, in a window styled like System
Settings. It replaces the old `--server` launcher and the server project's
`tools/run_local_manager.sh`. It manages installed servers and the server project's
development build (`build/libs`): start, stop, restart, status, logs, server settings,
database create/load, users and roles, and opening the client.

```sh
./.venv/bin/python SubSpace_Server_Manager.py            # the menu-bar app
./.venv/bin/python SubSpace_Server_Manager.py --version
```

Layers: `runtime.py` (files, properties, database records), `supervisor.py` (the
foreground process launchd runs: Java from a JAR snapshot, bounded `server.log`,
`caffeinate -i` while **Keep Mac Awake** is on, stopping a JVM left running after
`Application run failed`), `service.py` (per-user launchd agents for each server and for
**Open at Login**; a detached-process fallback off macOS), `settings.py`, `registration.py`
(the installer hand-off) and `ui/` (Qt menu-bar item, window, dialogs). Servers keep running
when the app quits; logging out stops them, and **Start Server at Login** starts them again.
Only idle sleep is prevented. State lives in `~/Library/Application Support/SubSpace Server/`;
set `SUBSPACE_SERVER_MANAGER_HOME` and `SUBSPACE_LAUNCH_AGENTS_DIR` to isolate it (the test
suite does this automatically). See the [User Guide](USER_GUIDE.md#the-server-menu-bar-app).

The client opens on **System Browser**. System banner and owner-avatar previews
scale to their display areas while preserving aspect ratio and original saved pixels.
In **Admin > System**, check **Remove Image** beneath the System Banner or Owner Avatar label,
then **Submit** to save a null image value (requires server 0.33.1+). Uncheck before
submitting to cancel removal; the preview is retained until the server confirms it.
Unchecked previews still accept replacement images by drag and drop.
Welcome and Messaging, and all seven admin pages, shrink their content
viewports instead of scrolling the whole page. Text fields can shrink to one
line, tables and lists to compact viewports, and image previews to small
thumbnails. System Description and System Info retain their compact preferred
height but can shrink further. Only the active tab constrains the window's
minimum size. Action buttons retain readable natural sizes and wrap as needed;
the window stops shrinking before controls are clipped. Scrolling inside text,
tables, and lists remains available for overflowing content.
Embedded Client and Admin dashboard panels also have no outer scroll area;
their splitters and the dashboard window honor the active page's compact
minimum so panel contents cannot be pushed outside the visible container.
Submit snapshots the images, then encodes PNG data and sends the property update
on a worker thread so large images or a slow connection do not block the UI.
Submit remains unavailable until server confirmation; errors retain the images
for retry and missing confirmations are reported explicitly.
Welcome decodes inline images on a worker thread and displays previews bounded to
1600 x 1200 pixels, without changing the saved originals. Unchanged admin previews
are reused after confirmation. Image data is not dumped into the Welcome log.
The client Welcome view preserves its scroll position when content reloads and
starts at the top after a new remote connection.
Large image updates require server 0.33.2+ for complete TCP reads and an increased,
bounded JSON string limit (64 MiB). No database migration is required.
The UI accepts framed responses up to 512 MiB − 1 byte. A Welcome refresh inlines every system
image in each entry, so two large images can produce frames of about 160 MB.

### Database cleanup

**Main / System Status > Compact Database** is available to super-admins on
server 0.35.0+. The compact button, last-run time and result appear in the fourth
status column, beside connections, totals and transfers.
Narrow status panels scroll horizontally to keep all four columns accessible.
After confirmation, the server deletes chat rooms whose creation
and most recent message are older than the retention period, together with their
messages, memberships and matching invitation notifications, in one transaction.
Reading, joining, leaving or inviting does not extend message-based retention.
Empty rooms use their creation time. Users are not deleted.

Configure the local UI property in `application.properties` (restart after changes):

```ini
[maintenance]
chat_room_retention_days = 30
```

Valid values are 1–36500 days; missing settings default to 30.
The dashboard's in-memory application log is limited to 5 MiB by default.
Set `[logging] max_size_bytes` in `application.properties` to change this
limit; old entries are trimmed when new output exceeds it.
Passwords, file contents, and raw network payloads are not written to logs.
**Last compact** displays this UI's last successfully confirmed cleanup for the
connected server, saved locally using Qt settings and displayed in local time.
Failed, denied, timed-out or disconnected requests do not update it. A timeout
or disconnect leaves the server outcome unknown. Totals refresh after success.
This is logical row cleanup, not SQLite `VACUUM`; freed pages are reusable without
rebuilding the live database file. No schema migration is required.

Third-party plugins have separate, startup-discovered server JARs and local
PyQt6 modules. One trusted ZIP bundle installs both through **Admin > Plug-ins**;
ordinary clients install their matching UI half through **Client > Plug-ins**.
Built-in views remain unchanged. See the [plugin developer guide](docs/plugins-developer.md)
and [plugin administrator guide](docs/plugins-admin.md) for descriptors, roles,
containment, restart activation, and confirmed destructive uninstall.
The [System Graffiti example](examples/system-graffiti/README.md) bundles a
server plugin with an ANSI-terminal PyQt6 client and shared, server-persisted data.
Across the application, disabled action buttons are hidden and return when enabled;
read-only checkboxes and radio buttons stay visible because they display values;
explicitly hidden conditional actions remain hidden until their screen exposes them.
Hidden buttons reserve no space. Button-only grids compact visible actions in their
original order and reflow again when actions return; mixed form layouts stay intact.
Main class to run: 

```
SubSpace_Gui_Main.py
```

Create the local runtime configuration before starting the application:

```bash
cp application.properties.example application.properties
```

Set the server address, encryption setting, and login values under `[connection]`. Set the system-status polling period
in seconds with `[system_status] refresh_interval_seconds`. The local `application.properties` file is ignored by Git.

### Addressed-message alerts

The UI polls for **unread public/private messages explicitly listing the logged-in
user as a recipient**. Other accessible public messages do not trigger alerts.
Configure the interval in `application.properties` (default: five minutes):

```ini
[messaging]
poll_interval_seconds = 300
```

Polling starts after one full interval, only for connected users, and stops on
disconnect/shutdown. Each successful poll compares the count with the previous
successful poll in that UI session. A temporary summary appears in Notifications
only when the count increases; equal/decreasing counts do not repeat alerts.
Reading messages lowers the count, so a later increase can alert again. Dismiss
removes the local alert without marking its messages read. Server notification
refreshes do not remove it. The poll itself saves nothing on the server and does
not run while the UI is offline. A fresh UI session starts with a count of zero, so
unread messages received while offline can alert after login's first scheduled poll.

### Live message-board updates

When another connected client adds, edits or deletes a topic or message, the server
pushes `MESSAGE_BOARD_CHANGED` to every other connected user who can view the board.
Messaging then refreshes the topic list, or the open topic's messages and unread
markers, without reconnecting. A pushed message change also checks addressed messages
immediately instead of waiting for the next poll. Each recipient of a new message
(except its author) also gets a saved **New Message** notification naming the message
title and topic; it appears in Notifications and is delivered at login if offline.
Requires a server with message-board change pushes (0.41.0+).

Requires server 0.28.0+ and the addressed-message polling permissions migration
described in the backend README. Poll errors appear in Messaging.

To run the regular tests (live tests are skipped unless explicitly enabled):

```
python3 -m pytest tests/
```

To run the complete suite, including the opt-in live tests, against an existing backend build:

```bash
QT_QPA_PLATFORM=offscreen venv/bin/python -m pytest tests/ --live \
  --live-server-project ~/IdeaProjects/SubSpace-Server -q
```

Add `--live-build` to rebuild the backend first. Live tests use disposable databases and
processes, so the opt-in remains required for ordinary runs.

Coverage tooling (`pytest-cov` and its `coverage` dependency) is included in
`requirements.txt`. To run tests with line and branch coverage:

```bash
QT_QPA_PLATFORM=offscreen ./.venv/bin/python -m pytest tests/ \
  --cov=controller --cov=view --cov-branch --cov-report=term-missing
```

to generate a file containing all dependencies:

```
pipreqs --force ./
```

## Continuous integration

[`.github/workflows/ui-ci.yml`](.github/workflows/ui-ci.yml) runs on pushes to `master`, on pull requests, on
demand, and whenever server CI reports a new server build.

* **Repositories:** it checks out this repository into `ui/` and
  [mcsnavely/SubSpace-Server](https://github.com/mcsnavely/SubSpace-Server) beside it in `server/`. The server
  stays outside the UI checkout, so the UI's own checks (such as the license-header test) never see the
  server's files.
* **Server version:** it tests against the server's default branch (`master`), or against the exact commit sent by server CI.
* **Tests:** it builds the server with JDK 21, then runs every unit and live test with Python 3.14 on Ubuntu and
  on macOS. Four isolated shards per platform each run a deterministic subset of the collected tests; no tests
  are omitted. Each shard uploads its own results and reports its slowest tests. The macOS run adds the launchd
  menu-bar app tests.
* **Installer:** on macOS it also builds the installer and uploads the release ZIP as the
  `subspace-installer-macos` artifact.

To repeat the CI run locally:

```bash
QT_QPA_PLATFORM=offscreen ./.venv/bin/python -m pytest tests/ --live \
  --live-server-project ~/IdeaProjects/SubSpace-Server
```

## Live multi-client tests

See [LIVE_TESTING.md](LIVE_TESTING.md) for the end-to-end flow with diagrams: the
architecture, fixture lifecycle, worker command loop, configuration, seeding, artifacts and
how to write a new live test.

Message-board messages, threads, and topics are bold while they contain messages unread
by the logged-in user. Public and private messages have persistent per-user read state;
displaying a message marks it read after server confirmation. Hidden views do not mark
messages read. This requires server 0.27.0+ and its read-tracking migration on existing
databases (see the backend README). Read-tracking errors remain visible in Messaging.

The opt-in suite starts a real SubSpace server and three independent Qt UI processes.
It verifies concurrent login, exact connection counts displayed in each dashboard, room
creation/invitation/join through the chat controls, and messages from every user rendered
in all three clients. It also checks that closing one client leaves the server and peers running.
No mock server is used.
Against a push-capable server it also asserts that message polling is absent,
hidden-room delivery does not mark messages read, and reconnecting recovers offline messages.
Chat invitation scenarios verify automatic online notification delivery, owner/room
metadata, Join and Ignore through Client Notifications, recipient-specific notification
removal, membership changes, and offline invitation delivery on login followed by
joining and retrieving room history.
Message-board scenarios also verify unread fonts at all three levels, hidden-view
behavior, independent users' reads, and persistence after reconnect.
Addressed-message scenarios run with short configured intervals and verify
public/private recipient filtering, read-message exclusion, no-repeat/increasing
count alerts, dismissal, stopping offline, reconnect, different poll intervals,
and the absence of saved server notifications.
User-to-user notification tests send through both the dashboard and Client Notifications
compose dialogs, verify online/offline labels in the recipient picker, automatic online
delivery, replies, exact subject/body/sender, and exclusion of unrelated users.
They also verify marking read/unread, deleting only one recipient's copy, retaining an
offline recipient's unread copy until login, and removing the shared server notification
after the final recipient deletes it.
Database cleanup tests exercise the dashboard confirmation and real socket request,
verify stale-room/dependent-row deletion while retaining active rooms, reject a
non-super-admin, and verify local persisted last-run timestamps and successful no-op
cleanup. They cover the default 30-day and configured 15-day retention, cancellation
without deletion, transactional rollback (including invitations) on a database
failure, preservation of the last successful timestamp, and successful retry.
Run them against a disposable server/database:

```bash
QT_QPA_PLATFORM=offscreen venv/bin/python -m pytest tests/live/test_database_compact.py \
  --live --live-build --live-server-project /path/to/SubSpace-Server -q
```

Force-offline tests use Client → List All Users to force one or several users offline.
They verify that forced clients disconnect while other clients stay connected, and
that the online counts and status text update. They check that forcing yourself
offline is rejected and that banned users cannot log back on ("User is banned").
Unbanned users can reconnect. A seeded non-super-admin role cannot see the Force Offline action,
even after selecting an online user.

With Java 19+ and both projects' dependencies available:

```bash
./.venv/bin/python -m pytest tests/live --live \
  --live-server-project /path/to/SubSpace-Server --live-build -v -s
```

Omit `--live-build` to reuse the newest executable jar in the backend's `build/libs`,
or supply `--live-server-jar /path/to/server.jar` instead of a project path.
Add `--live-visible` to watch the automated windows; otherwise Qt uses its offscreen
platform. Encryption is enabled by default; `--live-no-encryption` tests plaintext transport.
Ordinary test runs skip this suite.

The live notification tests cover online/offline delivery, recipient isolation,
and socket-level push suppression for empty notification lists, including after
deletion. Explicit empty-list refreshes must still complete.

Most runs create a new SQLite database using the selected jar's bundled initialization
scripts, generate three disposable logins, and start the server on an ephemeral port.
The test users have the seeded super-admin role so permission restrictions do not obscure
transport/UI failures; this is not an authorization test. Your live database and local UI
configuration are never read or modified. Each client also has isolated Qt settings.
The dedicated `tests/live/test_seed_startup.py` cases instead execute the real
database create/load commands, retain every seed record including the bundled admin,
and verify server startup, UI login, and admin-only maintenance over both encrypted
and plaintext connections.
Server and client processes are stopped automatically, including on failure.
The pytest temporary directory (printed with `-s`) retains the database, server/client logs,
and dashboard screenshots for diagnosis, subject to pytest's normal temporary-directory
retention. Treat these logs/databases as local test data, not files to commit.

## Setup

### Responsive action buttons

Related action buttons stay together in their existing order and use their full
label width plus normal style padding, rather than stretching to fill a row.
Action groups wrap onto additional rows as their panel narrows and rejoin as it
widens. Fixed-size controls, such as the Files help button, stay compact when rows
wrap. Hidden actions reserve no space, and label/font changes update the layout.
Inputs and content areas can still expand. Native confirmation dialogs retain
their platform button arrangement.

### Admin file configuration

**Admin > Files** catalogs files on the connected server's filesystem (admin only).
Enter a directory path on the server and an optional Java exclude regex,
then click **Import / Replace Catalog**. The UI asks the server to scan and previews
root-relative paths/filenames, entry types, and file sizes in bytes; it never reads
or uploads file contents. The root directory is recorded as `.`. Regex matching
uses `/`-separated relative paths; excluding a directory excludes its whole subtree.
Symbolic links and special files are skipped. Scan errors leave the previous
catalog unchanged.

Importing loads an **unsaved preview**. Edit paths/filenames, file sizes, and optional
file/directory descriptions, remove unwanted rows with **Remove Selected Entry**,
or add metadata with **New Entry**. None of these preview operations writes to the
server. Click **Submit / Save Changes** when review is complete to save the catalog.
Save publishes the displayed rows; it does not scan or apply a new exclude regex.
If the scan finds no downloadable files, verify the directory on the connected
server and retry with a blank exclude regex.
Importing again replaces the displayed preview after confirmation, not the server's
saved catalog. **Reload** retrieves the saved configuration and asks before discarding
an imported preview. Save/load failures are shown on the tab and failed saves retain
the preview. The model-backed table renders visible rows without constructing a
widget item for every imported cell.
Metadata is saved in the server's dedicated `FileConfiguration` and `FileEntry`
database tables through `FileComponent` (server 0.31.0+), not in admin properties.
The scan uses the server process's filesystem permissions. Absolute paths are
recommended; relative paths resolve from the server process's working directory.
No local directory picker or client filesystem scan is used. Scanning returns
metadata without changing the database; saving requires an explicit submission
after the admin reviews the preview.
**New Entry**, **Save Selected Entry**, and **Delete Selected Entry** use individual
entry CRUD messages. **Delete Configuration** removes the settings and entire
catalog. These operations never create, modify, or delete filesystem content.
Reload checks saved paths on the server and grays out entries that no longer exist.
**Compact** is enabled only while missing entries are listed; it removes all their
catalog database records after confirmation and never deletes filesystem content.
For an already-saved catalog (not an imported preview), individual entry operations
reload the catalog; unsaved changes elsewhere require confirmation before being
discarded. **Submit / Save Changes** saves the whole catalog atomically; submitting
a re-import replaces all previous rows.

### Client files and upload review

Click **Files** in the Client window to fetch the complete published metadata list
(relative filename/path, type, byte size, and description). **View Files** controls
listing, **Download Files** controls downloading one selected file at a time, and
**Upload Files** controls uploading a local file with an optional description.
Only the current directory's immediate children are displayed. Double-click a
directory to open it and use **Up** to return to its parent; the current path appears
above the list. Refresh preserves the current directory if it still exists,
otherwise returns to the root. Missing parent metadata is represented by navigation-only
directories so manually entered nested files remain accessible.
The server enforces these permissions on every request/chunk, not just the UI buttons.
**Super Admin** permits all file operations regardless of the individual file
permission checkboxes. Transfer ownership and filesystem validation still apply.
File sizes are displayed using the most appropriate unit (B, KB, MB, GB, TB, PB;
1,024-based), while metadata and admin size editors retain exact byte counts.
Main / System Notes also shows server-derived **Total files**, **Uploads today**,
and **Downloads today**, organized into three columns: connections, totals, and
file transfers. Total files counts published file metadata, not directories
or pending uploads. Daily counts include successful completions (including admin
review downloads), use the server's local calendar date, and survive server restarts.
Cancelled, incomplete, and server-failed transfers do not count. A download is
counted when the server successfully serves its final chunk, independently of
subsequent client-side saving.

Set `[files] download_path` in `application.properties` to an existing local download
directory. Blank disables downloading. Completed downloads preserve the original
basename and content; existing local filenames are never overwritten. Transfers
run in worker threads, write bounded chunks directly to disk, and verify byte counts
and SHA-256 checksums before completion. Cancellation/failure removes partial local
downloads. Transfer settings are snapshotted when a transfer starts.

In **Admin > Files**, use **Load Settings / Review Queue** to load the server's
transfer settings and pending uploads. Configure an existing writable **Upload
staging directory** that neither contains the published root nor sits inside it
(a sibling directory works), and a **Chunk size** between 1,024 and 1,048,576 bytes
(default 65,536). Wait for **Transfer settings saved.** before uploading.
Completed uploads and descriptions persist in the server database but are invisible
to ordinary users until reviewed. Select an upload and use **Approve / Move to
Directory** to publish it into an existing root-relative directory; publication
adds its metadata to the downloadable catalog. Filename/catalog conflicts are
rejected without overwriting anything. **Download for Review** lets admins inspect
the original content locally without publishing it (uses the same local download
path setting). Files are never automatically opened. **Delete Uploaded File** removes both the
staged file and its pending metadata after confirmation. Reload the catalog after
publication; submitting a full catalog draft still replaces the complete saved list.

Existing server databases also need `migrate_file_transfers.sql` (see the server
documentation) to install the new tables and permission/service mappings.

For an existing server database, stop and back up the server, apply
`src/main/resources/script/migrate_file_configuration.sql` from the server checkout,
and restart the updated server. Do not recreate or reload an existing database.
The migration adds the dedicated tables and authorization mappings without touching
existing data. The earlier experimental `FileConfiguration` admin property is no
longer used; re-import the server root to populate the new tables.
If the Files migration was already applied for 0.30.0, run it again to add the
admin-only `SCAN_FILE_DIRECTORY` mapping; it is safe to repeat.

**Admin > User Roles > New Role / Edit Role** includes **Upload Files**,
**Download Files**, **View Files**, **View Users**, **Chat Rooms**, and **Six Degrees**
permissions. Permission checkboxes are grouped by subject with borderless headings,
aligned columns, and comfortable spacing in both the role summary and editor.
They persist as `uploadFiles`, `downloadFiles`, `viewFiles`, `viewUsers`, `chatRooms`,
and `sixDegrees` in the existing role properties. Missing values on older roles are
added as false by the server at startup. Catalog listing requires `ViewFiles`;
configuration and metadata modifications require `SuperAdmin` through the server's
normal authorization flow. Upload/download permission flags are recognized by the
server's role model; binary file transfer itself is not implemented here.

Use a project virtual environment rather than installing into Homebrew's system-managed Python:

```bash
python3 -m venv .venv
./.venv/bin/python -m pip install -r requirements.txt
./.venv/bin/python SubSpace_Gui_Main.py
```

VS Code defaults to `.venv/bin/python`. If an interpreter was previously selected, use **Python: Select Interpreter**
to select it explicitly. In PyCharm, select the same interpreter in the project settings.
Always use this interpreter to install dependencies and launch the app.

The `Crypto` imports are provided by `pycryptodome`, not the plain `crypto` package.

## Pip Packages

Install all dependencies at once:

```
./.venv/bin/python -m pip install -r requirements.txt
```

Or individually:
* pip3 install pyqt6
* pip3 install cryptography
* pip3 install pycryptodome
* pip3 install pytest
* pip3 install pytest-qt
* pip3 install pipreqs

## Tips
* With server 0.26.0+ and the chat-push permission migration applied, live chat uses
  pushed messages over the existing encrypted/plain TCP connection instead of
  three-second message polling. All joined rooms receive messages, even while another
  panel is displayed. Messages are deduplicated by ID; room entry/reconnect fetches
  missed history and restores each room's last-read message after reconnect. The read
  cursor advances only to the last message visible in the chat view; fetching history
  alone does not mark it read.
  Each room also remembers the last message at the bottom of your chat window,
  including when you scroll back. Selecting the room or reopening Chat restores that
  message at the bottom where the available scroll range allows. If you are partway
  through an extra-long message, new messages, refreshes and reopening Chat keep you
  at the same point in it during the session. Short histories stay
  top-aligned, and scrolling cannot go before the first message. These local bookmarks
  survive logoff and application restarts
  and are separate for each server, user, and room; scrolling back does not move the
  server's furthest-read marker backward. A new profile falls back to the server's
  saved read position. If the bookmarked message is no longer available, the server's
  read position (or the newest available message) is used instead. While the chat
  view is still collapsed or being laid out (for example right after startup), no
  bookmark is saved and nothing is marked read; the restored message is applied once
  the view has a size.
  Messages from other users are left-aligned; your messages are right-aligned.
  Each sender gets a random text color from the active scheme, kept consistent during
  the login. Available colors are used once before any are reused.
  Older servers, denied capability checks, and capability timeouts explicitly fall back
  to polling. The selected room's Members list refreshes every five seconds
  while the chat panel is visible, in both push and polling modes, showing
  membership changes and current online/offline status. The selected member stays
  selected across refreshes while they remain in the room. It also refreshes
  immediately when selecting a room or reopening the panel. Refresh failures
  appear in the chat status area; subsequent refreshes retry automatically. Room
  creators and system super-admins can remove joined members or pending invitees;
  removal revokes any invite, and non-admins cannot remove administrators.
  With server 0.37.0+, super-admins can select any listed room and click **Join Room**
  to participate without an invitation, even when the room is full or was previously
  left or ignored. Until they join, administrator-visible rooms remain read-only.
  With no room selected, **Join Room** still accepts a room ID. Ordinary users retain
  the invitation and capacity restrictions. Rebuild and restart the updated server;
  updating only the UI does not change server-side join permissions.
  With server 0.38.0+, super-admins can also select any room and click **Delete Room**,
  without joining it first. Deletion still requires confirmation and permanently removes
  that room, its memberships, and its messages. Ordinary users can delete only rooms
  they created. Rebuild and restart the updated backend to enable this permission.
  Existing server databases require the server project's
  `src/main/resources/script/migrate_chat_push_permissions.sql` and
  `src/main/resources/script/migrate_chat_room_kicks.sql`; back up and migrate
  while the server is stopped, then restart both server and UI.
* **New Notification** is available in both the dashboard Notifications panel and the Client Notifications tab.
  Search and check one or more registered recipients (online or offline), enter a subject and message, then
  send. Success is shown only after server confirmation. Rejected or timed-out sends retain the draft; a
  timeout means delivery is unknown, so check before resending. Offline recipients receive stored notifications
  through the normal notification run after logging in. Sending requires `PostMessages`; reading/marking/deleting
  requires `ViewMessages`, and loading the recipient directory requires `ViewProps` on the selected server.
  Server 0.22.2-SNAPSHOT fixes multi-recipient retrieval; existing servers also need the documented notification
  permission migration. Composing in a remote Client tab sends through that tab's server and logged-in user.
* The main window is a resizable, tiled dashboard: Main / System Status and Notifications above Client and Admin.
  Client and Admin load automatically after connecting and stay inside the dashboard. Drag the dividers to give
  a panel more room; dense forms scroll without shrinking the text. The UI connects automatically at startup
  using the configured server and login settings. There are no Connect or Shutdown controls; the UI no longer
  provides a server shutdown action. Closing the dashboard does not shut down the server.
  Main / System Status shows connected, logged-in and not-logged-in users plus server-wide total users,
  total messages, total chat rooms, database size (B/KB/MB/GB/TB, 1024-based) and the absolute database path
  with file name. These values need server 0.29.0-SNAPSHOT or newer and a super-admin login; values an older
  server does not send show as "Unavailable". The path is selectable, and its tooltip shows the full path.
  Session counts and server totals sit side by side in two columns next to the rocket, with the database
  size and path on one full-width line below, leaving the rest of the tile to the application log.
  The transfers column also shows the read-only **Server version** reported by the server before logon.
  A compact, fixed-size **Network Messages** button opens network diagnostics.
  **Refresh** in the Notifications tile reloads notifications and clears its accented
  new-notification indicator.
  Dashboard dividers are darker than the window background and remember their last dragged positions across
  restarts, using the platform's `QSettings` store under `SubSpace/SubSpace-UI`, group `SplitterPositions`.
  Delete that group to reset the dashboard dividers.
  Vertical edge tabs toggle individual dashboard panels: Main and Client on the left, Notifications and
  Admin on the right. A minus marks an open panel and a plus marks a collapsed panel. Click again to restore
  it without losing its contents. Other panels expand into the freed space; the last open panel cannot
  be collapsed. Edge controls remain usable even when disconnected.
  Panel collapse states are saved automatically and restored at startup in the same `QSettings` store,
  under `DashboardPanels/MainWindow`. Delete that group to reopen all four panels by default.
  Main, Notifications, Client, and Admin each use a subtly different shade of the active theme's
  window background. These shades are derived automatically for every color scheme, including custom schemes;
  input backgrounds and text accents retain their theme colors.
  Each dashboard panel has a full-width title strip darker than its own background, with subtly heavier
  text at the normal font size. Title colors are derived from the active theme, so all schemes are supported.
  Selecting a notification also clears the indicator. Collapse the application log or Client's systems list
  to free space. Editors, auxiliary dialogs, and **Network Messages** still open separately.
  Client connection statistics use two compact rows for the current
  and previous connection, with durations alongside them; hover over timestamps for full date/time details.
  Connection history is retained automatically and has no Reset button.
* Admin's read-only **Users** tab shows only the user's Assigned Roles in an immutable list.
  The list grows from two to four rows and scrolls for longer lists. Available roles and assignment controls
  appear only in the **New User** and **Edit User** dialogs.
  The read-only password hash wraps across two visible lines with scrolling and copying available; wrapping
  does not alter the hash sent when updating a user.
  **New User** and **Edit User** accept a normal password in a masked field; leave it blank on edit to keep
  the existing password. New passwords are saved as base64-encoded SHA-256 hexadecimal text, matching the
  server's logon verifier. Log on with the original password, not the displayed hash.
  Passwords saved with the earlier raw-digest encoding must be re-entered and saved using **Edit User**.
* Admin's **User Roles** tab is read-only. It selects the first role by default, keeps the last selected
  role across refreshes, and falls back to the first role if that role no longer exists. Accessible plug-ins
  appear as an immutable list; use **New Role** or **Edit Role** to change role settings and plug-in access
  in a popup dialog.
* Client Messaging has draggable dividers between Topics and the Threads/Messages lists, between Threads and
  Messages, and between navigation and the message reader. Use **Topics / Threads / Messages** to collapse
  navigation for more reading space; expanding it preserves the current selections.
* In **Admin > System**, drop a local image file (or image data) into System Banner or Owner Avatar, then click
  **Submit**. Invalid drops leave the previous image intact. Saving waits for server confirmation; connection,
  encoding, and server errors appear below the form and retain your edits for retry. Restart the UI before retrying
  a connection failure. Large images are sent as complete framed messages without discarding partial writes.
* Startup shows a small, theme-colored window containing only a progress bar. It advances as the socket
  connects, the handshake completes, and login succeeds, then gives way to the dashboard. Connection work
  runs off the UI thread so the window stays responsive. If connecting or login fails (including no login
  response within 15 seconds), the dashboard opens with the error in its status bar and application log.
* Main-window connection failures are shown in the status bar and application log without closing the app.
  This includes refused connections, timeouts, handshake errors, and rejected logins. Check the server and
  connection settings, then restart the UI to retry.
* Select the application's color scheme in `application.properties`:
  ```ini
  [appearance]
  color_scheme = system
  ```
  `system`, the default, uses the operating system's own look: native macOS or Windows widgets, the OS accent
  color, and Light or Dark appearance. Panels and accents switch immediately when the OS appearance changes. The
  name `system` is reserved, so it cannot be edited or used for a custom theme. The other available schemes are
  `brown`, `dark`, `light`, `colorful`, `aurora` (high-contrast navy and violet),
  `earthy` (parchment and olive), `cyberpunk` (neon yellow, magenta, and cyan on deep plum),
  and `tokyo_night` (periwinkle and lavender on midnight blue). The value is the base filename of a
  `.properties` file in `color_scheme/` (without the extension). Restart the app to apply a change of theme.
  Each scheme defines `[colors]` entries using `#RRGGBB` values for windows, text, inputs, buttons,
  selections, links, tooltips, borders, and disabled text. Copy an existing file to create a custom scheme,
  or use the [theme builder](theme_builder/README.md) (`python SubSpace_Theme_Builder.py`, or
  `./SubSpace-theme-builder` in an installation), a PyQt tool with a color picker and live preview that edits,
  saves and activates themes. Themes in the `color_scheme/` folder beside the client executable override
  bundled themes of the same name. An omitted appearance setting uses `system`; missing files and invalid colors
  produce explicit startup errors.
  Every scheme also defines `attention`, `attention_selected`, and `outgoing` colors. Network Messages uses
  distinct attention/incoming and outgoing accents, with arrows continuing to identify direction.
  Unsaved edits, unread notifications, online usernames, chat creators, and search results use the attention
  accent instead of hard-coded yellow. Selected unread buttons use `attention_selected` for contrast.
  Light schemes use deeper accents; dark schemes use brighter accents. Custom schemes need all three entries.
* In **Network Messages > Fields**, drag column and row boundaries to resize cells. Rows wrap their contents;
  select a field to read and copy its complete value in the scrollable pane below the table.
  Drag the divider between the table and value pane to give either more space. Decode Fields applies to both views.
  Incoming messages and refreshes preserve the selected message's field, text selection, and scroll position
  while that message remains in the current results.
* **Admin > System** saves use the property-group ID returned by the server, including databases whose
  group IDs differ from the original seed. Success is shown only after the server confirms the save;
  failed saves retain edits for retry. Server 0.39.2 or later repairs orphaned legacy built-in
  property-group references on normal startup without replacing saved values. Restart with the updated
  server to apply that repair; do not reload seed data to repair an existing database.
* Admin's **Role Authorization** tab (between System and Properties) loads request-to-role permission mappings
  when selected. Edit Component, Action, and Role Fieldname directly, or use **Add Row** and **Delete Row**.
  IDs are managed automatically. Unsaved values use the theme's attention accent; **Save Changes** applies edits and deletions,
  restoring normal text color only after the server confirms each save. Errors retain unsaved changes for correction
  and retry. Switching tabs preserves unsaved edits rather than replacing them with refreshed data.
  Rows are grouped alphabetically by Component, then ordered by Action, when loaded and after saving.
* In the Remote Client's System Browser, **List All Users** opens the selected system's user list and requests
  `GET_ALL_USERS_WITH_STATUS` from `AdminComponent`. It shows username, last connection date, and last IP.
  Online usernames are bold with the theme's attention accent; opening the list again refreshes it.
  Dates are displayed as returned by the server.
  Select one or more online users (Ctrl/Cmd/Shift-click) and press **Force Offline...** to disconnect them
  immediately via `DISCONNECT_USERS`. The confirmation dialog lists the users and offers
  **Also ban these users from logging on again**; banned users are rejected at logon. Only super admins are
  authorized; other users see an error. You cannot force yourself offline. The list refreshes afterwards.
  Requires SubSpace Server 0.22.3 or later.
* Welcome content can use `{{PropertyName}}` placeholders (case-sensitive; `{{ Name }}` with spaces is allowed)
  for any name on the **System Properties** or **Properties** tabs; on a clash the System Properties value wins.
  The server substitutes them in the welcome sent to clients, and unknown placeholders are left unchanged.
  **Edit Welcome** edits the raw templates (`GET_ALL_WELCOME_TEMPLATES`), shows a substituted preview, and lists
  the available placeholders with their values; double-click one to insert it at the cursor.
  Placeholders whose value is a base64 image (PNG, JPEG, GIF, BMP or WebP, raw or as a `data:` URI) are shown
  as `[PNG image, N KB]`. When Content Type is **HTMLContent**, double-clicking one inserts an inline
  `<img src="data:image/png;base64,{{OwnerAvatar}}" alt="OwnerAvatar"/>` tag; the placeholder stays in the
  template, so the server sends the current image. Add `width`/`height` attributes to scale it. For other
  content types the plain `{{Name}}` token is inserted. The preview decodes each image once and caches it.
  Placeholder values are cached on both sides: the server clears its cache only when the `system` or
  `properties` group changes, and the client re-requests `GET_WELCOME_PLACEHOLDERS` only after a successful
  edit on those tabs (edits made by other admin clients appear the next time this client reconnects).
  Requires SubSpace Server 0.25.0 or later. Against an older server the editor falls back to the live welcome
  entries so they remain editable, and the placeholder list reports that a newer server is required.
* The Remote Client's System Browser includes the configured startup connection as an `Administrator` tab.
  It reuses the main window's session and supports the normal client features, but does not allow user registration
  (`Request Access`) or disconnect. Other connected systems retain their own tabs and controls.
* Inside the Client window only, server-backed navigation and action controls are hidden until their session's
  available-services list arrives, and remain hidden unless their exact component/action pairs are advertised.
  Switching servers applies that server's list; refreshed lists also hide revoked actions and move an unavailable
  open page to the first available page (or leave the content area empty when none is available).
  Guest connections (address-book entries without a password) cannot fetch a list, because servers only list
  services for logged-on users; they show just **Welcome** and **Request Access**.
  Address-book and user-search controls use the startup session's list. Local-only controls remain unchanged,
  as do Admin, dashboard, and standalone notification windows. This is a presentation filter, not a replacement
  for server authorization.
* The read-only message display shows the author's name under `From:` and, on the line directly below, other
  recipients under `To:` (`Everyone` for public messages with no listed recipients, `No recipients` for private
  ones). Both lines stay visible and are filled in when a message is selected.
  Names update when the user list arrives; unknown users are displayed as `User <id>`.
  `Reply` opens a new message addressed to the original author, with each original body line prefixed by `>>`.
  The reply is authored by the currently connected user, prefixes the original title with `RE: `,
  and inherits the original message's private flag. The reply is added to the original message's thread.
* Chat room names are unique per owner: different users can each create a room named `testing`.
  Room IDs identify chat operations, messages, membership, and invitations, so same-named rooms remain separate.
  Duplicate names show the owner's name and room ID in the list; hover over any room for its owner and ID.
  **Join Room** accepts a numeric Room ID, or use **Join** on the invitation notification.
  A rejected New Room request leaves the current room selected;
  newly created or joined rooms are selected only after confirmation and arrival in your room list.
  Existing rooms require an invitation and joining before you can send messages; administrator access alone
  does not bypass room membership.
  Rooms and Members use short, scrollable lists side by side above the full-width chat history.
  The message entry and Send button sit below the history.
* Window positions and sizes are remembered between runs (in the platform's `QSettings` store under
  `SubSpace/SubSpace-UI`, group `WindowPlacement`). If a saved position no longer fits on any connected screen, the
  window is centered on the primary screen instead. Delete that group to reset all window placements.
* Popups (dialogs and messages) open centered on the main dashboard window, wherever it is, and keep only their
  remembered size; they stay fully on the dashboard's screen. While the dashboard is hidden or minimized they use
  their own remembered position. Native macOS file pickers are positioned by macOS.
* If you get connection reset by peer errors, it could be due to a JSON parse error (like it needs double quotes around name.)

## License

Copyright (C) 2022-2026 Michael C Snavely, Sr. Original author: Michael C Snavely, Sr.

SubSpace UI is licensed under the GNU General Public License version 3 only (`GPL-3.0-only`), with additional
terms under section 7. The full license is in [LICENSE](LICENSE), and the copyright notice and additional terms
are in [NOTICE](NOTICE). In summary, the additional terms require you to:

* (b) keep the attribution "Original author: Michael C Snavely, Sr." in source file headers and in every
  application's About dialog;
* (c) clearly mark modified versions and not represent them as the original work.

Under term (e), the license grants no rights to use the name "SubSpace" or its logos.

Every source file starts with the copyright header, and `tests/test_license_headers.py` fails if a file is missing it.
Every application shows these notices under **Help ▸ About**:

* the client, Network Messages, the Welcome HTML editor, the Feed editor, the Theme Builder and the SubSpace Server
  window;
* the installer, through its **About…** button;
* the terminal Theme Builder, by pressing `A`.

On macOS, Qt moves the client's and the editors' About item into the application menu (for example **SubSpace ▸ About
SubSpace**) rather than the Help menu.

At startup, the client prints its name, version, copyright, attribution and license to its log (the **Application Log**
panel). The Theme Builder, the SubSpace Server menu-bar app and the installer write the same lines to their logs.

The text all comes from `utils/legal_notice.py`.
