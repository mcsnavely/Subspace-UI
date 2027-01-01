# Live Multi-Client Testing

Live tests start a **real SubSpace-Server jar** and several **real SubSpace UI windows**,
each in its own process, against a throwaway database. The tests then drive the UIs the way
a user would (clicking buttons, filling dialogs, reading labels) and check the results in the
UIs, the server's responses and the database.

They are opt-in. Without `--live`, everything under `tests/live/` is skipped, so the normal
unit-test run is unaffected.

Every supported workflow in the [user guide](USER_GUIDE.md) needs a live end-to-end
scenario. When adding or changing a workflow, update its test and the inventory below
in the same change. Drive the visible UI, assert the result shown to the user, and check
server state or another client when the behavior crosses that boundary. For a tool that
does not communicate with the server, exercise its real UI and observable local effects
without starting an irrelevant server. Document any remaining gaps explicitly.

* [Quick start](#quick-start)
* [Architecture](#architecture)
* [Test lifecycle](#test-lifecycle)
* [Client worker startup and command loop](#client-worker-startup-and-command-loop)
* [Configuration: live clients vs. application.properties](#configuration-live-clients-vs-applicationproperties)
* [Database seeding](#database-seeding)
* [Example scenario: forcing users offline](#example-scenario-forcing-users-offline)
* [Waiting and timeouts](#waiting-and-timeouts)
* [Artifacts and debugging failures](#artifacts-and-debugging-failures)
* [Test inventory](#test-inventory)
* [Writing a new live test](#writing-a-new-live-test)

---

## Quick start

GitHub Actions runs the whole live suite on Ubuntu and macOS for every push and pull request; see
"Continuous integration" in the [README](README.md). Each platform uses four isolated CI shards; the
`--ci-shard INDEX/COUNT` option can also select a deterministic shard locally.

Prerequisites: Java 19+, the UI virtualenv (`.venv`), and a checkout of SubSpace-Server.

```bash
# Run regular and live tests together, without skipping the live suite
QT_QPA_PLATFORM=offscreen venv/bin/python -m pytest tests/ --live \
  --live-server-project ~/IdeaProjects/SubSpace-Server -q

# Build the server jar first, then run every live test
QT_QPA_PLATFORM=offscreen ./.venv/bin/python -m pytest tests/live --live \
  --live-server-project /path/to/SubSpace-Server --live-build -v -s

# Reuse the newest jar already in build/libs and run one file
QT_QPA_PLATFORM=offscreen ./.venv/bin/python -m pytest tests/live/test_force_offline.py --live \
  --live-server-project /path/to/SubSpace-Server -q -s

# Exercise Admin > System image removal and replacement against the real server
QT_QPA_PLATFORM=offscreen ./.venv/bin/python -m pytest tests/live/test_system_images.py --live \
  --live-server-project /path/to/SubSpace-Server -q -s

# Run cross-server searches, including repeated searches with separate and shared UI/peer logins
QT_QPA_PLATFORM=offscreen ./.venv/bin/python -m pytest tests/live/test_six_degrees_search.py --live \
  --live-server-project /path/to/SubSpace-Server -q -s

# Load every seed row unchanged, start the server, and log in as the bundled admin
QT_QPA_PLATFORM=offscreen ./.venv/bin/python -m pytest tests/live/test_seed_startup.py --live \
  --live-server-project /path/to/SubSpace-Server --live-build -q -s
```

| Option | Effect |
|---|---|
| `--live` | Enables the live tests (they are skipped otherwise). |
| `--live-server-project PATH` | SubSpace-Server Gradle project. The newest non-`-plain` jar in `build/libs` is used. |
| `--live-server-jar PATH` | Use this exact executable jar instead of searching the project. |
| `--live-build` | Run `./gradlew bootJar` before testing (requires `--live-server-project`). |
| `--live-visible` | Show the Qt windows so you can watch. By default they render offscreen. |
| `--live-no-encryption` | Run the server and clients with plaintext transport (encryption is on by default). |

`-s` lets you see the line that prints each test's working directory (logs, screenshots and
database).

---

## Architecture

```mermaid
flowchart LR
    subgraph PY["pytest process"]
        T["test_*.py<br/>(scenario)"]
        F["live_cluster fixture<br/>tests/live/conftest.py"]
        H["harness.py<br/>LiveServer / LiveClient"]
        T --> F --> H
    end

    subgraph SRV["Java process"]
        S["SubSpace-Server jar<br/>(random free port)"]
    end

    subgraph C1["client-1 process (spawn)"]
        W1["ui_worker.run_client<br/>UiDriver + real Qt UI<br/>(Live.1)"]
    end
    subgraph C2["client-2 process (spawn)"]
        W2["ui_worker.run_client<br/>UiDriver + real Qt UI<br/>(Live.2)"]
    end
    subgraph C3["client-3 process (spawn)"]
        W3["ui_worker.run_client<br/>UiDriver + real Qt UI<br/>(Live.3)"]
    end

    DB[("tmp/subspace_db.sqlite<br/>(disposable)")]

    H -- "subprocess: java -jar<br/>SPRING_APPLICATION_JSON" --> S
    H <-- "multiprocessing Pipe<br/>{action, ...} / {ok, result|error}" --> W1
    H <-- "Pipe" --> W2
    H <-- "Pipe" --> W3
    W1 <-- "SubSpace protocol (TCP,<br/>encrypted by default)" --> S
    W2 <-- "TCP" --> S
    W3 <-- "TCP" --> S
    S --- DB
    H -. "seed before start /<br/>inspect during test" .-> DB
```

Three channels are involved:

1. **Server control.** `LiveServer` starts `java -jar <server.jar>` with
   `SPRING_APPLICATION_JSON`. This points the datasource at the temp database and sets the
   port, encryption and log level. It then waits until the port accepts connections.
2. **Test → UI control.** Each `LiveClient` is a separate `multiprocessing` *spawn* process
   (Qt needs its own process and main thread) connected by a `Pipe`. The test sends
   `{"action": ..., **params}` and receives `{"ok": True, "result": ...}` or
   `{"ok": False, "error": traceback}`.
3. **UI → server.** The real application stack (`ApplicationContext`, controllers,
   `NetworkService`) talks to the server exactly as it does in production.

Tests can also open the temporary SQLite file directly to seed data or check stored state,
for example whether a user is banned.

| File | Responsibility |
|---|---|
| [tests/conftest.py](tests/conftest.py) | Live command-line options, registered before collection so `pytest tests/ --live` works as well as running only `tests/live/`. |
| [tests/live/conftest.py](tests/live/conftest.py) | Skip-unless-`--live`, the `live_cluster` fixture and the overridable `live_database_seed` / `live_message_poll_interval` fixtures. |
| [tests/live/harness.py](tests/live/harness.py) | `discover_server_jar`, `server_build_version`, `seed_database`, `LiveServer`, `LiveClient` (optional `ui_version` override for compatibility tests). |
| [tests/live/ui_worker.py](tests/live/ui_worker.py) | `run_client` (child-process entry point) and `UiDriver`, which turns commands into real widget interactions. |
| `tests/live/test_*.py` | Scenarios. |

---

## Test lifecycle

What `live_cluster` does for each test:

```mermaid
sequenceDiagram
    autonumber
    participant P as pytest
    participant F as live_cluster
    participant G as Gradle (optional)
    participant D as tmp_path DB
    participant S as LiveServer (java)
    participant C as LiveClient ×3
    participant T as test body

    P->>F: request fixture
    opt --live-build
        F->>G: ./gradlew bootJar
    end
    F->>F: choose jar (--live-server-jar or newest in build/libs)
    F->>D: seed_database(jar): run init_db_create/load.sql from the jar,<br/>replace users with Live.1..Live.3 (random passwords)
    F->>D: live_database_seed(db, users) (per-test hook)
    F->>S: start() on a free port, wait for TCP accept
    loop for each user (all launched before any is awaited)
        F->>C: spawn ui_worker.run_client(config)
    end
    F->>C: ready() for each client
    C-->>F: {user_id, connected: true, pid}
    F->>F: assert all connected, unique pids, ids match seed order
    F->>T: yield LiveCluster(clients, users, server, directory)
    T->>C: command(action, ...) ... (scenario)
    T-->>F: test finishes (pass or fail)
    F->>C: screenshot (each live client) → dashboard.png
    F->>C: close(): "shutdown" → join → terminate → kill
    F->>S: close(): terminate → kill, close server.log
    F->>F: assert every client and the server exited
```

Notes:

* **All clients are spawned before any login is awaited**, so the logins happen at the same
  time, the way they would with real users.
* Cleanup uses an `ExitStack`, so the server and every client are stopped even when setup
  or the test fails. A client that already exited (for example after a rejected logon) is
  handled.
* Each test gets a **fresh** `tmp_path`, database, server and clients. Tests do not share
  state.

---

## Client worker startup and command loop

`ui_worker.run_client` runs inside each spawned process:

```mermaid
flowchart TD
    A([spawned process]) --> B["redirect stdout/stderr → client.log<br/>QT_QPA_PLATFORM=offscreen unless --live-visible"]
    B --> C["QSettings → client-N/settings (isolated)<br/>QApplication, AppConfig(**config), color scheme"]
    C --> D["ApplicationContext + UiMainWindow.start()"]
    D --> E{"window visible and<br/>local session connected?"}
    E -- no --> X["send {ok: false, error}<br/>(e.g. 'User is banned')"] --> Z
    E -- yes --> F["wait for Client window;<br/>assert System Browser is the default tab"]
    F --> G["send ready {user_id, connected, pid}"]
    G --> H["QTimer every 25 ms: dispatch()"]
    H --> I{"pipe has a request?"}
    I -- no --> H
    I -- yes --> J["UiDriver.execute(request)<br/>(runs on the Qt main thread)"]
    J --> K{"raised?"}
    K -- no --> L["send {ok: true, result}"] --> H
    K -- yes --> M["print traceback, save failure.png,<br/>send {ok: false, error}"] --> H
    J -- "action = shutdown" --> N["app.quit()"] --> Z
    Z(["wait for startup worker, context.close(),<br/>close pipe, exit"])
```

Commands run on the Qt main thread between event-loop iterations. A driver method can click
a widget and then `wait(...)` with `QTest.qWait`, which keeps Qt processing events while the
UI talks to the server.

### Command groups handled by `UiDriver.execute`

| Group | Actions | What it exercises |
|---|---|---|
| Lifecycle | `shutdown`, `screenshot` | Quit cleanly and save `dashboard.png`. |
| Unified window | `unified_window`, `minimize_to_ribbon`, `avatar`, `network_messages` | Status popover and log toggle, minimize to the movable stats ribbon and restore; set and remove the user's own avatar through Settings ▸ Profile; filter, match, decode, and export an actual server exchange. |
| System status | `status`, `system_statistics`, `server_version` | Main window counts and database statistics from `GET_SYSTEM_STATUS`; the read-only server version verified before logon. |
| Chat | `create_room`, `invite`, `join_room`, `leave_room`, `open_room`, `hide_chat`, `send`, `messages`, `cached_messages`, `no_polling`, `member_selection_after_refresh`, `scroll_chat`, `visible_read_position`, `chat_scroll_bounds`, `scroll_into_chat_message`, `chat_scroll_position`, `chat_message_styles` | Pushed chat delivery, room membership and selection, saved scrollback, scroll boundaries, position held inside an extra-long bubble across refreshes, rendered incoming and outgoing bubbles, read state, no polling. |
| Chat deletion | `delete_selected_room`, `room_deleted`, `compact_database` | Post-commit deletion updates for room participants and administrators, including maintenance compaction. |
| Guest access | `guest_access_request` | Successful submission hides navigation for the current connection and reconnecting restores it. |
| Access decisions | `accepted_user_role`, `review_registration` | An unset role blocks approval; a configured role allows approval; rejection removes the request without creating an account. |
| Remote connections | `remote_connection_setup`, `remote_connection_attempt`, `remote_connection_lost`, `remote_connection_disconnect` | Duplicate authenticated logons are rejected; Connect returns after rejection, disconnect, or loss. |
| Chat invitations | `invitation`, `join_invitation`, `ignore_invitation` | Notification-driven join or ignore. |
| Super-admin chat joins | `admin_open_room`, `join_selected_room`, `join_room_rejected` | Read-only access before joining, joining without an invitation or at capacity, and visible rejection for invalid rooms or ordinary users without access. |
| Chat room deletion | `room_delete_enabled`, `delete_selected_room` | Super-admin deletion without joining, confirmation cancellation, ordinary-user restrictions, and room/message/membership cleanup without affecting other rooms. |
| User notifications | `notification_*` | Compose, send, reply, mark read or unread, delete. |
| Addressed-message polling | `addressed_*` | The configurable poll, its alerts, and stopping while offline. |
| Message board | `board_*` | Unread bolding of messages, threads and topics, the From/To header lines, and waiting for pushed topic/message changes (`board_live`) without requesting a refresh. |
| User administration | `user_list`, `observe_user_list`, `user_list_disable_push`, `user_list_disable_poll`, `force_offline`, `force_offline_available`, `force_offline_enabled`, `connection_state` | Client → List All Users, observing push and polling updates separately without reopening the view, Force Offline… (with optional ban), protected selections, and the dashboard's connection state. |
| Six-degrees search | `six_degrees_search` | Search tab query, the rendered result rows (system address, system name and match), and the raw `FIND_USER` response payloads (`matchingIps`, per-match `matches`) and elapsed time. |

Live inter-server meshes use a distinct account for each simultaneous peer connection.
Sharing the UI login with a peer is rejected by the server's one-connection-per-user rule.

Most actions take an `expected` value and wait until the UI shows it, so the test does not
race the network.

Restart scenarios can construct a new `LiveClient` with the closed client's directory.
This reuses its chat bookmark settings and appends to `client.log`, preserving the
pre-restart log. Chat settings explicitly honor the harness's INI format and per-client
settings path, including on macOS.

---

## Configuration: live clients vs. application.properties

**Live clients never read `application.properties`.** The fixture
builds an `AppConfig` for each client directly. Your local connection details, credentials,
refresh intervals and color scheme are not used, and the server you normally connect to
(e.g. `127.0.0.1:1776`) is never contacted.

| `application.properties` | `AppConfig` field | Value in live tests |
|---|---|---|
| `[connection] host` | `host` | `127.0.0.1` |
| `[connection] port` | `port` | The `LiveServer`'s random free port |
| `[connection] use_encryption` | `use_encryption` | `true`, or `false` with `--live-no-encryption` |
| `[connection] user_id` / `user_name` / `password` | `user_id` / `user_name` / `password` | Seeded `Live N` user with a random password |
| `[system_status] refresh_interval_seconds` | `system_status_refresh_interval_seconds` | `1` (detects disconnects and count changes quickly) |
| `[messaging] poll_interval_seconds` | `message_poll_interval_seconds` | `300` by default; override the `live_message_poll_interval` fixture (e.g. `1`) |
| `[appearance] color_scheme` | `color_scheme` | `light` |

Server-side settings go through `SPRING_APPLICATION_JSON`: `spring.datasource.url` (temp
SQLite), `server.port`, `useEncryption` and `logging.level.root=info`. Your server's own
database is never touched.

---

## Database seeding

```mermaid
flowchart LR
    J["server jar<br/>BOOT-INF/classes/script/<br/>init_db_create.sql<br/>init_db_load.sql"] --> A["create schema<br/>+ default data"]
    A --> B["find the single<br/>superAdmin role"]
    B --> C["delete bundled users"]
    C --> D["insert Live.1..Live.3<br/>(hashed random passwords,<br/>super-admin role)"]
    D --> E["live_database_seed hook<br/>(per test file)"]
    E --> F[("subspace_db.sqlite")]
```

* The schema and seed data come **from the jar under test**, so the database always matches
  that server version.
* `test_seed_startup.py` deliberately bypasses disposable-user seeding. It invokes the
  real `--create-db --load-db` commands, verifies every seeded table against the bundled
  scripts, and starts the server without replacing any seed records. The unchanged
  bundled administrator logs in through the UI and performs admin-only maintenance.
  Separate cases cover encrypted and plaintext transport, independent of
  `--live-no-encryption`.
* `seed_database` refuses to overwrite an existing database.
* User Property names are `Live.1`..`Live.3` (what the user list shows). The UI's
  `user_name` is `Live 1`..`Live 3`.
* A test file can override `live_database_seed` to add topics, threads, messages or roles,
  or to change role assignments. For example, `test_force_offline.py` adds a non-super-admin
  `live-member` role for ordinary clients. Rows are stored the way the server stores them
  (base64-encoded JSON for Property values).
* The ordinary-member chat scenarios explicitly grant `ChatRooms` access to
  `GET_CHAT_CAPABILITIES`, `GET_MESSAGES_AFTER_ID`, and `MARK_ROOM_READ`
  in their disposable database. Those actions have no ordinary-role mapping in the
  server's default seed; production authorization is not changed by the test setup.
  `KICK_ROOM_MEMBER` uses the server's `ChatRooms` mapping; the kick-permissions test
  removes that mapping before startup to exercise its migration.
* Denied Client actions are tested through their visibility: a user without file access
  cannot open Files, and a non-super-admin cannot see Force Offline even after selecting
  an online user. File protocol tests separately verify server-side permission denials.

---

## Example scenario: forcing users offline

`test_forced_offline_with_ban_blocks_logon_and_self_force_is_rejected`, simplified:

```mermaid
sequenceDiagram
    autonumber
    participant T as test
    participant A as client-1 (Live.1, admin)
    participant B as client-2 / client-3
    participant S as server
    participant D as DB

    T->>A: force_offline_enabled(usernames=[Live.1])
    A-->>T: false (cannot force self offline)

    T->>A: force_offline([Live.2, Live.3], ban=True)
    Note over A: select rows → Force Offline… → tick ban → OK
    A->>S: DISCONNECT_USERS [Live.2, Live.3], ban
    S->>D: mark both users banned
    S--xB: close their TCP connections
    S-->>A: OK → reload list
    A-->>T: "Forced 2 user(s) offline, banned 2 - 3 users"

    T->>B: connection_state(connected=False)
    Note over B: next 1 s status refresh fails →<br/>"Phase: not connected", panels disabled
    B-->>T: disconnected state
    T->>D: banned flags set? (direct SQLite read)

    T->>T: relaunch Live.2 as a new LiveClient
    T-->>S: LOGON
    S-->>T: BAD_REQUEST "User is banned"
    Note over T: ready() raises RuntimeError("…User is banned")
```

This pattern recurs in other scenarios:

* **Act through the UI**, then **assert in three places**: the acting client's UI, the other
  clients' UIs (via `status`, `user_list`, `connection_state`) and the database.
* **Relaunch** a user by creating a new `LiveClient` with the same user and server port in
  a new directory (e.g. `client-2-banned`). Use this to test reconnecting, offline delivery
  and logon rejection.

---

## Waiting and timeouts

| Where | Timeout | Behavior |
|---|---|---|
| `LiveServer.start` | 60 s | Polls the port every 100 ms. Fails if the JVM exits or the port never opens. |
| `LiveClient.receive` | 40 s (default) | Waits for a reply on the pipe. A timeout points to `client.log`. Commands with longer worker deadlines can set `response_timeout`. |
| `UiDriver.wait` | 20 s (default) | Polls a condition every 25 ms with `QTest.qWait` so Qt keeps running. The error includes the dashboard status-bar text. |
| `LiveClient.close` / `stop_process` | 10 s per step | Graceful `shutdown`, then terminate, then kill. |

Tests wait for an **expected state**. They never sleep for a fixed time.

---

## Artifacts and debugging failures

Each test prints its directory (when run with `-s`):

```text
<tmp_path>/
├── subspace_db.sqlite      # disposable database after the run
├── server.log              # full server output (requests, authorization decisions, errors)
├── client-1/
│   ├── client.log          # UI stdout/stderr and worker tracebacks
│   ├── dashboard.png       # screenshot taken at teardown (or by the "screenshot" action)
│   ├── failure.png         # screenshot from the moment a command raised
│   └── settings/           # isolated QSettings
├── client-2/ ...
├── client-3/ ...
└── client-2-banned/ ...    # extra directories created by relaunches
```

```mermaid
flowchart TD
    F["live test failed"] --> Q{"error type"}
    Q -- "TimeoutError: UI client did not respond" --> L1["client-N/client.log<br/>(crash or hang in the worker)"]
    Q -- "RuntimeError with traceback" --> L2["traceback → failing driver step;<br/>client-N/failure.png"]
    Q -- "Timed out waiting for ...; dashboard: ..." --> L3["status-bar text in the message;<br/>server.log for the request/response"]
    Q -- "Server exited / did not listen" --> L4["server.log (port, jar, Java version)"]
    L3 --> L5["server.log: grep the targetAction,<br/>e.g. 'AuthorizationService … evaluated role'"]
```

Tips:

* Rerun with `--live-visible` to watch the windows.
* `server.log` records authorization decisions (`evaluated role … field … -> true/false`),
  which explains `NOT_AUTHORIZED` responses.
* Server error text usually arrives base64-encoded in `payload`. The UI decodes it with
  `utils.utilities.decode_error_text`, so expect plain text in status messages.

---

## Test inventory

Coverage is tracked by workflow, not by whether a control was clicked incidentally.
SMTP delivery to an external inbox is not exercised. The menu-bar app's login and logout are
replayed in the user's real `gui/<uid>` launchd domain: login bootstraps the server and **Open at
Login** agents exactly as launchd does at login, and logout boots them out, which sends the same
SIGTERM and applies the same `ExitTimeOut` as a real logout. Idle-sleep prevention is verified through
the `caffeinate` assertion in `pmset -g assertions`. A real logout and login, a real sleep and wake, and
the "Background Items Added" notice can't be automated; check them manually:

1. Turn on **Start Server at Login** and **Open at Login**, then confirm that **System Settings ▸ General
   ▸ Login Items** lists both items as allowed (`sfltool dumpbtm` shows them as `enabled, allowed`).
2. Log out and back in. The server's `server.log` should show `Stopping the server (SIGTERM).` and
   `Server stopped.` at the logout time, followed by a new `Starting …` line at login. The menu-bar
   icon should reappear, and `manager.log` should show `SubSpace Server menu-bar app started.`.
3. While the server runs, `pmset -g assertions` should list `PreventUserIdleSystemSleep` from
   `caffeinate` on behalf of the Java process. Choose **Apple menu ▸ Sleep**, wake the Mac, and
   confirm that the status returns to **Running** with the same PID and that a client can connect.

| File | Scenarios |
|---|---|
| `test_system_graffiti.py` | Installs both the checked-in distribution ZIP and a fresh build through Admin > Plug-ins, then exercises the wall, search, permissions, and persistence across restarts. |
| `test_popup_placement.py` | Moves the dashboard to two places and opens Client > Messaging > New Topic each time, checking the dialog opens centered on the dashboard rather than on the Client window. |
| `test_plugins.py` | Exercises installation, activation, Super Admin-only client controls, and Admin removal of both modules (the default), server only, and client only. Verifies that unselected code and data remain and that replacement preserves an existing server copy. |
| `test_unified_window.py` | Opens the Status & Notifications window and toggles the log, minimizes to the movable stats ribbon and restores (live counts match a second client's view), verifies that Aurora, Cyberpunk, and Tokyo Night render in the connected unified window, checks that the default `system` theme uses the native style and that the window's accents follow a simulated OS switch between Light and Dark, switches between the Network Messages tabs while inspecting a real request/response exchange, opens **Help ▸ About**, and has one user set then remove their own avatar in **Settings ▸ Profile** while a second client reads it from the server database. |
| `test_compact_pages.py` | The System, Role Authorization, Properties, Plug-ins, Users, User Roles, Files, Welcome and Messaging pages shrink without clipping controls or scrolling the whole page. |
| `test_responsive_buttons.py` | Resizes the Files page and the tab bar narrow, wide and narrow again: every visible button group wraps onto more rows when narrow, rejoins when wide, and returns to the same layout. |
| `test_server_manager.py` | macOS only. Drives the SubSpace Server menu-bar app (menu and window) against real servers run by launchd, with an isolated settings folder and LaunchAgents folder. For an installed server: adds it, saves every installer-equivalent setting with the SMTP password masked, starts it in the background, logs in from a client, replaces `server.jar` while it runs, toggles **Keep Mac Awake** from the menu and the window (checking the `caffeinate` idle-sleep assertion), restarts, enables **Start Server at Login** and **Open at Login**, replays logout and login, quits and relaunches the app with the server still running, reads both log views, stops, creates and renames a role, creates, edits and deletes a user, and removes the server from the list without deleting its files. Also checks that a port owned by another process shows **Port in use**, that a server that fails during startup (missing SMTP host) is stopped and reported with a notification, that logging in launches both the server and the menu-bar app from their LaunchAgents while logging out stops Java and its supervisor with SIGTERM before launchd's exit timeout, releases the idle-sleep assertion and keeps both login items, and that a development build can be configured, create and seed its database, gain a super-admin user, start and accept a client login. Checks that the app's property list matches the server project's `tools/server_properties.py`. Requires `--live-server-project`. |
| `test_remote_systems.py` | Exercises remote-system hostname and port persistence across restart and deletion through the UI, including selection after deletion and removing the final entry. The remote connection lifecycle also exercises a live `localhost` entry. |
| `test_unique_remote_connections.py` | Rejects duplicate logins and checks that the Connect button returns after a remote disconnect or connection loss. |
| `test_available_services.py` | Exact authorized action lists for seeded super-admin, normal, and trial roles, including recovery of incomplete legacy catalogs at startup; Client-only navigation/action visibility; creates, edits, and deletes a Role Authorization mapping through the UI and verifies the effect on already-connected clients. |
| `test_seed_startup.py` | Real database commands load every seed row unchanged; the server starts, and the bundled admin logs in through the UI, retrieves system statistics, and performs admin-only maintenance over encrypted and plaintext connections. |
| `test_server_runtime_home.py` | Starts the server from an unrelated working directory, both as an installed `server.jar` with `installation.json` and with an explicit `--subspace.home`; a client logs in and the reported database path, the absent stray database and the `plugins` folder confirm the server uses its runtime home. |
| `test_multi_client_chat.py` | Super-admin joins without invitations and at capacity, and deletes other owners' rooms without joining; room creators and super-admins can kick ordinary users, while other members cannot and super-admins are protected; verifies kick migration, invitation revocation and UI/server authorization. A member can leave without removing the owner's room. On a database without the pushed-chat permission mappings, the server's startup migration lets an ordinary member's read position advance with no authorization refusals. Three users exchange pushed chat without polling; member selection and scrollback survive refresh and restart, and the same messages render in tinted bubbles on opposite sides in the sender's and receiver's windows. Scrolling inside an extra-long message stays stable when another message arrives. |
| `test_chat_invitation_notifications.py` | Online invitation join or ignore through notifications; offline invitation delivered on login. |
| `test_message_board_reads.py` | Renders the initial topic list and verifies bold unread messages, threads and topics are tracked per user and survive a reconnect. |
| `test_message_board_live_updates.py` | Pushed topic creation, rename, and removal; only the addressed recipient receives the saved **New Message** notification. Exercises composing, replying, and editing, then opens the posts on a peer and checks the post counts, reader position, author initial, recipient defaults, and persistence in the same thread. |
| `test_message_removal.py` | UI-driven private and public message removal by recipients and super-admins, with stored message/recipient checks and visible rejection for ordinary users. |
| `test_message_headers.py` | From and To lines in the Messages tab for single, multiple and "Everyone" recipients. |
| `test_addressed_message_notifications.py` | Configurable addressed-message poll (1 s), alerts only when the count increases, stops while offline. |
| `test_user_notifications.py` | User-to-user notifications to online and offline users, replies, read, unread and delete, recipient isolation. Automatic delivery allows up to two server watcher cycles without substituting a manual refresh. |
| `test_notification_push.py` | The server pushes a notification list only to the recipient and only when it is non-empty; after deletion and an explicit empty-list refresh, no further pushes reach the recipient, sender or an unrelated user. |
| `test_system_images.py` | Admin checkbox removal of banner, avatar, or both; stable property IDs, second-client refresh, and drag-and-drop replacement. Exercises Welcome template placeholders and the visual HTML editor: cancel, drop elements from the alphabetical palette and a local image, resize and reorder, edit inline properties and source, preview, and apply locally. Drops an anchor and edits its content, URL, target, and relationship in Design. Also opens an existing table-based page, expands and collapses independent branches with chevrons, verifies a placeholder image thumbnail, edits a nested heading, inserts a list from the palette, and checks that the surrounding HTML is preserved. Confirms Submit persists the exact HTML and a second client renders it and dispatches links to the default browser. |
| `test_role_permissions.py` | Saved normal/trial roles and authorization mappings load from the server seed into the admin UI; legacy roles receive false defaults; borderless permission controls fit; role creation persists the permissions, including **Post to Feed**. |
| `test_welcome_feed.py` | A superadmin creates a sequenced Welcome Feed, closes and reopens **Edit card**, then changes the card color. Checks centered dialogs and recent color presets. On macOS, use `QT_QPA_PLATFORM=cocoa` and `--live-visible` to exercise native modal behavior. A separate role posts, edits, and removes comments and changes and clears a comment reaction. The superadmin reacts in the card editor; a read-only user sees totals but no write controls. Checks the Feed editor offers **Help ▸ About**. Verifies independent card and comment votes, persisted authors, correct bylines in the feed and editor, and the fallback for older posts without author IDs. |
| `test_accepted_user_role.py` | Guest submission automatically notifies superadmins with non-default IDs and does not send the request to a regular user with the former hard-coded ID. Covers visible submission errors when no reviewer is available, blocked approval before configuration, admin role selection, successful approval and persisted user role. Rejection removes the decision notification without creating an account. |
| `test_admin_property_groups.py` | Create, edit, and delete Admin Properties and User Roles, and edit existing plug-in metadata without manual Add or Delete buttons. Uses seeded and shifted legacy group IDs and verifies stored values and stable IDs. |
| `test_guest_access.py` | A guest connection shows only **Disconnect**, **Welcome** and **Request Access**; submitting the access form is accepted, and reconnecting restores **Request Access**. |
| `test_duplicate_user_names.py` | Submitting **Request Access** with an existing user's name shows an "already exists" error and keeps the form and its values; correcting the name submits successfully. The database rejects inserting or renaming a user to a duplicate (case-insensitive) name. |
| `test_administrator_tab_name.py` | The System Browser's administrator tab is labelled `Administrator: <system name>`, using the system name from Admin > System. |
| `test_admin_users.py` | Create, edit, and delete users through Admin with seeded and shifted legacy property-group IDs; escaped names, assigned roles, password hashes, stable user IDs, and deletion verified in the database and a peer's user list. |
| `test_system_status_statistics.py` | Total users, messages and chat rooms, database size and path in the main window. |
| `test_database_compact.py` | **Compact Database** deletes stale rooms and their dependent rows while keeping active rooms, is denied to a non-super-admin, and records the last run; cancelling changes nothing, and a database failure rolls back every related row and keeps the last successful timestamp. |
| `test_server_version.py` | Every client shows the server build version from the jar's `build-info.properties` in Main / System Status; a client launched with an incompatible `UI_VERSION` (`LiveClient(..., ui_version=...)`) is refused before logon with both versions named, and the server log shows the version request but no logon. Needs a jar built from server 0.40.0-SNAPSHOT or newer (`--live-build`). |
| `test_force_offline.py` | Force one user offline, reject banned logons including after restart, disable self and super-admin selections (including mixed selections), and refuse non-super-admins; observe status changes with and without push and connection history through disconnect, reconnect, a stale admin edit, and server restart. |
| `test_six_degrees_search.py` | Three servers in a full mesh with both hostname and numeric address-book entries, plus remote logins for per-peer accounts that have only the normal role. Each server is seeded with similarly named users. A normal-role client on Alpha searches the Search tab and receives every matching user from all servers exactly once, each attributed to its home system, before the search timeout. The test checks that each server forwards once per peer (systems already on a search's path recognise their own search-path id and answer at once), and that no server log contains ISC socket, authorization, request-matching or remote-failure errors. A second test mimics servers installed on separate machines with default settings: three servers all named `Electric Gypsy` with the same `subspace.system.address`, peers and the client connecting over this machine's LAN address (falling back to `127.0.0.1` without a network), an address-book entry pointing back at the server's own address, and the same user on two servers. The search must return every match, including both copies of the shared user (distinguished by `systemId`), forward to each peer's LAN address, and skip the self entry. |
| `test_files.py` | Server scans and editable previews; client binary/empty-file chunked uploads/downloads; three-client concurrent uploads, concurrent downloads, and mixed transfers with deterministic overlap and cross-client isolation; role enforcement and Super Admin bypass with individual file flags disabled; checksums, invalid offsets and paths; admin publication/deletion and conflicts; restart persistence; repeatable migrations. |

Concurrent-search coverage in `test_six_degrees_search.py` starts two normal clients before any peer has logged
on, then checks both searches return all results without sending duplicate logons. Repeated-search coverage
runs five searches on the same connection, with both separate peer accounts and peers sharing the UI account
on the searched server. It checks changed queries,
an empty result, and identical repeated queries, including the rendered rows, exact response matches and
completion before the search timeout. This catches replies being misrouted after a peer login replaces the
cached account address.

**Help ▸ About** runs live in the dashboard, Network Messages and Feed editor scenarios. The other About
entry points are covered by focused unit tests because they are separate applications without a live
client session:

* the installer's **About…** button (`tests/installer/test_wizard.py`);
* the SubSpace Server menu-bar item and window menu (`tests/server_manager/test_ui.py`);
* the Theme Builder window and terminal `A` overlay (`tests/theme_builder/`);
* the Welcome HTML editor (`tests/view/test_welcome_html_layout.py`).

The shared dialog itself is tested in `tests/test_about_dialog.py`.

File statistics coverage verifies published-file totals, today's completed upload/download
counts (including review downloads), excluded cancellations/prior dates, dashboard
rendering, and persistence across server restart.

System property live tests save and reload every editable text field, verify the
stored database values and another client's refreshed form, and repeat the flow
with shifted legacy property-group IDs. Image removal/replacement tests verify
that these saves preserve unchanged images.

Plugin live tests also verify available-services discovery: pending installs are
absent, active plugin actions require a plugin grant for non-admins, plugin management
remains admin-only, and uninstalled actions disappear. The permission scenario disables
every individual permission flag and plugin grant on the super-admin role, verifies
plugin installation and execution still work, and confirms undeclared actions reach
normal component validation for admins while remaining unauthorized for non-admins.

The installer builder publishes the executable and release ZIP directly into
`dist`, replacing matching artifacts on rebuild. `tests/installer/test_build.py`
checks the output location, replacement contents, and preservation of the
previous release when staging fails. For a live packaging check, rerun the
[installer build command](installer/README.md#build-and-package-automatically)
with the artifacts already present, then run the rebuilt executable with
`--verify-bundle`.

`test_installer.py` drives a wizard upgrade of an older database layout while the
old server runs under launchd (the upgrade is refused), then again after it stops.
The second upgrade relies on the settings the wizard loads from the existing
installation (administrator, password and every server setting), changing only the
name and password. It verifies preserved data, backup and the client's chosen theme, and the hand-off to the menu-bar app: the
upgraded installation is registered, set to start at login, started in the background,
and the app is opened on **Finish**. It then logs in and uses the upgraded server through the UI.
It also checks that a real installation contains the
`SubSpace-theme-builder` executable, the `SubSpace Server.app` bundle and the writable
`color_scheme/` folder. The
theme builder never talks to the server, so its PyQt workflow is covered outside
the live harness by `tests/theme_builder/test_end_to_end.py`, which creates,
edits, saves and activates a theme in a temporary workspace.

---

## Writing a new live test

```mermaid
flowchart LR
    A["Need data?<br/>override live_database_seed"] --> B["Need a UI step?<br/>add an action to UiDriver.execute"]
    B --> C["Write test_*.py using<br/>live_cluster.clients / users"]
    C --> D["Assert in the UI (expected=…),<br/>on other clients and in the DB"]
    D --> E["Run with --live -s;<br/>inspect artifacts"]
```

1. **Seed data** (optional): override `live_database_seed` in the test module, or
   `live_message_poll_interval` if your scenario depends on the poll.
2. **Add driver actions** in [tests/live/ui_worker.py](tests/live/ui_worker.py):
   * Interact through widgets (`self.click(button)`, select rows, fill fields), not by
     calling controllers directly. The goal is to test what a user does.
   * Pass an `expected` value and `self.wait(...)` until the UI shows it. Return plain,
     picklable data.
   * For modal dialogs, schedule the dialog interaction with `QTimer.singleShot` before
     clicking the button that opens it.
3. **Write the scenario** with `live_cluster.clients` (in seed order `Live.1..Live.3`),
   `live_cluster.users` (`user_id`, `user_name`, `password`), `live_cluster.server.port`
   and `live_cluster.directory`.
4. **Run it** with `--live -s` and check the screenshots and logs. Keep each test
   independent; the cluster is rebuilt for every test.
