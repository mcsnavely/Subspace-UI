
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
* brew install pyqt5 (or: pip3 install pyqt5)
* install pycryptodome — do NOT install the plain `crypto` package

## Pip Packages

Install all dependencies at once:

```
pip3 install -r requirements.txt
```

Or individually:
* pip3 install pyqt5
* pip3 install cryptography
* pip3 install pycryptodome
* pip3 install pytest
* pip3 install pytest-qt
* pip3 install pipreqs

## Tips
* Window positions and sizes are remembered between runs (in the platform's `QSettings` store under
  `SubSpace/SubSpace-UI`, group `WindowPlacement`). If a saved position no longer fits on any connected screen, the
  window is centered on the primary screen instead. Delete that group to reset all window placements.
* If you get connection reset by peer errors, it could be due to a JSON parse error (like it needs double quotes around name.)

