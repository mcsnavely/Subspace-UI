#!/bin/sh

echo "Testing..."
pip3 install pyqt5
pip3 install cryptography
pip3 install pycryptodome
pip3 install pytest
pip3 install pytest-mock
pip3 install pytest_qt
pip3 install buffer
pip3 install pipreqs
pip3 install flaky

python3 -m pytest ./tests/controller
python3 -m pytest ./tests/services
python3 -m pytest ./tests/tools
python3 -m pytest ./tests/view
python3 -m pytest ./tests/test_*.py
