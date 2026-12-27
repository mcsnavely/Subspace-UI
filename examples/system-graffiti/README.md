# System Graffiti

A shared, server-persisted wall of user-submitted site URLs, names, numeric IPv4
or IPv6 addresses, ports, and descriptions. Every action is mapped to
`connectRemotely`; plugin access is controlled by the role's **All Plug-ins** or
**Accessible Plug-ins** setting, not separate `postMessages` or `viewMessages`
permissions. The server enforces that plugin grant for every action.
Entries are shared, newest first. Search is a case-insensitive literal substring
across site, name, IP, port, and description. Empty search lists everything.

The contained Qt client renders actual ANSI SGR colors and centered text inside
red ANSI ASCII bricks. The wall reflows when resized; internal scrolling keeps
all sites accessible. Add Site opens one edit screen, retains inputs after
errors, and updates the wall only after the server confirms saving.
After a successful save, the edit screen clears for the next site.
Sites are displayed as text, not fetched or automatically opened.

## Build

From the backend project (`~/IdeaProjects/SubSpace-Server`):

```sh
./gradlew systemGraffitiPluginJar
```

From the UI project:

```sh
.venv/bin/python -m examples.system-graffiti.build \
  --jar ~/IdeaProjects/SubSpace-Server/build/plugin-fixtures/system-graffiti-plugin.jar
```

Output: `dist/system-graffiti-2.0.0.zip` in this example directory. The build
bundles the existing reusable ANSI terminal from the Zork example alongside
the graffiti client; users do not need Zork installed. No external code or
dependencies are downloaded.
Build/install instructions are included in the ZIP as `client/README.md`.
When changing the plugin, replace the checked-in ZIP in `dist/` with a fresh
build. The tests validate that the distributed manifest matches the source
and exercise installation of both the checked-in and freshly built ZIPs.

Install using **Admin > Plug-ins > Install Server + Client**, then restart the
server and client. Other people install the same ZIP with **Install Client
Module**, restart, and explicitly select **System Graffiti**.
Data lives in the server's private plugin data directory as `graffiti.sqlite`;
normal server/client updates preserve it. Confirmed uninstall deletes it.

## Actions and validation

- `ADD`: `{"site":"https://example.com","name":"Example","ip":"192.0.2.1",
  "port":1776,"description":"A friendly SubSpace system"}` returns `{"entry":...}`.
- `LIST_ALL`: `{}` returns `{"entries":[...]}`.
- `SEARCH`: `{"query":"friendly"}` returns `{"entries":[...]}`.

Site supports http, https, telnet, and subspace URLs without credentials (500
characters). Name is at most 100 characters, description 1000, search 200.
Required fields reject empty/control text and must be JSON strings. Port must be
a JSON integer from 1–65535; IP must be numeric (IPv4 octets cannot have leading zeros).
The server binds `addedBy` to the authenticated socket session, never a payload
identity. Existing entries cannot be edited/deleted through this plugin.

## Tests

```sh
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest tests/plugins/test_system_graffiti.py -q
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest tests/live/test_system_graffiti.py \
  --live --live-server-project ~/IdeaProjects/SubSpace-Server --live-build -q
```

The live test installs both halves in isolated directories, adds sites through
the Qt edit screen as different users, checks list/search and read-only role
enforcement, and verifies that entries survive restarting the server.
