# SubSpace installer

The installer is a Python/PyQt5 wizard, distributed as a native executable with
Python, Qt, the compiled desktop client, its source, and the server boot JAR
embedded. It supports **fresh installs on macOS and Linux**, on the OS and CPU
architecture where it was built. Java is **not bundled**: Java 19 or newer must
be installed and available on `PATH`. No administrator/root privileges or
background service are required. Choose a writable folder.

## Build and package automatically

From the UI repository, with Python 3.11 or newer and a compatible Java/JDK:

```sh
python -m pip install -r requirements-installer.txt
python -m installer.build --server-project /path/to/SubSpace-Server --output dist
```

The tool runs Gradle's `bootJar`, asks Gradle for that task's exact artifact
(rather than picking a stale JAR), freezes the client with PyInstaller, and
embeds it with the server and allowlisted source in a second frozen executable.
The resulting file is named `SubSpace-Installer-darwin-arm64`, for example,
or `SubSpace-Installer-linux-x86_64`. Build separately on each target platform
and architecture; PyInstaller is not a cross-compiler. On Linux, build on the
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

### Command examples: macOS

Run these commands in Terminal. Adjust the repository paths to your checkout:

```sh
cd "$HOME/PycharmProjects/SubSpace-UI-Quick-and-Dirty"
python3 -m venv .venv-installer
source .venv-installer/bin/activate
python -m pip install -r requirements-installer.txt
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
java -version
python -m installer.build \
  --server-project "$HOME/projects/SubSpace-Server" \
  --output dist
./dist/SubSpace-Installer-linux-x86_64 --verify-bundle
./dist/SubSpace-Installer-linux-x86_64
```

The example assumes x86_64. Use the generated filename for another architecture.
Both platform examples require Java 19+ already installed. To rebuild without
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
2. Select a **new or empty** folder. The installer refuses symlink targets,
   nonempty folders, and existing databases; it has no upgrade/overwrite mode.
3. Enter the administrator's numeric user ID, first/last names, password and
   password confirmation. The default proposed ID is `1000`; the server uses
   numeric database-property IDs, not textual login names. IDs reserved by seed
   properties are rejected. Passwords cannot start/end with whitespace or contain
   line breaks because of the client properties format. Set the local server port
   (default `1776`).
4. Review the folder, account and connection settings. The password is never
   shown in the review or logged. Click **Install**.
5. A worker thread reports progress while checking embedded SHA-256 checksums
   and Java, copying files, initializing SQLite, and saving configuration.
6. Click **Start server and client**, **Start server only**, or **Finish** without
   starting anything. The installer checks server startup and reports its PID;
   startup failures are displayed and logged. No service or auto-start task is
   registered. A launched server continues running after the installer/client
   closes. Stop it with `kill PID`, using the reported PID.

Initialization runs `init_db_create.sql` and `init_db_load.sql` **from the embedded
server JAR** in a single database transaction, removes every seeded user, then
inserts exactly one chosen account assigned to the seeded super-admin role.
No existing/live database is used. Schema or seed failures leave no published
partial installation; staging files are removed, and an existing empty selected
folder remains available for retry. Installation cannot be cancelled while files
are being written. If it fails, close the wizard, fix the reported issue and rerun.
Checksums detect accidental payload corruption, not authenticity of an unsigned
download.

## Installed layout and subsequent launch

```text
chosen-folder/
  server.jar
  subspace_db.sqlite
  SubSpace-client
  application.properties
  installation.json
  ui/                       Python UI source and sample configuration
  downloads/
  client-plugins/
  server-plugins/
  server-plugin-data/
  server.log                created when the server is launched
```

Run `./SubSpace-client --server` to open the Qt server launcher, or
`./SubSpace-client` to open the client. The client reads properties beside its
executable regardless of working directory. The server launcher uses the saved
Java path and `installation.json` to set the absolute colocated SQLite path,
port and plugin folders. It refuses to start if the port is already in use.
Changing ports later requires updating both the client properties and server
installation settings.

With an updated server build, IDE and local-tool launches default to the server
project's `build/libs` runtime, not their current working directory. To use an
installation from the IDE, set `SUBSPACE_HOME` to the installed folder. To use
the server's local manager, run:

```sh
/path/to/SubSpace-Server/tools/run_local_manager.sh --home "$HOME/SubSpace"
```

The manager uses a separate `server.properties` file for server edits so it does
not overwrite the installed client's properties. Stop a server started by a
different launcher before starting another on the same port. Existing installers
must be rebuilt to contain this server startup change; existing running servers
must be restarted from an intact installation.

### Launch and troubleshooting commands

If you chose `$HOME/SubSpace` in the wizard, these commands work on macOS and
Linux:

```sh
cd "$HOME/SubSpace"
./SubSpace-client --server
```

Click **Start server** in the launcher, then **Open client**, or open the client
from another terminal:

```sh
cd "$HOME/SubSpace"
./SubSpace-client
```

Inspect the most recent server log entries:

```sh
tail -n 100 "$HOME/SubSpace/server.log"
```

To stop the server, first verify the PID shown by the launcher. The following
example uses a placeholder PID; replace `12345` with your server's actual PID:

```sh
ps -p 12345 -o pid=,command=
kill 12345
```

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

Check the actual frozen installer's embedded checksums and frozen client startup,
without creating a database or installing anything:

```sh
./dist/SubSpace-Installer-darwin-arm64 --verify-bundle
```

Run focused installer/configuration tests:

```sh
QT_QPA_PLATFORM=offscreen python -m pytest tests/installer tests/test_config.py -q
```

Run an isolated real-server test:

```sh
QT_QPA_PLATFORM=offscreen python -m pytest tests/live/test_installer.py \
  --live --live-server-project /path/to/SubSpace-Server -q
```

Tests cover sole-admin bootstrapping and hashing, configuration/password
round trips, owner-only permissions, existing-file refusal, staging cleanup,
SQL/checksum/Java errors, unsafe source entries, review and progress flows,
explicit launch ordering, launch failures, source allowlisting and Gradle
artifact selection. The live test uses a disposable database, logs in with the
chosen credentials and exercises a super-admin-only action. It never starts
or cleans your production database. Linux binaries must be built and validated
on Linux; macOS validation does not certify Linux compatibility.
