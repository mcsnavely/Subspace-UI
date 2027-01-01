# 🚀 The SubSpace User Guide

> **Your own little corner of the internet, run by you, for your people.**

Welcome aboard, space cadet! 👩‍🚀 This guide walks you through everything SubSpace can do,
one simple step at a time. You don't need to be a programmer. If you can click a button and
type a message, you're ready.

All screenshots come from a real SubSpace system called **Nebula Nook** 🌌, a cozy hangout for
stargazers, retro gamers and movie-night fans. It's hosted by Ada, with her friends Grace and Alan.

---

## 📚 Table of Contents

1. [Why SubSpace? 🤔](#why-subspace)
2. [Installing SubSpace 🛠️](#installing-subspace)
3. [The SubSpace Server Menu-Bar App 🎛️](#the-server-menu-bar-app)
4. [A Tour of the Window 🗺️](#a-tour-of-the-dashboard)
5. [Your Address Book 📇](#your-address-book)
6. [Visiting a System 🛸](#visiting-a-system)
7. [Messaging 💌](#messaging)
8. [Chat 💬](#chat)
9. [Notifications 🔔](#notifications)
10. [Files 📁](#files)
11. [Plug-ins 🧩 (Games and More!)](#plug-ins-games-and-more)
12. [Finding People 🔎](#finding-people)
13. [Running Your Own System: the Admin Panel 👑](#running-your-own-system)
14. [System Status and Housekeeping 🧹](#system-status-and-housekeeping)
15. [Make It Yours: Themes and the Theme Builder 🎨](#make-it-yours)
16. [Troubleshooting and FAQ 🆘](#troubleshooting-and-faq)

---

<a id="why-subspace"></a>

## 🤔 Why SubSpace?

Remember when the internet felt like a bunch of friendly little clubhouses? SubSpace brings that back.

- 🏠 **You own it.** Your system runs on *your* computer. No ads, no algorithms, no mysterious company reading your stuff.
- 👯 **Built for small communities.** Families, clubs, game groups, book circles and neighborhoods all fit.
- 💌 **Everything in one place.** Message boards, live chat rooms, notifications, shared files and games.
- 🌍 **Visit other systems too.** Keep an address book of your friends' systems and hop between them in tabs.
- 🛡️ **You make the rules.** Decide who gets in, what each person can do, and what's shared.
- 🎨 **Make it look like you.** Pick a theme, or design your very own color scheme.
- 🧩 **Add superpowers.** Install plug-ins like a shared website directory.

---

<a id="installing-subspace"></a>

## 🛠️ Installing SubSpace

The installer sets up both halves of SubSpace in one go:

- the **server**, which is your system's home base
- the **client**, the window you look at

> 💡 **Before you start:** the server needs **Java 19 or newer** installed on your computer.

**Step 1: Start the installer.** Open `SubSpace_Installer.py`. You'll be greeted by the welcome page. Click **Next**.

![Installer welcome page](docs/user-guide/images/installer-1-welcome.png)

**Step 2: Fill in the basics.**

1. **Installation folder:** where SubSpace should live on your computer.
2. **Administrator:** that's you! 👑
   - Pick a user ID (the default is `1000`).
   - Type your first and last name.
   - Type your password twice.
3. **Port:** the "door number" other people use to reach your system. The default `1776` is fine.
4. Click **Next**.

To upgrade an existing installation, stop its server first and choose its folder.
The installer fills in that installation's settings, administrator and password for
you, so you only change what you want to. 🔁 It preserves and migrates the database
when possible, applies the entered settings and administrator login, keeps your
theme and other client settings, and keeps the original installation in
a neighboring backup folder. If it cannot safely migrate the database, it stops
without replacing the old installation. A fresh install elsewhere will not include
your old data.

![Installer settings page](docs/user-guide/images/installer-2-settings.png)

**Step 3: Double-check.** Review your choices, then click **Install**.

![Installer review page](docs/user-guide/images/installer-3-review.png)

**Step 4: Finish.** 🎉 Click **Finish** to close the installer. On a Mac, the
**SubSpace Server** menu-bar app opens, and if you left **Start SubSpace Server at
login** checked, your server is already running. On Linux, start the server from
the installed `SubSpace-server-manager` app.

![Installer complete page](docs/user-guide/images/installer-4-complete.png)

---

<a id="the-server-menu-bar-app"></a>

## 🎛️ The SubSpace Server Menu-Bar App

On a Mac, your server runs quietly in the background, and **SubSpace Server** lives in the menu bar
at the top of the screen. It has no Dock icon. Its icon is a rocket with fire coming out of the back
while the server is running (a short flame while it starts or stops), no fire while it's stopped,
and a warning mark if something went wrong. The installer opens it for you
when you click **Finish**. You can reopen it at any time by double-clicking **SubSpace Server** in your
SubSpace installation folder.

### The menu

Click the menu-bar icon to see the server's status and do everyday tasks:

![The SubSpace Server menu](docs/user-guide/images/server-manager-menu.png)

| Item | What it does |
|---|---|
| **Start Server** / **Stop Server** / **Restart Server** | Turns your system on, off, or both. The server keeps running after you close the window or quit the menu-bar app. |
| **Open SubSpace Client** | Opens the SubSpace window. |
| **Server ▸** | Switches between servers, adds an installed server or a development build, or removes one from the list (its files are kept). |
| **Database ▸** | **Create Database…** builds a fresh, empty database; **Load Seed Data…** adds starter roles and settings. |
| **Overview… / Server Settings… / Users… / Roles… / View Logs…** | Opens the matching pane of the SubSpace Server window. |
| **Keep Mac Awake While Running** | Stops your Mac from going to sleep on its own while the server runs (on by default). |
| **Start Server at Login** | Starts the server automatically every time you log in. |
| **Open at Login** | Shows the menu-bar icon every time you log in. |
| **About SubSpace Server** | Shows the version, copyright, author and license. The window's **Help ▸ About** shows the same. |

### The window

The window works like macOS System Settings: pick a pane from the toolbar.

- **General:** status, Start / Stop / Restart / Open Client, details about the selected server, the
  options above, and the database buttons.

  ![General pane while the server is stopped](docs/user-guide/images/server-manager-general-stopped.png)

  Click **Start** and watch the light turn green. 🟢

  ![General pane while the server is running](docs/user-guide/images/server-manager-general-running.png)

- **Settings:** change the port, email settings and other server options, then click **Save**. If
  the server is running, you'll be asked whether to restart it so the changes take effect.

  ![Settings pane](docs/user-guide/images/server-manager-settings.png)

- **Users:** add, edit and remove accounts.

  ![Users pane](docs/user-guide/images/server-manager-users.png)

- **Roles:** add, edit and remove permission roles.

  ![Roles pane](docs/user-guide/images/server-manager-roles.png)

- **Logs:** see the newest 500 lines or the entire retained log. This is handy if something goes wrong.

  ![Logs pane](docs/user-guide/images/server-manager-logs.png)

**Create Database…** and **Load Seed Data…** briefly stop a running server and start it again afterwards.

### Good to know

- 💤 **Keep Mac Awake** prevents only *idle* sleep. Closing a laptop's lid or choosing **Apple menu ▸
  Sleep** still puts the Mac to sleep, and the server pauses until it wakes.
- 🚪 Logging out or shutting down stops the server. With **Start Server at Login** turned on, it starts
  again the next time you log in.
- 🔔 The first time you turn on a login option, macOS may show a **Background Items Added** notice.
  You can review these items in **System Settings ▸ General ▸ Login Items**.
- ⚠️ If the server can't start or stops unexpectedly, you'll get a notification and the status shows
  **Stopped unexpectedly**. Open **View Logs…** to see why.

---

<a id="a-tour-of-the-dashboard"></a>

## 🗺️ A Tour of the Window

SubSpace opens as one macOS-style window. The toolbar has **Status & Notifications**, **Manage System…**
(administrators only) and **Settings…**; the sidebar lists your connections and the pages of the selected
system, with your avatar and name at the bottom. Minimize the window to get a small movable ribbon with live
server statistics; its restore button brings the window back. Buttons and tabs follow your active theme.

| Where | What lives there |
|---|---|
| 📊 **Status & Notifications** | Who's online, totals, network messages, the application log and alerts |
| 🛸 **Sidebar** | Your address book and the pages of the systems you're visiting |
| 👑 **Manage System…** | Settings for *your* system (administrators only) |
| ⚙️ **Settings…** | Color scheme and your avatar |

![The unified window](docs/user-guide/images/unified-window.png)

### Status & Notifications

Choose **Status & Notifications** on the toolbar to open a separate window with who's online, totals, the
application log and your notifications. It is marked with a dot (●) when something is unread. Close it whenever
you like; the main window stays tidy. 🧘

![Status & Notifications window](docs/user-guide/images/status-window.png)

### Settings

Choose **Settings…** to pick a color scheme, or **System** to follow macOS Light/Dark, and to set your avatar
on the **Profile** page.

![Settings window](docs/user-guide/images/settings-window.png)

> 🪄 **Smart buttons:** SubSpace only shows the buttons you can actually use. If a button is missing, either that system doesn't offer the feature or your account isn't allowed to use it. The screen stays tidy either way!

### About SubSpace

Choose **Help ▸ About SubSpace** to see your version, the copyright, the original author (Michael C Snavely, Sr.)
and the license. On a Mac, the item is in the **SubSpace** application menu. The Network Messages window, the
Welcome and Feed editors, the Theme Builder and the SubSpace Server window each have their own **Help ▸ About**,
and the installer has an **About…** button.

---

<a id="your-address-book"></a>

## 📇 Your Address Book

The list on the left of the **Client** panel is your address book. Each entry is a system you can visit.

### Add a system

1. Click **Add System**.
2. Fill in the form:
   - **Name:** a friendly label, like "Nebula Nook".
   - **Host or IP:Port:** enter a DNS hostname such as `bbs.example.com:1776`, an IPv4 address such as
     `192.168.1.20:1776`, or a bracketed IPv6 address such as `[2001:db8::20]:1776`. The port is required.
     Use the address and port from the system owner, not a web URL. The saved address also works for **Search**
     when a remote login is configured; its hostname must resolve from your SubSpace server for that search.
   - **User Id**, **User Name** and **Password:** your account on that system.
     - Leave them blank to visit as a guest. 👋
     - **User Name** shows `first last` as a hint when empty.
     - Passwords are masked in both Add and Edit System. Click the eye icon
       inside the password field to show or hide the value; reopening masks it again.
3. Click **OK**.

![Adding a system](docs/user-guide/images/address-add-system.png)

### Edit or delete a system

1. Click the system in the list. **Connect**, **Edit System** and **Delete System** appear once something is selected.
2. Choose what to do:
   - To change its details, click **Edit System**, make your changes, and click **OK**.
   - To remove it, click **Delete System**.
     The first remaining system is selected; if none remain, the list is empty.
     Your selection is retained when the list refreshes and that system still exists.

![Editing a system](docs/user-guide/images/address-edit-system.png)

### Connect

Select a system and click **Connect**. A new tab opens on the right with that system's name. You can be connected to several systems at once. Just switch tabs! 🛸🛸🛸

Connect is hidden for a system while its connection is active (or being established). It returns after
you disconnect or the connection is lost. A server accepts only one connection per registered user;
disconnect the existing session before signing in again. Guest connections are not affected.

If a system can't be reached, SubSpace tells you right away. Check the address, or ask the owner whether their system is turned on.

![A failed connection](docs/user-guide/images/client-connection-failed.png)

---

<a id="visiting-a-system"></a>

## 🛸 Visiting a System

Each connected system has its own tab. The top shows when you connected, your previous visit, and how long you've been online. The buttons along the bottom take you to everything the system offers:

**Disconnect · Welcome · Messaging · Chat · Notifications · List All Users · Files · Plug-ins**

![A system's welcome page](docs/user-guide/images/client-remote-welcome.png)

> 🏠 The **Administrator** tab is your *own* system. It can't be disconnected. It's home!

### The Welcome page

Click **Welcome** to see the system's front page: its banner, owner, description and news. Every system owner can design their own. (See [Design your Welcome page](#design-your-welcome-page).)

If the page has a **Welcome Feed**, cards show their full text, author, timestamp
and images right on the page. Expanded comments also show their authors and
timestamps. Older posts with no recorded author show **Unknown author**.
Cards and individual comments each have their own
thumbs-up and thumbs-down counts. Use the buttons to react with **Post to Feed**.
Click your current reaction again to remove it, or click the other thumb to switch.
**Show comments** reveals all comments, images, timestamps, and available
comment controls. Use the plus to post, the pencil to edit your own comment,
or the minus to remove it. Superadmins can remove any comment. Older comments
without a recorded author can only be removed by a superadmin.
Use **Refresh feed** to see newer activity.

When adding or editing a card, **Choose color** shows your ten most recent
distinct card colors on this device. Click a preset and confirm with **OK**
to reuse it. Canceling leaves the card color and recent colors unchanged.

### Visiting as a guest and requesting access 🙋

New to a system? Connect without a password, as a guest. Guests see just two things: **Welcome** and **Request Access**.

![What a guest sees](docs/user-guide/images/client-request-access-button.png)

1. Click **Request Access**.
2. Fill in **First Name**, **Last Name**, **eMail Address** and a friendly **Note to SysOp**.
3. Click **Submit**. Click **Reset** if you want to start over.
4. Wait for the owner to approve you. Then edit the address-book entry and add your login details.

After a successful submission, **Request Access** disappears for that connection and becomes available
again if you disconnect and reconnect as a guest. If submission fails, correct the form and try again.

![Requesting access](docs/user-guide/images/client-request-access.png)

### Disconnect

Click **Disconnect** to leave the system. Its tab closes. See you next time! 👋

---

<a id="messaging"></a>

## 💌 Messaging

Messaging is a message board. Conversations are grouped into **topics** (like "Movie Night" or "Telescopes"). Each topic holds **threads** of messages and replies.

Select a topic to browse its threads and see how many posts are available in each.
Select a post to read it in the card below, alongside the author's initial and the
post's position in the thread. Use **Browse** to hide the lists and give the
post more reading space. Unread items are still shown in bold.

![The messaging board](docs/user-guide/images/client-messaging.png)

### Create a topic

1. Click **Messaging**.
2. Click **New** under the topic list.
3. Type a **Name** and click **OK**.

Use **Edit** to rename a topic and **Remove** to delete one.

![Creating a topic](docs/user-guide/images/messaging-new-topic.png)

### Write a message

1. Select a topic.
2. Click **New Message**.
3. Fill in the message:
   - Type a **Title** and **Body**.
   - Choose **Recipients**. Use **Select All** or **Deselect All** for speed.
   - Tick **Private** if only the recipients should see it. 🤫
4. Click **Save**.

![Writing a message](docs/user-guide/images/messaging-new-message.png)

### Reply, edit or remove

Select a message, then click:

- **Reply** to answer it
- **Edit Message** to fix a typo
- **Remove Message** to remove it according to these rules:
  - For a private message, a named recipient removes only their own recipient entry. The message is deleted when its last recipient removes it.
  - A super-admin who is not a named recipient deletes the whole message and all recipient entries.
  - Only super-admins can remove public messages, whether or not they have named recipients. A super-admin who is a named recipient removes only their own entry unless it is the last one.

Removing a recipient entry does not hide a public message from the board; public messages remain visible until deleted. Private-message authors and super-admins can still see private messages they are no longer recipients of.

> 📬 **Never miss a message:** if someone adds you as a recipient, an alert pops up in **Notifications**.

---

<a id="chat"></a>

## 💬 Chat

Chat is for live, real-time conversation, like hanging out in the same room. 🛋️

![A chat room](docs/user-guide/images/client-chat.png)

### Start or join a room

1. Click **Chat**.
2. Either click **New Room** and give it a name, or pick a room from **Rooms** and click **Join Room**.
3. Type in the box at the bottom and click **Send**.

Each message appears in its own softly tinted bubble. Your messages are on the
right in the theme's accent color; everyone else's are on the left with a tint
for each sender. The sender and time are shown above each bubble.

### Invite friends

1. Click **Invite Users**.
2. Pick who should join.

They'll get an invitation in Notifications with **Join Chat Room** and **Ignore Invite** buttons.

![A chat invitation](docs/user-guide/images/client-chat-invitation.png)

### Remove a member

The room creator or a super-admin can select a member or invitee and click **Kick Selected User**.
This removes the user and revokes their invitation. Super-admins cannot be kicked. The control
is disabled when the server does not identify whether the selected user is a super-admin.
Update the server as well as the client to enforce these rules.

### Leave or delete

- **Leave Room:** step out of the room.
- **Delete Room:** remove a room you own; super-admins may delete any room. Connected
  participants and super-admins see the room disappear, including when maintenance deletes it.
  Update both the server and clients for live deletion updates.

> 📌 SubSpace remembers where you stopped reading in each room, even after you close the app.

---

<a id="notifications"></a>

## 🔔 Notifications

Notifications is your inbox for alerts, invitations and short notes.

### Read and manage notifications

1. Click a notification in the list to read it on the right.
2. Use the buttons:
   - **Delete notification** (icon button): throw it away.
   - **Mark unread** (icon button): save it for later.
   - **Refresh:** check for new ones.
   - **Approve** / **Reject:** answer an access request (system owners only).

### Send a notification

1. Click **New Notification**.
2. Tick the **Recipients**. Offline friends get it next time they log in. Use **Filter users...** to find someone fast.
3. Type a **Subject** and **Message**.
4. Click **Send**! 📨

![Writing a notification](docs/user-guide/images/notification-compose.png)

---

<a id="files"></a>

## 📁 Files

Share photos, documents, game saves and anything else with the community.

### Browse and download

1. Click **Files**.
2. **Double-click** a folder to open it. Click **Up** to go back.
3. Select a file and click **Download Selected File**. The progress bar shows how it's going. ⏳

![The files list](docs/user-guide/images/client-files-root.png)

![Inside a folder](docs/user-guide/images/client-files-games.png)

> 💡 Downloads go to the folder set as `download_path` in the `[files]` section of `application.properties`. SubSpace never overwrites a file you already have.

### Upload a file

1. Click **Upload File...**.
2. Click **Choose Local File...** and pick your file.
3. Add a friendly **Description**. This step is optional, but nice!
4. Click **Upload**.

![Uploading a file](docs/user-guide/images/files-upload-dialog.png)

> 🛡️ Uploads wait for the owner's approval before anyone else can see them. That keeps the system safe and family-friendly.

---

<a id="plug-ins-games-and-more"></a>

## 🧩 Plug-ins (Games and More!)

Plug-ins add brand-new features to a system. Click **Plug-ins** and pick one from the **Select a plugin...** menu.

![The plug-ins page](docs/user-guide/images/client-plugins.png)

- **Refresh Plug-ins:** check for plug-ins the system has added.
- **Install Client Module** and **Uninstall Client Module** require a Super Admin.
  They change only the module on this machine, not the server.

### 🗺️ Graffiti: a shared website directory

Keep a community list of favorite websites.

1. Fill in **Site URL**, **Name**, **IP**, **port** and **Description**.
2. Click **Add Site**.

Use **List All** to see every site, or **Search** to find one.

![The Graffiti plug-in](docs/user-guide/images/plugin-graffiti.png)

---

<a id="finding-people"></a>

## 🔎 Finding People

### List All Users

Click **List All Users** to see everyone on a system, when they last connected, and from where.
While the list is open, online status updates automatically as users connect and disconnect.
The list also refreshes every two seconds while visible, including when a server does not send
status updates.
The last successful connection time and address remain visible after logout and server restart;
users who have never connected may show **Never** and **Unknown**. Persistent connection
history requires an updated server.

![The user list](docs/user-guide/images/client-users.png)

Super admins can select online users and click **Force Offline...** to disconnect them. You cannot
force yourself or another super admin offline; a selection containing either disables the button.
Tick **Also ban** to prevent selected users from logging in again. These protections require an
updated server. 🚫

![Forcing a user offline](docs/user-guide/images/client-force-offline.png)

### User System Search

Looking for a friend somewhere in SubSpace?

1. Click the **User System Search** tab.
2. Type a name and click **Search**.
3. Click **Update Search Results** to refresh.

Results show where your friend can be found.

![Searching for a user](docs/user-guide/images/client-user-system-search.png)

---

<a id="running-your-own-system"></a>

## 👑 Running Your Own System: the Admin Panel

If you own a system, the **Admin** panel is your command deck. It has seven tabs.

### System: your system's identity

1. Fill in your system's name, description and info.
2. Add the system version, owner name, banner image and owner avatar.
   - Drag and drop images onto the banner or avatar.
   - Tick **Remove Image** to clear one.
3. Click **Submit**. ✅

![The System tab](docs/user-guide/images/admin-system.png)

<a id="design-your-welcome-page"></a>

### Design your Welcome page 🖼️

For a retro BBS-style starting point, open one of the standalone Electric Gypsy
designs in [tests/resources/welcome](tests/resources/welcome/), copy its HTML source into a
welcome asset with content type **HTMLContent**, and customize it in the editor.
Each file is an alternative complete page; the designs are not installed
automatically.

1. Click **Edit Welcome**.
2. Select **HTMLContent** and click **Open HTML Editor**, or type HTML directly in **Edit Welcome**.
3. In **Design**, drag elements from the alphabetical palette or double-click to append them.
   To add a link, drag **Anchor (`<a>`)** and edit its **Link URL**, **Content (HTML)**,
   **Link target**, or **Link relationship** in the property table. Welcome still opens
   web links in the default browser regardless of the HTML target.
   A right-pointing chevron expands an element inline; click the
   downward chevron to collapse it. You can keep multiple branches open, or use the
   Right and Left arrow keys on a selected element. On a complete page, expand
   **`<html>` → `<body>`** for page content or **`<head>`** for metadata.
   Double-click a palette item to append it to the selected expanded element or
   beside the selected leaf. Use the property table for attributes and inline
   styles, drag to reorder siblings, and resize supported blocks with their corner
   handle. Embedded and placeholder images appear as fitted thumbnails. Adding
   or replacing an image from disk embeds it as PNG data.
4. Use **Source** to edit the HTML directly, including comments and declarations.
   **Preview** shows what Welcome will render. Design and Preview use Qt rich text:
   they do not run scripts, implement browser forms or media playback, or download
   remote images. Embed images for reliable display. HTTP and HTTPS links open in
   your default web browser.
5. Click **Apply HTML** to return the source to **Edit Welcome** without
   publishing. Double-click a **placeholder** (like `{{Name}}`) to insert live
   values. Click **Submit** to publish. Use **Clear** to start fresh or **Delete**
   to remove the entry.

![The Welcome editor](docs/user-guide/images/welcome-editor.png)

To publish a feed as superadmin, select **Feed** as the content type, give it a
sequence number to place it among the other Welcome resources, and click
**Submit**. Only one feed is allowed. Use **Open Feed Editor** in Admin or
**Manage feed** on the Welcome page. Superadmins can also use **New card**,
**Edit card**, and **Delete card** directly on the Welcome page. Removing the
feed or changing its content type deletes its cards, images, comments, and reactions.

Use **Choose color** when adding or editing a card. Text switches to black or
white automatically for contrast with the selected background.

Cards and comments can each include up to three images. Use **Add images** to
attach local images; the client scales them to fit within 1024 × 1024 pixels and
stores them as PNGs, up to 512 KiB per image.

### Users: who's on board

Pick a user from the selector, then:

- Click **Edit User** to change them, or **New User** to add someone.
  1. Set their names and password.
  2. Set the flags you need: **Exclude from lookup**, **Banned** or **Black Listed**.
  3. Give them roles. Move roles between **Available** and **Assigned** with the arrow buttons.
- Click **Delete User** to remove someone.

![The Users tab](docs/user-guide/images/admin-users.png)

![Editing a user](docs/user-guide/images/admin-user-dialog.png)

> 🙋 **Approving access requests:** when a guest submits **Request Access**, the server saves a **Request for Access** notification for each non-banned account with an enabled superadmin role, even if they are offline. Open it in **Notifications** and click **Approve** or **Reject**. If no superadmin can receive the request, the guest sees an error instead of a confirmation.

### User Roles: what people can do

Roles are permission bundles, like "Member" or "Moderator".

Before approving access requests, choose an enabled, non-superadmin role in **Accepted user role**
and click **Save Accepted User Role**. It starts unset, including after a fresh installation; the
Admin window reminds you to choose one. You can dismiss the reminder, but approvals will fail
until a valid role is saved. If the role is disabled or deleted, select another. Existing users'
roles are not changed.

1. Click **New Role**, or select a role and click **Edit Role**.
2. Tick permissions in each group: Administration, Properties, Feeds, Messages, Users, Chat Rooms and Files.
3. Set time limits if you like.
4. Choose which plug-ins the role may use.
5. Save.

In **Feeds**, **Post to Feed** allows users to comment on and react to Welcome
feed cards. It does not grant card editing or change who can read Welcome.

Use **Delete Role** to remove one.

![The User Roles tab](docs/user-guide/images/admin-user-roles.png)

![Editing a role](docs/user-guide/images/admin-role-dialog.png)

### Role Authorization: fine-tuning

This tab connects each feature (a **Component** and **Action**) to the role permission that unlocks it.

1. Click **Add Row** to add a mapping.
2. Click **Save Changes**.

Most owners never need to touch this. It's here for power users. 🔧

![The Role Authorization tab](docs/user-guide/images/admin-role-authorization.png)

### Properties: system settings

This tab lists named settings (Id / Name / Value). Click **Add** to create a new one.

![The Properties tab](docs/user-guide/images/admin-properties.png)

### Plug-ins: install new features

1. Click **Install Server + Client** and choose a plug-in ZIP file.
   - Use **Install Client Only** when only this machine needs the matching module.
2. Restart your server and SubSpace when asked. 🔄
3. Click **Refresh Installed** to see the result.

To uninstall, click **Refresh Installed**, select the plug-in, and click
**Remove**. The default is **Server + Client** when both are installed. Choose
**Server Only** or **Client Only** to leave the other side and its data intact.

![Before installing plug-ins](docs/user-guide/images/admin-plugins-before.png)

![After installing plug-ins](docs/user-guide/images/admin-plugins-installed.png)

### Files: share and review

Click the round, light-blue **?** on **Admin > Files** for the import and upload review steps.

**Set up sharing:**

1. Type the folder path on the connected server, plus an optional Java **Exclude regex** (for example, `\.tmp$`).
2. Click **Import / Replace Catalog** to scan. If the preview has no downloadable files, check the folder and retry with the regex blank.
3. Review the list. Edit descriptions, use **New Entry** to add an entry, or **Remove Selected Entry** to drop one.
4. Click **Submit / Save Changes** to publish the displayed rows to **Client > Files**. Saving does not run another scan.

**Review uploads:**

1. Click **Load Settings / Review Queue**.
2. Set **Upload staging directory** to an existing, writable directory on the server. Use a sibling of the published root, not a folder inside it or a parent of it. Set **Chunk size**, click **Save Transfer Settings**, and wait for confirmation before uploading.
3. Select an upload and choose what to do:
   - **Download for Review:** check the file first.
   - **Approve / Move to Directory:** publish it.
   - **Delete Uploaded File:** say no thanks.

![The Files admin tab](docs/user-guide/images/admin-files.png)

---

<a id="system-status-and-housekeeping"></a>

## 🧹 System Status and Housekeeping

The **Main / System Status** panel is your mission-control readout: who's connected, totals, files and transfers.
**Server version** shows the server's build version (read-only).

> ⚠️ **Incompatible server version?** The UI checks the server's version before logging on. The first two
> numbers (major and minor, e.g. `0.40` in `0.40.2`) must match the UI's. If they don't, the UI won't connect
> and shows a message naming both versions — install a matching SubSpace server or UI.

### Network Messages 🕵️

Curious what's happening under the hood?

1. Click **Network Messages**.
2. Explore the traffic:
   - **Search** to find a message.
   - Filter by **Incoming**, **Outgoing** or matched **Req/Resp** pairs.
   - **Decode Fields** to show readable details.
   - **Export** to save what you see.

![Network messages](docs/user-guide/images/main-network-messages.png)

![Decoded message fields](docs/user-guide/images/main-network-messages-fields.png)

### Compact Database

Clean out old, quiet chat rooms. This is available to super-admins.

1. Click **Compact Database**.
2. Confirm. Rooms with no messages for 30 days (you can change this number) are removed.

![Confirming the compact](docs/user-guide/images/main-compact-confirm.png)

![Compact finished](docs/user-guide/images/main-compact-done.png)

---

<a id="make-it-yours"></a>

## 🎨 Make It Yours: Themes and the Theme Builder

### Pick a built-in theme

SubSpace uses the **System** theme (`system`) unless you choose another one. It looks just
like your other apps: native buttons and lists, your accent color, and Light or Dark mode.
Switch your computer between Light and Dark and SubSpace follows along right away. 🖥️

It also comes with eight color themes:

**Aurora** pairs dark navy surfaces with brighter borders and violet selections.
Cyan links, pink unread alerts, and mint outgoing messages are easy to tell apart.

| Aurora 🌌 | Dark 🌑 | Light ☀️ |
|---|---|---|
| ![Aurora theme](docs/user-guide/images/theme-aurora.png) | ![Dark theme](docs/user-guide/images/theme-dark.png) | ![Light theme](docs/user-guide/images/theme-light.png) |
| **Colorful 🍭** | **Earthy 🌿** | **Brown 🍫** |
| ![Colorful theme](docs/user-guide/images/theme-colorful.png) | ![Earthy theme](docs/user-guide/images/theme-earthy.png) | ![Brown theme](docs/user-guide/images/theme-brown.png) |

- **Cyberpunk** (`cyberpunk`): dark plum, electric yellow selections, and magenta and cyan accents.
- **Tokyo Night** (`tokyo_night`): midnight blue, periwinkle selections, and soft lavender text.

To switch themes:

1. Open `application.properties` in any text editor.
2. Find the `[appearance]` section and set the theme name:

   ```ini
   [appearance]
   color_scheme = aurora
   ```

3. Save the file and restart SubSpace. ✨

To go back to your computer's look, set `color_scheme = system`.

### Build your own theme with the Theme Builder 🖌️

The Theme Builder runs in a terminal window and is completely keyboard-driven. Start it with:

```
python SubSpace_Theme_Builder.py
```

**Step 1: Browse the themes.** Use **↑/↓** (or **j/k**) to move. Press **Tab** to preview the selected theme and **?** for help.

![Theme list](docs/user-guide/images/tb-list.png)

![Theme preview](docs/user-guide/images/tb-preview.png)

![Theme Builder help](docs/user-guide/images/tb-help.png)

**Step 2: Make a new theme.** Press **n** and type a name, like "sunset". It starts as a copy of the selected theme. 🌅

![Naming a new theme](docs/user-guide/images/tb-new-prompt.png)

**Step 3: Tweak the colors.** Each of the 23 colors has a live preview.

- Press **Enter** to type an exact color like `#FF8800`.
- Nudge colors with **r/R** (red), **g/G** (green) and **b/B** (blue).
- Press **u** to undo.

![The theme editor](docs/user-guide/images/tb-editor.png)

![Adjusting a color](docs/user-guide/images/tb-editor-tweak.png)

![Typing an exact color](docs/user-guide/images/tb-edit-color.png)

**Step 4: Save and switch on.**

- **s** saves the theme.
- **a** saves it under a new name.
- **i** saves it *and* makes it your active theme.
- **o** (from the theme list) switches back to the System theme.

Restart SubSpace to see your masterpiece! 🎉

![Activating a theme](docs/user-guide/images/tb-activate.png)

![Theme activated](docs/user-guide/images/tb-activated.png)

### More ways to customize 🧰

- 🎨 **Pick your look:** **Settings…** offers Aurora, Cyberpunk, Tokyo Night, or System (follows macOS Light/Dark).
- 🙂 **Set your avatar:** **Settings… ▸ Profile** lets each registered user choose or remove their picture.
- 🖼️ **Design your Welcome page:** use the Welcome editor and live placeholders.
- 🧩 **Add plug-ins:** add games and tools from **Admin > Plug-ins**.
- 🔐 **Shape your community:** use roles and permissions to decide exactly who can do what.
- ⏱️ **Tune the timers:** change these in `application.properties`:
  - how often status refreshes (`[system_status] refresh_interval_seconds`)
  - how often new messages are checked (`[messaging] poll_interval_seconds`)
  - how long quiet chat rooms are kept (`[maintenance] chat_room_retention_days`)

---

<a id="troubleshooting-and-faq"></a>

## 🆘 Troubleshooting and FAQ

**A button I expected is missing! 😕**
That's on purpose. SubSpace hides buttons for features the system doesn't offer or your account can't use. Ask the system owner for more access. Guests only see **Welcome** and **Request Access**.

**"Connection failed" when I click Connect.**
Check the address and port in **Edit System**. Make sure the system's owner has their server running.

**My login doesn't work.**
Edit the system entry and re-type your User Id, User Name and Password carefully.

**I uploaded a file but nobody can see it.**
That's normal! The owner has to approve it in **Admin > Files** first.

**Downloads don't work.**
Make sure `download_path` in the `[files]` section of `application.properties` points to a folder that exists.

**My new theme didn't appear.**
Restart SubSpace after activating it. Check that `color_scheme` matches the theme's name.

**I installed a plug-in but can't see it.**
Restart the server and SubSpace, then click **Refresh Plug-ins**. Also check that your role is allowed to use it in **Admin > User Roles**.

---

**Who made SubSpace, and can I share it? 📜**
SubSpace was created by Michael C Snavely, Sr. It is free software under the GNU General Public License version 3, with a few extra terms:

- Keep the original author's credit.
- Mark any changed version as modified.
- Don't use the SubSpace name or logos.

See **Help ▸ About** and the `LICENSE` and `NOTICE` files.

---

🌟 **That's it! You're now a certified SubSpace navigator.** Go build your clubhouse, invite your crew, and have fun out there among the stars. 🚀✨
