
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
  color_scheme = brown
  ```
  Available schemes are `brown`, `dark`, `light`, `colorful`, `aurora` (high-contrast near-black navy
  inspired by the popular IntelliJ/Sublime Text Aurora themes, with bright cyan, violet, mint, and coral-pink accents), and `earthy` (light tan and parchment backgrounds, dark brown text, olive and moss greens, and
  bronze/pewter accents). The value is the base filename of a
  `.properties` file in `color_scheme/` (without the extension). Restart the app to apply a change.
  Each scheme defines `[colors]` entries using `#RRGGBB` values for windows, text, inputs, buttons,
  selections, links, tooltips, borders, and disabled text. Copy an existing file to create a custom scheme.
  An omitted appearance setting uses `light`; missing files and invalid colors produce explicit startup errors.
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
* The read-only message display shows the author's name under `From:` and other recipients under `To:`.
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
* If you get connection reset by peer errors, it could be due to a JSON parse error (like it needs double quotes around name.)
