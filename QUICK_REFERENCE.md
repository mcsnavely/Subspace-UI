# SubSpace UI - Developer Quick Reference

Quick lookup guide for SubSpace UI developers. End users should read the [User Guide](USER_GUIDE.md).

## Project Structure at a Glance

```
controller/          → Business logic (Controllers + Services)
  ├── *_controller.py
  ├── services/      → Network & domain services
  │   ├── base_service.py
  │   ├── network_service.py
  │   └── messaging/  → SocketMonitor, MessageMatcher
  └── data_transfer_objects/

model/              → Data models (no logic)

view/               → PyQt6 UI components
  └── custom_ui_components/
      ├── main_control_bar.py
      ├── admin/, notifications/, remote_client/

tests/              → Unit & integration tests
  ├── view/, controller/, services/
  └── tools/        → Mock server, test utilities
```

## Quick Commands

```bash
# Run application
python3 SubSpace_Gui_Main.py

# Run all tests
python3 -m pytest tests/

# Run specific test suite
python3 -m pytest tests/view/
python3 -m pytest tests/services/

# Run single test
python3 -m pytest tests/view/test_welcome_widget.py::TestWelcomeWidget::test_name

# Run tests with output
python3 -m pytest -v tests/

# Check test coverage
python3 -m pytest --cov=controller --cov=view tests/
```

## Common Code Patterns

### Creating a Service

```python
from controller.services.base_service import BaseService

class MyService(BaseService):
    def __init__(self, network_service):
        super().__init__(network_service)
    
    def fetch_data(self):
        # Use self._local_network to send/receive
        self._local_network.send_object({...})
```

### Listening for Messages

```python
from controller.services.messaging.MessageMatcher import MessageMatcherBuilder

# decode_message=False: raw message bytes are JSON (most common)
# decode_message=True:  raw bytes are Base64-encoded JSON
matcher = MessageMatcherBuilder(False) \
    .having("processingKey", "key_value") \
    .having("originator", "ComponentName") \
    .build()

self._local_network.add_message_listener(matcher, self.on_message)

def on_message(self, message_bytes):
    data = json.loads(message_bytes.decode('utf-8'))
    # Process...
```

### Creating a Controller

```python
class MyController:
    def __init__(self, service):
        self.__service = service
    
    def action(self):
        return self.__service.method()
```

### Creating UI Component (PyQt6)

```python
from PyQt6 import QtWidgets, QtCore

class MyWidget(QtWidgets.QWidget):
    def __init__(self, context):
        super().__init__()
        self.__controller = context.get_controller("controller_name")
        self.setup_ui()
    
    def setup_ui(self):
        layout = QtWidgets.QVBoxLayout()
        button = QtWidgets.QPushButton("Click Me")
        button.clicked.connect(self.on_click)
        layout.addWidget(button)
        self.setLayout(layout)
    
    def on_click(self):
        self.__controller.action()
```

### Writing Tests

```python
import pytest
from PyQt6.QtWidgets import QMainWindow
from pytestqt.qtbot import QtBot
from tests.base_server_test_with_ui import BaseServerTestWithUi

class TestMyFeature(BaseServerTestWithUi):
    def test_something(self, qtbot: QtBot):
        # Setup
        widget = create_widget()
        
        # Act
        qtbot.mouseClick(widget.button, QtCore.Qt.MouseButton.LeftButton)
        qtbot.wait(100)
        
        # Assert
        assert widget.result == expected
```

## Key Classes

| Class | Location | Purpose |
|-------|----------|---------|
| `ApplicationContext` | `application_context.py` | DI container, initializes all services/controllers |
| `UiMainWindow` | `view/custom_ui_components/main_control_bar.py` | Main UI window |
| `MainController` | `controller/main_controller.py` | Session management |
| `EventController` | `controller/event_controller.py` | Event routing |
| `NetworkService` | `controller/services/network_service.py` | TCP communication |
| `SocketMonitor` | `controller/services/messaging/SocketMonitor.py` | Async socket listener |
| `MessageMatcher` | `controller/services/messaging/MessageMatcher.py` | Pattern-based routing |
| `BaseService` | `controller/services/base_service.py` | Service base class |
| `SessionFactory` | `controller/services/session/session_factory.py` | Session management |

