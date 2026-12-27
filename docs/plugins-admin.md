# Installing and using SubSpace plugins

## Prerequisites

Use matching plugin-capable server and UI releases. Only install bundles from
developers you trust: Java and Python plugins have application OS privileges.
The bundle is one ZIP containing `plugin.json`, a server JAR, and a client Python
component. A server may be on another machine; no local server filesystem path
is needed in the UI.

Back up plugin data before updating/uninstalling. Uninstall is destructive.
Built-in Messaging, Chat, Files, and other existing views remain installed and
are not removed by third-party plugin uninstall.

For a complete game-plugin installation, see the [Zork I ANSI-terminal example](../examples/zork1/README.md).
Its server JAR includes the game/interpreter, and the same bundle installs its
custom terminal widget. Saved games are private server plugin data.

## Install both halves

1. Connect to the intended server as a Super Admin.
2. Open **Admin > Plug-ins**. The table shows existing metadata; use
   **Installable server/client modules** to install plug-ins.
3. Choose **Install Server + Client** and select the developer's ZIP bundle.
4. Confirm that you trust it. The UI validates/extracts the Python half into a
   temporary directory and uploads the same bundle to the server in ordered,
   checksum-verified chunks.
5. Wait for confirmation. The server registers the plugin for role access.
   Neither half is activated during upload.
6. Restart the server and UI. Server JARs and locally installed PyQt6 components
   are discovered on startup.
7. Choose **Refresh Installed** to inspect activation/removal state.

If the server install succeeds but local publication fails, the error says so.
Use **Install Client Only** with the identical bundle to complete the local half;
do not repeatedly upload/reinstall the server half.

## Other users and roles

In role CRUD, grant **All Plug-ins** or include the registered plugin in
**Accessible Plug-ins**. Every plugin action uses `connectRemotely`; the
separate plugin grant controls which plugins the role can access.
Super Admin bypasses every server authorization policy, including individual role
flags, plugin grants, and activation/declaration checks; management is Super Admin
only. This does not start inactive plugins or bypass normal request validation.

Each user's UI must have its matching Python module installed by a Super Admin:

1. Open **Client > System Browser > Plug-ins** on that user's machine.
2. Connect as a Super Admin and choose **Install Client Module** with the same trusted ZIP.
3. Restart the UI and reconnect.
4. The plugin selector is populated from server descriptors available to the
   user's roles. Select a plugin to display its contained custom PyQt6 component.

Remote descriptors are not executable installers. A missing module, incompatible
API/version, or absent required control displays an explicit error instead of
loading unrelated code. **Refresh Plug-ins** rereads the authorized server list.

## Locations

The UI reads the `[plugins] path` setting in `application.properties`:

```ini
[plugins]
path = ~/.subspace/client-plugins
```

Each key has its own descriptor, `client/` modules/resources, and `data/`
directory. Local data is separated by server address/port.
The bundled installer points this setting at `client-plugins/` beside the
installation configuration. Its server folders are also colocated with the
database:

```text
client-plugins/       installed PyQt modules and client plugin data
server-plugins/       installed server plugin JARs
server-plugin-data/   private server plugin state
```

These are persistent application-data folders, separate from the replaceable
client executable and server JAR. Updating either executable in place must
preserve these folders and the installation configuration files. Plugins are
rediscovered on startup and do not need to be installed again.
The server uses its configured plugin JAR directory and separate private-data
directory:

```properties
plugins.directory=plugins
plugins.data-directory=plugins-data
```

These server paths are relative to its working directory. Code is installed into
`plugins/<key>/`; private properties/resources/database files belong in
`plugins-data/<key>/`. The server's shared database stores full descriptors and
activation/removal state in `ExternalPlugin`, registers the component in the
existing plugins group, and adds its action/service authorization mappings.
The registration ID is what roles reference; its metadata key is the mediator
component name, not the vendor bundle key. Do not edit running
plugin files or shared registration rows as a substitute for installation.

## Uninstall

As a Super Admin, open **Admin > Plug-ins**, click **Refresh Installed**,
select the module, and click **Remove**. When both sides are installed,
**Server + Client** is the default; choose **Server Only** or **Client Only**
to preserve the other side. Review and confirm permanent deletion of code
and private data on the selected side(s).

Server removal is completed at server restart, avoiding deletion of a
database still in use. Client removal deletes local files immediately;
restart the UI afterward. To remove the module on another client machine,
connect as a Super Admin there and use **Client > Plug-ins > Uninstall Client Module**.
Removing the server plugin does not delete anything on other clients.

Updates use uninstall/restart/install/restart, not in-place hot replacement.
Restore data from your own backup/migration procedure if the developer's new
version supports it.

## Troubleshooting

- **Not authorized:** verify Super Admin for installation, and the role's
  **All Plug-ins** or **Accessible Plug-ins** grant plus `connectRemotely` for use.
- **Restart required:** discovery runs on startup; reconnect alone does not load
  an installed JAR or a newly installed Python module.
- **Client plugin unavailable:** install the exact matching bundle locally; inspect
  the log for import/class/API/capability errors.
- **Plugin was built for PyQt5:** the UI now uses PyQt6. Uninstall the client
  module, restart the UI, and install a PyQt6 build of the plugin bundle.
- **No plugins available:** verify server installation/activation and role grants.
- **Upload timeout/error:** changes are not silently treated as successful.
  Inspect the server registry before retrying after uncertain confirmation.
- **Upload already in progress:** the administrator installer can discard that
  user's unfinished temporary upload and retry. This does not delete an installed
  plugin or its private data.
- **Client module already installed:** confirm replacement to delete its local
  plugin files and data, then retry. If the same version is already on the
  server, select the offered client-only install to keep the server plugin
  and its data.
- **Installing a different version over an existing server plugin:** use the
  deliberate uninstall/restart update workflow.
- **Plugin data:** only private plugin-owned storage is purged. Third-party code
  is trusted and can access other OS locations; review developer instructions.

Keep this guide and the [developer guide](plugins-developer.md) aligned with
release changes to installer actions, paths, limits, roles, and restart behavior.
