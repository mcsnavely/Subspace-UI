
## Connectivity
Peer-to-Peer (P2P) in all cases.  While private connections will search to connect thru contacts sharing the same name
across multiple instances (if the saved IP in the contact doesn't work), Some instances may choose to serve only as 
public directories where users can auto connect once they are on-line.  

## Run Application
Main class to run: 

```
SubSpace_Gui_Main.py
```

to run all tests from command line:

```
python -m pytest tests/
```

to generate a file containing all dependencies:

```
pipreqs --force ./
```

## Setup
* brew install pyqt
* install pycryptodome instead of crypto

## Pip Packages
* pip install pyqt5
* pip install cryptography
* pip install pycryptodome
* pip install pytest
* pip install pytest-mock
* pip install pytest-qt
* pip install buffer
* pip install pipreqs
* pip install flaky

DO NOT INSTALL buffer-alpaca

## Tips
* If you get connection reset by peer errors, it could be due to a JSON parse error (like it needs double quotes around name.)

