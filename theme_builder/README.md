# SubSpace Theme Builder

A stand-alone, terminal (curses) tool for building, editing and installing
color themes for the SubSpace desktop client. It shows a live preview of a mock
SubSpace screen that uses every theme color, so you can see a change before
saving it.

The theme builder does not need Qt, a graphical desktop or a running server.
It works over SSH and in any terminal that supports curses (macOS Terminal,
iTerm2, GNOME Terminal, Konsole, xterm, tmux, screen and so on).

## Contents

- [Quick start](#quick-start)
- [Screens and keys](#screens-and-keys)
- [What the preview shows](#what-the-preview-shows)
- [Theme colors](#theme-colors)
- [Where themes are stored](#where-themes-are-stored)
- [Installing and activating a theme](#installing-and-activating-a-theme)
- [Command-line options](#command-line-options)
- [Theme file format](#theme-file-format)
- [Terminal requirements and color accuracy](#terminal-requirements-and-color-accuracy)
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

The tool uses only the Python standard library (Python 3.11 or newer on macOS
or Linux):

```sh
cd /path/to/SubSpace-UI-Quick-and-Dirty
python SubSpace_Theme_Builder.py
```

### Create a theme in five steps

1. Use **Up/Down** to choose an existing theme to start from. The preview on
   the right changes as you move.
2. Press **n**, type a name such as `ocean`, and press **Enter**.
3. Use **Up/Down** to select a color. Every preview component using that color
   is underlined. Press **Enter** to type a `#RRGGBB` value, or use
   **r/R**, **g/G** and **b/B** to nudge the red, green or blue channel.
4. Press **s** to save the theme.
5. Press **i** to save the theme and make it the client's active theme, then
   restart `SubSpace-client`.

To change an existing theme instead, select it in the list and press **Enter**.

## Screens and keys

The screen is divided into a list on the left, a preview on the right, a status
line showing messages and prompts, and a key-hint line at the bottom. On
terminals narrower than 100 columns only one of the list and preview is shown
at a time; press **Tab** to switch between them. Press **?** at any time for
in-app help.

### Theme list

The theme list shows every theme the tool can find. Labels mark the theme
currently selected in the client properties (`active`) and read-only themes
bundled with SubSpace (`built-in`).

| Key | Action |
| --- | --- |
| Up/Down, `k`/`j` | Select a theme; the preview follows the selection |
| Enter, `e` | Edit the selected theme |
| `n` | Create a new theme starting from the selected theme's colors |
| `i` | Activate the selected theme in the client properties |
| `r` | Reload themes from disk (for example after copying files in) |
| Tab | Toggle between list and preview on narrow terminals |
| `?` | Show or hide help |
| `q`, Esc | Quit |

### Theme editor

The editor lists all 23 theme colors with their hex value and a color swatch.
A `*` marks colors changed since the last save, and the title shows
`(unsaved)` while there are unsaved changes. The line below the list describes
where the selected color is used.

| Key | Action |
| --- | --- |
| Up/Down, `k`/`j` | Select a color; preview components using it are underlined |
| Enter, `e` | Type a new `#RRGGBB` value (Esc cancels) |
| `r` / `R` | Decrease / increase red by 8 |
| `g` / `G` | Decrease / increase green by 8 |
| `b` / `B` | Decrease / increase blue by 8 |
| `u` | Undo changes to the selected color (back to the last saved value) |
| `s` | Save under the current name |
| `a` | Save as a different name |
| `i` | Save, then activate the theme in the client properties |
| Tab | Toggle between list and preview on narrow terminals |
| `?` | Show or hide help |
| `q`, Esc | Return to the theme list (asks before discarding unsaved changes) |

Prompts appear on the status line. Type the value, press **Enter** to accept or
**Esc** to cancel; **Backspace** deletes. Confirmation prompts accept `y`; any
other key answers no.

Theme names may contain only letters, digits, `-` and `_`. Creating a new theme
with the name of an existing theme is refused; edit that theme instead. Saving
under another existing name with **a** asks before overwriting it.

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
2. **Bundled themes** (read-only): the `aurora`, `brown`, `colorful`, `dark`,
   `earthy` and `light` themes embedded in the executable. These are labelled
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
after activating. The server launcher (`SubSpace-client --server`) uses the
same active theme; the installer wizard always uses `brown`.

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
| `--list` | | Print `name`, flags and path for each theme, tab-separated, then exit |

`--list` does not need an interactive terminal, so it is suitable for scripts:

```sh
./SubSpace-theme-builder --list
```

```text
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
edited; the status line explains the problem. The client refuses to start with
such a theme selected.

## Terminal requirements and color accuracy

- Minimum terminal size: 60 columns × 16 rows. At least 100 × 25 shows the
  list and the full preview side by side.
- Best results come from a 256-color terminal (`TERM=xterm-256color`, the
  default in most modern terminals). With 8 or 16 colors the preview uses the
  nearest basic colors. Without color support the tool still edits and saves
  themes, but the preview is monochrome.
- The preview **approximates** each color with the nearest color the terminal
  can show. The `#RRGGBB` values saved to the file, and used by the client, are
  always exact. Check subtle differences in the client itself.
- On Windows, use WSL; the installer and tool support macOS and Linux.

## Logging

Events such as starting and closing the tool, loading, saving and activating
themes, and failures are logged to `theme-builder.log` (see `--log-file`). The
log never contains client credentials. Logs are written to a file rather than
the terminal so they do not disturb the curses screen.

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| `the interactive theme builder needs a terminal` | Run it in a terminal, not with redirected input/output. Use `--list` in scripts. |
| `Enlarge the terminal to at least 60x16.` | Resize the window, or press `q` to quit. |
| Preview is monochrome | Use a color terminal, e.g. `TERM=xterm-256color ./SubSpace-theme-builder`. |
| Preview colors look slightly off | Expected in 8/16/256-color terminals; saved values are exact. |
| Arrow keys type letters or Esc is slow | Check `TERM` matches your terminal; `ESCDELAY` defaults to 25 ms. |
| `Could not save … Permission denied` | Make the installed `color_scheme/` folder writable, or pass a writable `--theme-dir`. |
| `Could not activate … Application properties file not found` | Pass the client's properties with `--config`. |
| `Cannot load <name>` | Fix or remove the reported invalid theme file. |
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
| `theme_builder/app.py` | Curses screens, key handling, prompts and layout |
| `theme_builder/preview.py` | Mock SubSpace screen that uses every theme color |
| `theme_builder/terminal_colors.py` | Nearest terminal color and color-pair allocation |
| `theme_builder/workspace.py` | Theme workspace (list, load, save, activate) and the edited draft |
| `utils/theme_files.py` | Qt-free theme file format, search order and activation, shared with the client |

Run the tests from the repository root:

```sh
QT_QPA_PLATFORM=offscreen ./.venv/bin/python -m pytest tests/theme_builder tests/test_theme_files.py tests/test_color_scheme.py
```

`tests/theme_builder/test_end_to_end.py` starts the real tool in a
pseudo-terminal and drives it with key presses to create, edit, save and
activate a theme, then checks that the Qt client loads the saved theme.
