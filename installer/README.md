# SubSpace installer

The installer is a Python/PyQt6 wizard, distributed as a native executable with
Python, Qt, the compiled desktop client, the PyQt theme builder, the SubSpace
Server menu-bar app, the client source, and the server boot JAR embedded. It supports **fresh installs and upgrades on macOS and Linux**, on the OS and CPU
architecture where it was built. Java is **not bundled**: Java 19 or newer must
be installed and available on `PATH`. No administrator/root privileges are
required. Choose a writable folder. On macOS the server runs in the background as
a per-user launchd agent managed by the **SubSpace Server** menu-bar app; nothing
is installed system-wide.

## Quick start after installation

These examples assume you selected `$HOME/SubSpace` during installation.
Substitute your chosen installation folder if different. The bundled client
does not require a separate Python or Qt installation.

1. On macOS, the installer opens the **SubSpace Server** menu-bar app
   (`SubSpace Server.app` in the installation folder) when you click **Finish**.
   If **Start SubSpace Server at login** was left checked, the server is already
   running and starts again at every login. Reopen the app later by
   double-clicking `SubSpace Server.app`, or from Terminal:

   ```sh
   open "$HOME/SubSpace/SubSpace Server.app"
   ```

   On Linux, run `./SubSpace-server-manager` from the installation folder. It shows a
   system-tray icon if the desktop has a tray, otherwise its window.
2. Use the menu-bar menu, or the window's **General** pane, to start, stop or
   restart the server, open the client, create the database schema, or load seed
   data. Database commands pause a running server and start it again afterwards.
   The server keeps running when the window or the menu-bar app is closed.
3. Use the **Settings**, **Users** and **Roles** panes for editable server
   forms, and **Logs** to inspect the newest 500 lines or the entire retained log.
   The Settings pane edits the installed server's non-database application
   properties, including logging, message cleanup, system identity, encryption,
   plugin paths and port; saving offers to restart a running server. The client
   connection properties remain separate. Older log contents are truncated as new
   output exceeds the configured limit. The role editor includes **View Users**,
   **Chat Rooms**, and **Six Degrees** permissions, all disabled by default for
   new roles.
4. On macOS, **Keep Mac Awake While Running** (on by default) holds an idle-sleep
   assertion (`caffeinate -i`) only while the server runs; closing a laptop lid or
   choosing **Sleep** still sleeps the Mac. **Start Server at Login** and **Open at
   Login** add per-user login items; macOS 13 and later may show a "Background
   Items Added" notice and lists them under **System Settings ▸ General ▸ Login
   Items**. Logging out or shutting down stops the server.
5. Click **Open SubSpace Client** to start the UI, or run it from Terminal:

   ```sh
   cd "$HOME/SubSpace"
   ./SubSpace-client
   ```

To create or change the client's color theme, run the graphical theme builder
and restart the client after activating a theme. See
[the theme builder guide](../theme_builder/README.md) (shipped as
`THEME_BUILDER.md` in the release ZIP and as `ui/theme_builder/README.md` in the
installation):

```sh
cd "$HOME/SubSpace"
./SubSpace-theme-builder
```

