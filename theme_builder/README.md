# SubSpace Theme Builder

A stand-alone PyQt application for building, editing and installing color
themes for the SubSpace desktop client. It includes a color picker and a live
sample client window styled with all 23 theme colors.

## Contents

- [Quick start](#quick-start)
- [Using the editor](#using-the-editor)
- [What the preview shows](#what-the-preview-shows)
- [Theme colors](#theme-colors)
- [Where themes are stored](#where-themes-are-stored)
- [Installing and activating a theme](#installing-and-activating-a-theme)
- [Command-line options](#command-line-options)
- [Theme file format](#theme-file-format)
- [Display requirements and color accuracy](#display-requirements-and-color-accuracy)
- [Logging](#logging)
- [Troubleshooting](#troubleshooting)
- [Packaging](#packaging)
- [Development and tests](#development-and-tests)

## Quick start

### Installed SubSpace (from the installer)

The installer places `SubSpace-theme-builder` beside `SubSpace-client`. These
examples assume you installed to `$HOME/SubSpace`:

```sh
cd "$HOME/SubSpace"
./SubSpace-theme-builder
```

### From the source checkout

Install the project's Python dependencies, including PyQt6, then start the
graphical application (Python 3.11 or newer on macOS or Linux):

```sh
cd /path/to/Subspace-UI
python -m pip install -r requirements.txt
python SubSpace_Theme_Builder.py
```

## Using the editor

The window shows the theme selector and all 23 colors on the left, with a live
sample client window on the right. Select a theme to preview or edit it; the
sample updates immediately whenever a color changes.

1. Select an existing theme to use as a starting point.
2. Choose **New**, then enter a name such as `ocean`.
3. Select a color and either enter its `#RRGGBB` value or choose **Pick…** to
   open the native color dialog. **Undo color** restores that color's last
   saved value.
4. Choose **Save** (or **Save As…**) to write the theme.
5. Choose **Activate** to select it in the client properties, then restart
   `SubSpace-client`.

**Help ▸ About SubSpace Theme Builder** shows the version, copyright, author and
license. In the retained terminal interface, press `A` (`?` lists all keys).

**Use System Theme** selects the built-in `system` theme instead, which gives
the client the operating system's native look and follows its Light and Dark
appearance. It has no colors to edit, so it is not in the theme selector, and
the name `system` cannot be used for a saved theme. The active theme label
shows when it is in use.

The editor marks unsaved changes in the **Save** button and asks before
discarding them when switching themes, reloading or closing. Theme names may
contain only letters, digits, `-` and `_`. Creating a theme with an existing
name is refused; **Save As…** asks before overwriting an existing theme.
**Reload** discovers theme files copied into the theme folder while the
application is open.

## What the preview shows

The preview is a mock SubSpace dashboard. Each component is drawn with the
same colors the Qt client uses for it:

| Mock component | Colors |
| --- | --- |
| Title and labels | `window_text` on `window` |
| Selected button and selected tab (`Welcome`, `Chat`) | `highlighted_text` on `highlight` |
| Normal buttons and tabs, table header | `button_text` on `button` |
| Button with an unread alert (`Alerts*`) | `attention` on `button` |
| Selected button with an unread alert (`Chat*`) | `attention_selected` on `highlight` |
| Disabled button and entry (`Admin`, `Disabled:`) | `disabled_text` |
| Separators and tooltip border | `mid` |
| Search entry | `text` on `base` |
| File table rows | `text` on `base` / `alternate_base`; selected row uses `highlight` |
| Links | `link` and `link_visited` |
| `! Server offline` warning | `bright_text` |
| Tooltip | `tooltip_text` on `tooltip_base` |
| Network log | incoming `attention`, outgoing (and `[ Connected ]`) `outgoing` on `base` |
| 3D bevel panel | `light`, `midlight`, `button`, `dark` and `shadow` |

## Theme colors

| Key | Used for |
| --- | --- |
| `window` | Window and panel background |
| `window_text` | Labels and general text |
| `base` | Entry, list and table background |
| `alternate_base` | Alternating list and table rows |
| `text` | Entry, list and table text |
| `button` | Button and tab background |
| `button_text` | Button and tab text |
| `highlight` | Selection and active tab background |
| `highlighted_text` | Selected item text |
| `tooltip_base` | Tooltip background |
| `tooltip_text` | Tooltip text |
| `link` | Hyperlinks |
| `link_visited` | Visited hyperlinks |
| `light` | Bevel highlight edge |
| `midlight` | Bevel, between `light` and `button` |
| `mid` | Borders, separators and disabled selection |
| `dark` | Bevel shadow edge |
| `shadow` | Darkest drop shadow |
| `bright_text` | High-contrast warning text |
| `disabled_text` | Disabled text |
| `attention` | Unread alerts and incoming network messages |
| `attention_selected` | Unread alert on a selected button |
| `outgoing` | Outgoing network messages |

The Qt client also derives slightly tinted dashboard panel backgrounds from
`window`, so those are not separate theme colors.

## Where themes are stored

The tool reads themes from two folders, in this order:

1. **Installed themes** (writable): `color_scheme/` beside the executable, for
   example `$HOME/SubSpace/color_scheme/`. When running from source this is the
   repository's `color_scheme/` folder.
2. **Bundled themes** (read-only): the `aurora`, `brown`, `colorful`, `cyberpunk`,
   `dark`, `earthy`, `light`, and `tokyo_night` themes embedded in the executable. These are labelled
   `built-in`.

When both folders contain a theme with the same name, the installed one wins.
The SubSpace client uses exactly the same search order, so:

- Saving always writes to the installed themes folder.
- Editing a built-in theme and saving it under its own name creates an
  installed override. The bundled original is untouched; delete the installed
  file (for example `$HOME/SubSpace/color_scheme/brown.properties`) to return to
  it.

When running from source, the installed and bundled folders are the same, so
saved themes go directly into the repository's `color_scheme/` folder. Those
themes are then included in the next installer build.

## Installing and activating a theme

Saving a theme installs it: the file is written to the installed themes folder,
where the client can find it. Activating it selects it for the client by
setting this entry in `application.properties`:

```ini
[appearance]
color_scheme = ocean
```

Activation changes only that line. All other settings and comments are kept,
an `[appearance]` section is added if missing, and the file's permissions are
preserved. The client reads its theme at startup, so restart `SubSpace-client`
after activating. New installations use `system`, and the installer wizard
uses the `system` look too; the SubSpace Server menu-bar app uses the native
macOS appearance.

To share a theme, copy its `.properties` file into another installation's
`color_scheme/` folder, then activate it there with the tool (press **r** to
reload if it is already open) or by editing `application.properties`.

## Command-line options

```text
SubSpace-theme-builder [--config PATH] [--theme-dir PATH] [--log-file PATH] [--list]
```

| Option | Default | Purpose |
| --- | --- | --- |
| `--config PATH` | `application.properties` beside the executable | Client properties updated when activating a theme |
| `--theme-dir PATH` | `color_scheme/` beside the executable | Writable folder where themes are saved |
| `--log-file PATH` | `theme-builder.log` beside `--config` | Log file |
| `--list` | | Print `name`, flags and path for each theme, tab-separated, then exit. The first line is always the built-in `system` theme. |

`--list` does not need an interactive terminal, so it is suitable for scripts:

```sh
./SubSpace-theme-builder --list
```

```text
system	built-in	(operating system)
aurora	built-in	/…/color_scheme/aurora.properties
brown	active,built-in	/…/color_scheme/brown.properties
ocean	installed	/Users/me/SubSpace/color_scheme/ocean.properties
```

If you start the client with a custom `--config`, pass the same file to the
theme builder so activation updates the right properties. Themes are still
looked up beside the client executable.

## Theme file format

A theme is a UTF-8 file named `<name>.properties` with a single `[colors]`
section that defines all 23 keys as `#RRGGBB` values:

```ini
[colors]
window = #0c0f1a
window_text = #eef3ff
base = #07090f
...
outgoing = #6ff2c7
```

The tool always writes the keys in the canonical order shown in
[Theme colors](#theme-colors), with lowercase hex values. Files are written
atomically, so an interrupted save never leaves a partial theme. A file that is
missing a key or has an invalid value is listed but cannot be previewed or
edited; the status bar explains the problem. The client refuses to start with
such a theme selected.

## Display requirements and color accuracy

The application requires a graphical desktop supported by PyQt6. The preview
uses the exact `#RRGGBB` values saved to the theme file; subtle rendering
differences can still vary with the platform's Qt style. The installer and tool
support macOS and Linux.

## Logging

Events such as starting and closing the tool, loading, saving and activating
themes, and failures are logged to `theme-builder.log` (see `--log-file`).
Logs are written to a file rather than displayed in the application.

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| The application does not open | Run it in a graphical desktop session; use `--list` for scripts. |
| Preview colors look slightly different in the client | The editor and client use the same color values, but Qt platform styles may render them differently. |
| `Could not save … Permission denied` | Make the installed `color_scheme/` folder writable, or pass a writable `--theme-dir`. |
| `Could not activate … Application properties file not found` | Pass the client's properties with `--config`. |
| `Cannot load <name>` | Fix or remove the reported invalid theme file, then choose **Reload**. |
| Client still shows the old theme | Restart `SubSpace-client`; it reads the theme at startup. |

## Packaging

`python -m installer.build` freezes this tool with PyInstaller into the
stand-alone executable `SubSpace-theme-builder`, bundling the built-in themes,
and embeds it in the installer as `theme-builder.zip`. The installer extracts it
beside `SubSpace-client` and creates an empty `color_scheme/` folder for
installed themes. `--verify-bundle` also checks that the embedded theme builder
starts and lists its bundled themes. The tool's source and this README are
included in the installed `ui/` source folder, and this README is shipped in the
versioned release ZIP as `THEME_BUILDER.md`. See
[installer/README.md](../installer/README.md) for build instructions.

## Development and tests

| Module | Responsibility |
| --- | --- |
| `SubSpace_Theme_Builder.py` | Command line, logging setup and startup |
| `theme_builder/app.py` | PyQt editor, color picker and live sample client preview |
| `theme_builder/workspace.py` | Theme workspace (list, load, save, activate) and the edited draft |
| `theme_builder/terminal_app.py` | Retained terminal interface and its compatibility tests |
| `theme_builder/preview.py` | Terminal preview used by the retained terminal interface |
| `theme_builder/terminal_colors.py` | Terminal color conversion used by the retained interface |
| `utils/theme_files.py` | Qt-free theme file format, search order and activation, shared with the client |

Run the tests from the repository root:

```sh
QT_QPA_PLATFORM=offscreen ./.venv/bin/python -m pytest tests/theme_builder tests/test_theme_files.py tests/test_color_scheme.py
```

`tests/theme_builder/test_end_to_end.py` exercises the GUI workflow to create,
edit, save and activate a theme, then checks that the Qt client loads the saved
theme. The theme builder is a standalone local UI/file workflow, so it does not
use the live server harness.
