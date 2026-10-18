
## Connectivity
Peer-to-Peer (P2P) in all cases.  While private connections will search to connect thru contacts sharing the same name
across multiple instances (if the saved IP in the contact doesn't work), Some instances may choose to serve only as 
public directories where users can auto connect once they are on-line.  

## Run Application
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

to run all tests from command line:

```
python3 -m pytest tests/
```

to generate a file containing all dependencies:

```
pipreqs --force ./
```

## Setup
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
* pip3 install pyqt5
* pip3 install cryptography
* pip3 install pycryptodome
* pip3 install pytest
* pip3 install pytest-qt
* pip3 install pipreqs

## Tips
* Main-window connection failures are shown in the status bar and application log without closing the app.
  This includes refused connections, timeouts, handshake errors, and rejected logins. Check the server and
  connection settings, then click **Connect** to retry.
* Select the application's color scheme in `application.properties`:
  ```ini
  [appearance]
  color_scheme = brown
  ```
  Available schemes are `brown`, `dark`, `light`, `colorful`, and `aurora` (midnight blue with northern-lights
  greens, teal, violet, and pink). The value is the base filename of a
  `.properties` file in `color_scheme/` (without the extension). Restart the app to apply a change.
  Each scheme defines `[colors]` entries using `#RRGGBB` values for windows, text, inputs, buttons,
  selections, links, tooltips, borders, and disabled text. Copy an existing file to create a custom scheme.
  An omitted appearance setting uses `light`; missing files and invalid colors produce explicit startup errors.
  Status indicators, including yellow unsaved changes and unread notifications, keep their existing colors.
* Admin's **Role Authorization** tab (between System and Properties) loads request-to-role permission mappings
  when selected. Edit Component, Action, and Role Fieldname directly, or use **Add Row** and **Delete Row**.
  IDs are managed automatically. Unsaved values appear yellow; **Save Changes** applies edits and deletions,
  restoring normal text color only after the server confirms each save. Errors retain unsaved changes for correction
  and retry. Switching tabs preserves unsaved edits rather than replacing them with refreshed data.
  Rows are grouped alphabetically by Component, then ordered by Action, when loaded and after saving.
* In the Remote Client's System Browser, **List All Users** opens the selected system's user list and requests
  `GET_ALL_USERS_WITH_STATUS` from `AdminComponent`. It shows username, last connection date, and last IP.
  Online usernames are bold yellow; opening the list again refreshes it. Dates are displayed as returned by the server.
* The Remote Client's System Browser includes the configured startup connection as an `Administrator` tab.
  It reuses the main window's session and supports the normal client features, but does not allow user registration
  (`Request Access`) or disconnect. Other connected systems retain their own tabs and controls.
* The read-only message display shows the author's name under `From:` and other recipients under `To:`.
  Names update when the user list arrives; unknown users are displayed as `User <id>`.
  `Reply` opens a new message addressed to the original author, with each original body line prefixed by `>>`.
  The reply is authored by the currently connected user, prefixes the original title with `RE: `,
  and inherits the original message's private flag. The reply is added to the original message's thread.
* Window positions and sizes are remembered between runs (in the platform's `QSettings` store under
  `SubSpace/SubSpace-UI`, group `WindowPlacement`). If a saved position no longer fits on any connected screen, the
  window is centered on the primary screen instead. Delete that group to reset all window placements.
* If you get connection reset by peer errors, it could be due to a JSON parse error (like it needs double quotes around name.)