## Important Methods

### ApplicationContext
```python
from config import load_config

# Defaults — host, port, encryption and credentials from application.properties [connection]
context = ApplicationContext(config=load_config())

# Override host/port
context = ApplicationContext(host="192.168.1.10", port=1776, config=load_config())

context.get_service("network_service")
context.get_controller("main_controller")
context.get_local_session()
context.close()  # Cleanup / teardown (resets SessionFactory singleton)
```

### NetworkService
```python
network.connect(address, port)
network.login(req_id, user_id, user_name, password)
network.send_object(dict_obj)
network.send_string(str_message)
network.send_bytes(bytes_message)
network.add_message_listener(matcher, callback, is_transient=False)
network.close()
```

### SocketMonitor (via NetworkService / internal)
```python
monitor.add_listener(matcher, listener_callback, is_transient)  # is_transient is required here
monitor.listen()                  # starts daemon thread
monitor.stop_listening()          # graceful shutdown (joins thread)
monitor.get_undelivered_messages()  # inspect queued messages
monitor.set_socket(sock)          # replace socket (used after connect)
```

### MessageCreator
```python
# Simple message to a named component
MessageCreator.create_socket_message(request_id, target_key, target_action, payload_str)

# Same but includes originalRequestId for reply correlation
MessageCreator.create_socket_message_extended(original_request_id, request_id, target_key, target_action, payload_str)

# Get available services for a user
MessageCreator.create_get_available_services_message(session_id, user_id)
```

### MessageMatcherBuilder
```python
# First argument: decode_message
#   False = raw bytes are JSON  (most services)
#   True  = raw bytes are Base64-encoded JSON
matcher = MessageMatcherBuilder(False) \
    .having("field_name", "value") \
    .having("nested.path", "value") \
    .build()

# Decode a Base64 field before matching
matcher = MessageMatcherBuilder(False) \
    .decode_and_unmarshal("payload") \
    .having("payload.someKey", "someValue") \
    .build()
```

## Signal/Slot Pattern

```python
# Emit signal
self.my_signal.emit(data)

# Connect signal
self.model.state_changed.connect(self.on_state_changed)

# Slot method (receives signal)
def on_state_changed(self, data):
    # Handle signal
    pass
```

## Common Imports

```python
# PyQt6
from PyQt6 import QtWidgets, QtCore, QtGui
from PyQt6.QtCore import pyqtSignal, QObject, QThread

# Application
from application_context import ApplicationContext
from controller.services.base_service import BaseService
from controller.services.messaging.MessageMatcher import MessageMatcherBuilder

# Utilities
import json
import logging
from utils.utilities import decode_and_parse
```

## File Naming Conventions

```
Services:        *_service.py
Controllers:     *_controller.py
UI Components:   *_widget.py or *_window.py or *_dialog.py
Models:          *_model.py
Tests:           test_*.py
```

## Key Configuration Points

**Externalized in `application.properties`** (see `application.properties.example` and `config.py`)
- `[connection]`: `host`, `port`, `use_encryption`, `user_id`, `user_name`, `password`
- `[server]`: `jar_path`
- `[system_status]`: `refresh_interval_seconds`
- `[messaging]`: `poll_interval_seconds`
- `[maintenance]`: `chat_room_retention_days`
- `[logging]`: `max_size_bytes`
- `[appearance]`: `color_scheme`

The main window is a unified macOS-style window (default 1280x860, main_control_bar.py); minimizing shows a status ribbon.

**Should Add Configuration For**
- Logging levels
- Network timeouts
- Message queue size limits

