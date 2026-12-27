# Developing SubSpace plugins

## Contract and trust

Plugins are trusted native application extensions, not sandboxed scripts. Both
the Java provider and Python UI run with their application's OS privileges.
Installation never executes the uploaded JAR or Python code. Startup discovery
activates them after an administrator/user explicitly installs the bundle.
Keep built-in client views unchanged; this API is for third-party modules.

A single ZIP installer bundle contains:

```text
plugin.json
server/plugin.jar
client/echo.py
client/assets/...
```

The bundle builder adds the manifest version to the requested output filename.
For example, `--output dist/example-echo.zip` with version `1.2.0` produces
`dist/example-echo-1.2.0.zip`. The same version remains recorded in `plugin.json`.

No arbitrary installer scripts are run, no Python modules are downloaded from a
server descriptor, and no dependencies are automatically fetched. Package your
Python modules/resources in `client/`; use relative imports for sibling modules.
PyQt6 and the versioned `plugins` API are provided by the host. Other dependencies
must be bundled legally or installed separately by the administrator.

## Shared descriptor, schema version 1

```json
{
  "schemaVersion": 1,
  "key": "example.echo",
  "name": "Echo",
  "version": "1.0.0",
  "description": "Mediator echo example",
  "server": {
    "provider": "example.echo.EchoProvider",
    "component": "EchoPluginComponent",
    "apiVersion": 1
  },
  "ui": {
    "component": "echo:EchoWidget",
    "apiVersion": 1,
    "controls": ["text-display"]
  },
  "actions": {
    "ECHO": "connectRemotely"
  }
}
```

Set `server.provider` to your actual fully qualified Java provider class.
`server.component` must match the component's mediator name; action names are the
normal message `targetAction` values. The server returns this descriptor with
registry ID and activation state. The UI requires an exact plugin version and
UI descriptor match before creating a widget.

Keys are lowercase vendor identifiers with alphanumeric sections separated by
dots or hyphens (maximum 100 characters). API/schema versions currently must be
integer `1`. Every action must map to `connectRemotely`. The server separately
enforces the role's **All Plug-ins** or **Accessible Plug-ins** grant for each
plugin; individual plugin actions do not use separate role permissions. A
checkbox or hidden client control is not an authorization boundary. Existing
installed manifests with older action mappings are normalized during discovery;
new bundles must declare `connectRemotely`.

Bundles are limited to 32 MiB compressed, 64 MiB expanded, 4096 ZIP entries, and
a 64 KiB descriptor. Traversal, symbolic links, encrypted entries, and duplicate
entries are rejected. Install an update by uninstalling, restarting, and installing
the new version; uninstall intentionally deletes plugin-owned data.

## Server component

Use `app.mikoshi.common.plugin.PluginProvider#create(PluginContext)` and the
provided host context documented in the server repository's `docs/plugins.md`.
Compile against the host API/Common
artifacts without packaging duplicate host classes. Return a component using the
established mediator request/response lifecycle, not a separate socket listener.
Use the context's private storage directory for your properties, resources,
database, and migrations. Close private resources on component shutdown.
Avoid writing plugin data into the host's shared database: uninstall deletes the
private storage, not arbitrary tables created by third-party code.

## PyQt6 containable UI

The entry point must be a `QWidget` subclass with this interface:

```python
class EchoWidget(QtWidgets.QWidget):
    API_VERSION = 1
    CAPABILITIES = frozenset({"text-display"})

    def __init__(self, context, parent=None):
        super().__init__(parent)
        # Create a layout and child controls here.
        context.response.connect(self.received)
        context.error.connect(self.failed)

    def send_echo(self):
        self.context.request("ECHO", {"text": "hello"})
```

See the complete [Echo UI example](../examples/plugins/echo/client/echo.py).
The [System Graffiti plugin](../examples/system-graffiti/README.md) demonstrates
shared SQLite data, add/list/search actions, and a centered colored ANSI brick wall.
The [Zork I example](../examples/zork1/README.md) demonstrates a real,
bundled ANSI terminal, an embedded Java game runtime, and server-persisted user games.
Save the context as `self.context`. `context.request(action, payload)` is
asynchronous; `response(action, result)` and `error(action, message)` arrive on
the GUI thread. Only declared actions may be sent. Do not perform blocking
network calls in a widget slot. `context.session_id` identifies the connection;
`context.descriptor` contains the server contract; `context.data_path` is an
isolated local directory for this plugin and server.

The loader imports under a private namespace rather than altering global
`sys.path`. Widgets are hosted in **Client > System Browser > Plug-ins**;
do not create a separate `QApplication`, run a second event loop, or assume
ownership of the application's main window.

`ui.controls` declares required custom capabilities. The widget class must
advertise every required capability in `CAPABILITIES`. For example, a real ANSI
terminal implementation can declare `ansi-terminal`; package its PyQt6 control
and supporting modules yourself. The host validates the declared implementation
class/API/capabilities; it does not synthesize an ANSI terminal or prove that
third-party code implements its advertised behavior.

### Porting a PyQt5 client module

The host runs on PyQt6. A client module that imports `PyQt5` is rejected with
"Plugin was built for PyQt5; install a PyQt6 build of this plugin." Port it by
importing from `PyQt6`, using fully scoped enums (for example
`Qt.AlignmentFlag.AlignCenter` instead of `Qt.AlignCenter`), calling `exec()`
instead of `exec_()`, and replacing removed classes such as `QRegExp` with
`QRegularExpression`. The UI `apiVersion` remains 1. Rebuild the bundle and
publish it as a new version so administrators can use the normal update workflow.

## Build the shared installer

After building the Java JAR, run from the UI repository:

The matching server repository provides a compiled example with
`./gradlew echoPluginJar` at `build/plugin-fixtures/echo-plugin.jar`.

```sh
.venv/bin/python -m plugins.bundle \
  --manifest examples/plugins/echo/plugin.json \
  --jar /path/to/plugin.jar \
  --client examples/plugins/echo/client \
  --output /path/to/example-echo.zip
```

Use **Admin > Plug-ins > Install Server + Client** to install both halves
from this bundle. A Super Admin can use **Client > Plug-ins > Install Client Module**
on each other machine with the same bundle. Restart each affected application. Never infer installation
success from a descriptor alone.

## Testing and keeping documentation current

Run the host bundle/discovery/installer and UI regression tests after changing
this API:

```sh
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest tests/plugins -q
```

The tests verify the descriptor schema, isolated discovery, containment,
capability mismatch, chunk acknowledgments, failure cleanup, and deletion.
Whenever changing manifest fields, limits, action payloads, or lifecycle rules,
update this guide, the [administrator guide](plugins-admin.md), the example, and
contract tests together. Breaking contracts require a new schema/API version,
not silent reinterpretation of installed version-1 descriptors.