The client uses the administrator account and connection settings saved during
installation. Start the server before using the client. If the server is already
running, open only the client; do not start a second server on the same port.
The dashboard's in-memory application log is limited to 5 MiB by default.
Configure `[logging] max_size_bytes` in the client's `application.properties`
to change that limit; oversized content is trimmed from the beginning.
Closing the UI or the menu-bar app does **not** stop the server; stop it with
**Stop Server**. If the menu-bar app cannot be used, see
[Launch and troubleshooting commands](#launch-and-troubleshooting-commands).

## macOS installation and quarantine

Use the installer matching your Mac: `SubSpace-Installer-darwin-arm64` for
Apple Silicon or `SubSpace-Installer-darwin-x86_64` for Intel. Java 19 or newer
must be installed before completing the installation:

```sh
java -version
```

Copy the installer from the NAS, download location or other transfer source to
a **local folder** on the Mac, such as `$HOME/Downloads`. The installer is not a
notarized `.app` bundle. macOS may quarantine a transferred executable and
prevent it from opening.

### Remove quarantine from a trusted installer

Only do this for an installer you built yourself or obtained from a trusted
source. Removing quarantine bypasses that file's quarantine-based launch
restriction; it does not establish that the file is safe.

In Terminal, inspect the local copy first. These examples assume an Apple
Silicon installer in Downloads; substitute the actual folder and filename:

```sh
cd "$HOME/Downloads"
shasum -a 256 "./SubSpace-Installer-darwin-arm64"
codesign --verify --verbose=2 "./SubSpace-Installer-darwin-arm64"
xattr -l "./SubSpace-Installer-darwin-arm64"
```

Compare the SHA-256 checksum with the original file on the build machine or a
trusted checksum supplied with that exact release. A valid code signature alone
does not identify a trusted publisher. If the checksum differs or signature
verification fails, obtain a fresh copy before proceeding.

If the attributes include `com.apple.quarantine`, remove **only that attribute
from this specific installer**:

```sh
xattr -d com.apple.quarantine "./SubSpace-Installer-darwin-arm64"
```

If the attribute is absent, skip this command. Do not recursively clear
attributes, use `sudo`, or disable Gatekeeper system-wide.

Verify the bundle, then open the wizard:

```sh
./SubSpace-Installer-darwin-arm64 --verify-bundle
./SubSpace-Installer-darwin-arm64
```

If Terminal reports `Permission denied`, restore the local copy's executable
permission with `chmod u+x "./SubSpace-Installer-darwin-arm64"` and retry.
Choose a new, empty, or existing SubSpace installation folder and follow the wizard.
After installation, the SubSpace Server menu-bar app opens; see the
[quick start](#quick-start-after-installation) to run the server and client.

### If macOS still kills the installer

`Killed` does not by itself prove quarantine is the cause. From the local
installer folder, capture its exit status:

```sh
./SubSpace-Installer-darwin-arm64 --help
printf 'Exit status: %s\n' "$?"
```

If startup is still blocked after checking the checksum, signature and
quarantine attribute, inspect macOS **Console** for crash or security reports
at the time of the launch. Report those details along with the macOS version,
processor architecture and exit status. Do not keep removing security
protections to work around an unexplained termination.

## Build and package automatically

From the UI repository, with Python 3.11 or newer and a Java/JDK supported by
the server project's Gradle wrapper. The current SubSpace-Server wrapper is
Gradle 9.0.0; use JDK 21 or 23 to build it. The installed application still
requires Java 19 or newer at runtime. Newer Java releases are not automatically
compatible with the wrapper: Java 27, for example, fails with
`Unsupported class file major version 71`.

```sh
python -m pip install -r requirements-installer.txt
python -m installer.build --server-project /path/to/SubSpace-Server --output dist
```

The tool runs Gradle's `bootJar`, asks Gradle for that task's exact artifact
(rather than picking a stale JAR), freezes the client and the PyQt theme
builder (`SubSpace-theme-builder`, with the bundled themes) with PyInstaller, and
embeds them with the server and allowlisted source in a further frozen executable.
The `dist` directory contains the native executable (for example
`SubSpace-Installer-darwin-arm64`) and a versioned release ZIP such as
`SubSpace-0.35.2-SNAPSHOT-darwin-arm64.zip`. The ZIP includes the executable,
this README as `README.md`, the theme builder guide as `THEME_BUILDER.md`, and
the server version in `VERSION.txt`, so the
installation guide travels with the release artifact. Build separately on each
target platform and architecture; PyInstaller is not a cross-compiler. On Linux, build on the
oldest supported distribution to avoid requiring newer glibc on target machines.
Linux still needs a working graphical desktop and Qt's system/XCB libraries.
On macOS these are unsigned command-line-launched executables, not notarized
`.app` bundles. Signing/notarization and system-service installation are outside
this installer's scope.

Local `application.properties`, databases, virtual environments, installed
plugins, tests, caches and scratch files are **not** packaged. Only the documented
source allowlist and color themes are included. Built-in sample property values
are not used for administrator credentials.

The builder refuses to replace an existing installer artifact. Choose a new
output directory or explicitly remove the old artifact before rebuilding.
Installer output is ignored by Git.

If an existing virtual environment refers to a Python version that has since
been removed, start a new Terminal session and create a fresh environment in a
different directory. Do not install packages into the system Python or reuse
the stale environment:

```sh
python3 -m venv .venv-installer-fresh
source .venv-installer-fresh/bin/activate
python -m pip install -r requirements-installer.txt
```

### Command examples: macOS

Run these commands in Terminal. Adjust the repository paths to your checkout:

```sh
cd "$HOME/PycharmProjects/SubSpace-UI-Quick-and-Dirty"
python3 -m venv .venv-installer-fresh
source .venv-installer-fresh/bin/activate
python -m pip install -r requirements-installer.txt
export JAVA_HOME=$(/usr/libexec/java_home -v 23)
export PATH="$JAVA_HOME/bin:$PATH"
java -version
python -m installer.build \
  --server-project "$HOME/IdeaProjects/SubSpace-Server" \
  --output dist
```

For an Apple Silicon build, verify the bundle and open the installation wizard:

```sh
./dist/SubSpace-Installer-darwin-arm64 --verify-bundle
./dist/SubSpace-Installer-darwin-arm64
```

For an Intel Mac build, substitute `SubSpace-Installer-darwin-x86_64`.

### Command examples: Linux

Build on the Linux machine where you want to target that OS and architecture:

```sh
cd "$HOME/projects/SubSpace-UI-Quick-and-Dirty"
python3 -m venv .venv-installer
source .venv-installer/bin/activate
python -m pip install -r requirements-installer.txt
export JAVA_HOME=/path/to/jdk-21
export PATH="$JAVA_HOME/bin:$PATH"
java -version
python -m installer.build \
  --server-project "$HOME/projects/SubSpace-Server" \
  --output dist
./dist/SubSpace-Installer-linux-x86_64 --verify-bundle
./dist/SubSpace-Installer-linux-x86_64
```

The example assumes x86_64. Use the generated filename for another architecture.
For the current Gradle 9.0.0 wrapper, set `JAVA_HOME` to JDK 21 or 23; the
installed application itself requires Java 19 or newer. To rebuild without
overwriting a previous artifact, use a new output directory:

```sh
python -m installer.build --server-project /path/to/SubSpace-Server \
  --output dist/rebuild-1
```

## Run an installation

```sh
./dist/SubSpace-Installer-darwin-arm64
```

1. Read the application and installation explanation.
2. Select a **new or empty** folder, or an existing installer-managed SubSpace
   folder to upgrade. Symlink folders and unrecognized nonempty folders are refused.
   Stop the server and close other programs using its database before upgrading.
   The upgrade requires `lsof` to verify the database is not in use.
   When the folder holds an existing installation, the form is filled from it:
   every server setting from `server.properties`, the administrator ID and
   password from `application.properties`, and the administrator's name from the
   database. Choosing another folder fills in that folder's settings (or the fresh
   install defaults) but keeps any value you have changed.
3. Enter the administrator's numeric user ID, first/last names, password and
   password confirmation. The default proposed ID is `1000`; the server uses
   numeric database-property IDs, not textual login names. IDs reserved by seed
   properties are rejected. Passwords cannot start/end with whitespace or contain
   line breaks because of the client properties format. Set the server application
   properties, including the read-only application name, root log level (default
   `warn`), port (default `1776`), and required email SMTP host, port, username
   and password. Encrypted connections are enabled by default and use the same
   setting for both server and client. The SMTP password is masked in the form.
   Database connection and JPA properties are managed by the installer and are
   not exposed as editable settings.
4. Review the folder, account, connection and server application settings. The
   administrator and SMTP passwords are never shown in the review or logged.
   Click **Install**.
5. A worker thread reports progress while checking embedded SHA-256 checksums
   and Java, copying files, initializing SQLite, and saving configuration.
6. On macOS, **Start SubSpace Server at login** (checked by default) registers
   the installation with the menu-bar app, starts the server now and at every
   login, and opens the menu-bar app at login. Uncheck it to only register the
   installation. If the server cannot be started, the final page shows the reason;
   the installation itself is kept. Click **Finish** to close the installer and
   open the menu-bar app.

Initialization runs `init_db_create.sql` and `init_db_load.sql` **from the embedded
server JAR** in a single database transaction, removes every seeded user, then
inserts exactly one chosen account assigned to the seeded super-admin role.
For an upgrade, the existing database is copied with SQLite's backup API, then
migrated and checked in a staging folder; it is never recreated or seeded over.
The installer supports additive tables and compatible columns and indexes. It
retains old data and plugin tables, adds missing built-in service and permission
catalog entries, and verifies that existing rows and row identifiers remain.
Unsupported schema changes, missing required property groups, integrity errors,
or data that cannot satisfy the new layout stop the upgrade. The old installation
is left unchanged; that folder cannot be used for this upgrade, and a fresh
installation elsewhere will not include the old database contents.

Upgrades write the server configuration from the entered settings. The client's
`application.properties` is updated in place: its `[connection]` settings and
`[server] jar_path` are set for the upgraded server, missing settings are added,
and everything else (theme, download and plugin folders, refresh intervals,
logging and comments) is kept. The
chosen administrator must be an existing, unbanned super administrator or an
unused property ID; the installer updates that administrator's name and password
or creates an additional super administrator, without deleting other users.
Downloads, plugins, plugin data, themes, and other non-application files are
carried forward. A successful upgrade keeps the complete original installation
in a `folder-backup-...` directory alongside the installation; keep this backup
until the upgraded system is verified. Backups contain sensitive data.
Only the standard colocated `subspace_db.sqlite` database in an installer-managed
folder is supported for in-place upgrades; do not move or edit it during installation.

Schema or seed failures leave no published partial installation; staging files are
removed, and an existing empty selected folder remains available for retry.
Installation cannot be cancelled while files are being written. If it fails, close
the wizard, fix the reported issue and rerun.
Checksums detect accidental payload corruption, not authenticity of an unsigned
download.

## Installed layout and subsequent launch

```text
chosen-folder/
  server.jar
  subspace_db.sqlite
  SubSpace-client
  SubSpace-theme-builder    terminal color theme builder
  SubSpace Server.app       macOS menu-bar app (SubSpace-server-manager on Linux)
  application.properties
  installation.json
  server.properties        installed non-database server settings, including SMTP credentials
  server.pid               present while the server runs
  ui/                       Python UI source and sample configuration
  color_scheme/             themes saved by the theme builder; override bundled themes
  theme-builder.log         created when the theme builder runs
  downloads/
  client-plugins/
  server-plugins/
  server-plugin-data/
  server.log                created when the server is launched
```

`client-plugins/`, `server-plugins/`, `server-plugin-data/` and `color_scheme/`
are persistent application data, separate from the replaceable executables and
`server.jar`. When updating an executable in place, preserve these directories and the
installation configuration files. Installed plugins are discovered again at
startup; they do not need to be installed again.

Run `./SubSpace-client` to open the client. The client reads properties beside
its executable regardless of working directory. The menu-bar app uses the saved
Java path and `installation.json` to set the absolute colocated SQLite path,
port and plugin folders. Editable server options are stored separately in
`server.properties`, leaving the client’s `application.properties` unchanged.
The installer creates this file with all supported non-database properties from
the server runtime configuration; the menu-bar app's Settings pane can edit them
later. Email SMTP properties are required, and the password is masked in the
installer and menu-bar app. The file is restricted to the installing OS account.
Database connection and JPA properties are intentionally not included in that
file or exposed in the installer UI.
The menu-bar app shows **Port in use** and will not start a server when another
process already listens on its port. Changing ports later also requires updating
the client connection settings.

On macOS each server runs under a per-user launchd agent
(`~/Library/LaunchAgents/app.mikoshi.subspace.server.<id>.plist` while it should
start at login). A small supervisor runs Java from a snapshot of `server.jar`, so
the JAR can be replaced while the server runs, writes the output to `server.log`,
and records the exit status. If Spring reports `Application run failed` but the
JVM keeps running, the supervisor stops it and the app reports the failure. The
menu-bar app's own settings and log are in
`~/Library/Application Support/SubSpace Server/`.

With an updated server build, IDE launches default to the server project's
`build/libs` runtime, not their current working directory. To use an
installation from the IDE, set `SUBSPACE_HOME` to the installed folder. To manage
the server project's development build, choose **Server ▸ Add Development
Build…** in the menu-bar app and select the server project folder. Stop a server
started elsewhere before starting another on the same port. Existing installers
must be rebuilt to contain the menu-bar app.

### Launch and troubleshooting commands

If you chose `$HOME/SubSpace` in the wizard, open the menu-bar app on macOS:

```sh
open "$HOME/SubSpace/SubSpace Server.app"
```

or run `"$HOME/SubSpace/SubSpace-server-manager"` on Linux. Click **Start
Server**, then **Open SubSpace Client**, or open the client from Terminal:

```sh
cd "$HOME/SubSpace"
./SubSpace-client
```

Inspect the most recent server log entries:

```sh
tail -n 100 "$HOME/SubSpace/server.log"
```

Use **Stop Server** in the menu-bar app to stop the server. On macOS, list the
SubSpace launchd agents and stop one from Terminal if the app cannot be used
(replace the label with one from the list):

```sh
launchctl list | grep app.mikoshi.subspace
launchctl bootout "gui/$(id -u)/app.mikoshi.subspace.server.0123456789ab"
```

The app's own log is `~/Library/Application Support/SubSpace Server/manager.log`.

The chosen JAR location is saved in `[server] jar_path` and loaded as
`AppConfig.server_jar_path`. Connection properties save the chosen ID, full
name and password. The database stores the server-compatible password **hash**,
not the plaintext password. For compatibility the client's properties still
contain a plaintext password: the folder is mode `0700`, sensitive files are
`0600`, and executables are `0700`. Anyone running as the same OS account or
root can read that password. Do not share the properties or installed folder.

To run the included source instead of the bundled executable, create a Python
environment with `ui/requirements.txt`, then run:

```sh
python ui/SubSpace_Gui_Main.py --config /absolute/chosen-folder/application.properties
```

For example, from the default installation folder:

```sh
cd "$HOME/SubSpace"
python3 -m venv .venv-client
source .venv-client/bin/activate
python -m pip install -r ui/requirements.txt
python ui/SubSpace_Gui_Main.py --config "$HOME/SubSpace/application.properties"
```

## Verification and tests

Check the actual frozen installer's embedded checksums, frozen client startup,
that the frozen theme builder starts and lists its bundled themes, and that the
bundled menu-bar app reports its version, without creating a database or
installing anything:

```sh
./dist/SubSpace-Installer-darwin-arm64 --verify-bundle
```

Run focused installer/configuration tests:

```sh
QT_QPA_PLATFORM=offscreen python -m pytest tests/installer tests/server_manager tests/test_config.py tests/theme_builder -q
```

Run an isolated real-server test:

```sh
QT_QPA_PLATFORM=offscreen python -m pytest tests/live/test_installer.py \
  --live --live-server-project /path/to/SubSpace-Server -q
```

Exercise the menu-bar app against isolated real servers under launchd (macOS):

```sh
QT_QPA_PLATFORM=offscreen python -m pytest tests/live/test_server_manager.py \
  --live --live-server-project /path/to/SubSpace-Server -q
```

Tests cover sole-admin bootstrapping and hashing, configuration/password
round trips, owner-only permissions, existing-file refusal, staging cleanup,
SQL/checksum/Java errors, unsafe source entries, review and progress flows,
the menu-bar hand-off and its failures, source allowlisting and Gradle
artifact selection. The live test uses a disposable database, logs in with the
chosen credentials and exercises a super-admin-only action. It never starts
or cleans your production database. Linux binaries must be built and validated
on Linux; macOS validation does not certify Linux compatibility.
# User names

User names must be unique, ignoring capitalization and leading/trailing spaces.
The menu-bar app and server reject duplicate creation or renaming. Access requests
show an existing-name error on the form, retain entered values, and allow a
corrected name to be submitted. Server approval rechecks the name.