## Debugging Tips

**Use Logging Instead of Print Statements** ✅
```python
# ✅ RECOMMENDED
import logging
logger = logging.getLogger(__name__)
logger.debug("Debug message")
logger.info("Info message")
logger.warning("Warning message")
logger.error("Error message", exc_info=True)

# ❌ DEPRECATED - avoid new print() calls (some remain, e.g. base_tcp_service.py, Protocol.py)
print("This is bad practice")
```

**Other Debugging Tools**:
```python
# Print JSON nicely
import json
print(json.dumps(obj, indent=2))

# Check message format
print(f"Message type: {type(msg)}")
print(f"Decoded: {msg.decode('utf-8')}")

# Inspect object attributes
print(vars(obj))

# Breakpoint in PyCharm
breakpoint()  # or use debugger

# Wait in tests
qtbot.wait(1000)  # milliseconds
qtbot.waitUntil(lambda: condition_true)
```
```

## Common Errors & Solutions

| Error | Cause | Solution |
|-------|-------|----------|
| `ConnectionRefusedError` | Server not running | Start the SubSpace server at the `host`:`port` set in `[connection]` |
| `json.JSONDecodeError` | Invalid JSON received | Check message format, ensure double quotes |
| `AttributeError: 'NoneType' object` | Listener not registered | Check MessageMatcher pattern matches |
| `RuntimeError: no running event loop` | PyQt6 context issue | Ensure QApplication initialized |
| `ModuleNotFoundError` | Missing dependency | Run `pip install -r requirements.txt` |
| `Incompatible server version ...` | Server and UI major.minor differ, or server predates `GET_SERVER_VERSION` | Install matching versions; keep `UI_VERSION` in `utils/version.py` in step with the server's `build.gradle` |
| `assertion failed in qtbot.wait` | UI not updating | Increase wait time or use `waitUntil` |

## Security Checklist

- [ ] Remaining print() statements replaced with logger (e.g. base_tcp_service.py, Protocol.py, several controllers)
- [x] 7 unused commented-out imports cleaned up (test_access_request.py) ✅ COMPLETED
- [x] No credentials in code ✅ COMPLETED (application.properties `[connection]`)
- [ ] All user input validated
- [ ] Proper logging framework implemented (next phase)
- [ ] Proper exception handling
- [x] Thread-safe access to shared data ✅ COMPLETED (SocketMonitor)
- [ ] Encryption enabled in production
- [ ] HTTPS/TLS for network (if not using custom encryption)
- [ ] Input size limits enforced
- [ ] No sensitive data in logs

## Performance Checklist

- [ ] No blocking I/O on main thread
- [ ] Message listeners are lightweight
- [ ] No memory leaks from transient listeners
- [ ] Test with realistic message volume
- [ ] Profile with `cProfile` or `py-spy`
- [ ] Monitor memory with `memory_profiler`

## Testing Checklist

- [ ] Unit tests for services
- [ ] Integration tests with MockServer
- [ ] UI tests for critical paths
- [ ] Error cases covered
- [ ] Edge cases tested
- [ ] Memory/resource cleanup verified
- [ ] Thread safety tested
- [ ] Performance acceptable

## Resources

- **PyQt6 Docs**: https://www.riverbankcomputing.com/static/Docs/PyQt6/
- **Python Logging**: https://docs.python.org/3/library/logging.html
- **pytest**: https://docs.pytest.org/
- **pytest-qt**: https://pytest-qt.readthedocs.io/
- **Threading**: https://docs.python.org/3/library/threading.html
- **Socket Programming**: https://docs.python.org/3/library/socket.html

## Related Documentation

- **DEVELOPER_DOCUMENTATION.md** - Comprehensive architecture guide
- **TECHNICAL_ANALYSIS.md** - Detailed technical analysis and diagrams
- **README.md** - Setup and build instructions

---

**Last Updated**: August 16, 2026

