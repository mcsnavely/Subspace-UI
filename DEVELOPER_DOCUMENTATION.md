# SubSpace UI - Developer Documentation

## Table of Contents

1. [Application Overview](#application-overview)
2. [Architecture & Design Patterns](#architecture--design-patterns)
3. [Component Structure](#component-structure)
4. [Data Flow & Communication](#data-flow--communication)
5. [UI Implementation](#ui-implementation)
6. [Testing Strategy](#testing-strategy)
7. [Known Issues & Technical Debt](#known-issues--technical-debt)
8. [Development Guidelines](#development-guidelines)

---

## Application Overview

### Purpose
SubSpace UI is a PyQt6-based desktop application that implements a **Peer-to-Peer (P2P) connectivity system**. The application manages connections to remote systems, handles notifications, processes access requests, and provides administrative interfaces for system configuration.

### Key Features
- **P2P Networking**: Direct connections between client instances
- **Session Management**: Secure session handling with optional encryption
- **Event-Driven Architecture**: Real-time event notifications via pattern-based message routing
- **Unified UI**: One macOS-style main window (toolbar + sidebar client) with Status & Notifications, Settings and Admin windows and a minimized status ribbon
- **Message Filtering**: Sophisticated pattern-based message matching for event routing

### Technology Stack
- **GUI Framework**: PyQt6 6.12.2
- **Networking**: Custom TCP/IP implementation with non-blocking sockets
- **Cryptography**: cryptography 44.0.1, pycryptodome 3.23.0
- **Testing**: pytest 9.1.1, pytest-qt 4.5.0
    - **Python Version**: 3.10+ (tested on 3.14.6)

---

## Architecture & Design Patterns

### 1. **MVC (Model-View-Controller) Pattern**

The application follows a three-tier MVC architecture:

```
┌─────────────────────────────────────────────────────────┐
│                    VIEW LAYER (PyQt6)                   │
│  - UiMainWindow (main control bar)                      │
│  - Admin UI, Client UI, Notification Dashboard          │
│  - Dialogs (Add System, Update Property, etc.)          │
└──────────────────┬──────────────────────────────────────┘
                   │ Signals/Slots
┌──────────────────▼──────────────────────────────────────┐
│                 CONTROLLER LAYER                        │
│  - MainController (session & connection management)     │
│  - EventController (event routing)                      │
│  - AdminController, ClientController, etc.             │
└──────────────────┬──────────────────────────────────────┘
                   │ Service Calls
┌──────────────────▼──────────────────────────────────────┐
│                 SERVICE LAYER                           │
│  - NetworkService (TCP communication)                   │
│  - PropertiesService, NotificationService, etc.        │
│  - Session Management                                   │
└─────────────────────────────────────────────────────────┘
```

### 2. **Dependency Injection Container**

**File**: `application_context.py`

The `ApplicationContext` class serves as a central dependency injection container:

```python
from config import load_config

context = ApplicationContext(config=load_config())
# or override individual connection settings:
context = ApplicationContext(host="192.168.1.10", port=1776, config=load_config())
```

**Constructor signature**: `ApplicationContext(use_encryption=None, host=None, port=None, config=None)`.
Arguments left as `None` come from `config` (or `load_config()`, which reads the `[connection]` section of
`application.properties`).

**Responsibilities**:
- Instantiates all services and controllers
- Manages singleton lifecycle
- Provides access to services via `get_service(name)` and controllers via `get_controller(name)`
- Centralizes configuration (session factory, message container)

**Configuration**: login credentials, host, port and encryption come from `AppConfig` (`config.py`),
loaded from the `[connection]` section of `application.properties`. Nothing is hard-coded in the constructor.

### 3. **Service-Oriented Architecture**

Services handle business logic and communication:

```
BaseService (QObject) ◄── Wraps NetworkService
     ▲
     │
     ├── PropertiesService
     ├── NotificationService
     ├── ClientService
     ├── AccessRequestService
     └── WelcomeService
```

**Service Hierarchy**:

1. **BaseTcpService**: Low-level TCP socket management
   - Establishes connections
   - Handles protocol handshake
   - Manages socket lifecycle

2. **NetworkService**: Protocol-level communication
   - Extends BaseTcpService
   - Integrates SocketMonitor for async listening
   - Provides message sending (objects, strings, bytes)
   - Manages message listeners

3. **BaseService**: PyQt6 integration layer
   - Extends QObject for signal support
   - Wraps NetworkService
   - Provides convenient listener registration

### 4. **Event-Driven Message System**

**Core Components**:

- **SocketMonitor** (`controller/services/messaging/SocketMonitor.py`)
  - Runs in a daemon thread
  - Uses `select()` for non-blocking socket I/O
  - Receives incoming messages and routes them to listeners
  - Maintains transient and persistent listener queues

- **MessageMatcher** (`controller/services/messaging/MessageMatcher.py`)
  - Pattern-based message filtering
  - Supports nested JSON field matching
  - Builder pattern: `MessageMatcherBuilder(decode_message=False).having("field", "value").build()`
  - First parameter `decode_message`: if `True`, the raw message bytes are Base64-decoded before JSON parsing
  - Advanced features:
    - Base64 decoding of the full message (`decode_message=True`)
    - Per-field Base64 decoding via `.decode(field_name)`
    - JSON unmarshalling via `.unmarshal(field_name)` or combined `.decode_and_unmarshal(field_name)`
    - Nested path matching (e.g., `"payload.user.name"`)

- **EventController** (`controller/event_controller.py`)
  - High-level event routing
  - Listens for "EventComponent" messages
  - Dispatches to registered event listeners by event type

**Message Flow Example**:

```
Network Bytes → SocketMonitor → MessageMatcher → Matching Listeners
                     ↓
                Message Queue
                (with pattern matching)
                     ↓
                Listener Callbacks
```

---

## Component Structure

### Directory Layout

```
SubSpace-UI/
├── SubSpace_Gui_Main.py           # Application entry point
├── SubSpace_Theme_Builder.py      # PyQt color theme builder entry point
├── SubSpace_Server_Manager.py     # SubSpace Server menu-bar app entry point
├── SubSpace_Installer.py          # Installer wizard entry point
├── application_context.py         # DI container
├── config.py                      # AppConfig loaded from application.properties
├── requirements.txt              # Dependencies
│
├── controller/                   # Controllers & Services
│   ├── main_controller.py
│   ├── event_controller.py
│   ├── admin_controller.py
│   ├── client_controller.py
│   ├── notification_controller.py
│   ├── welcome_controller.py
│   ├── access_request_controller.py
│   ├── chat_controller.py
│   ├── messaging_controller.py
│   │
│   ├── services/
│   │   ├── base_service.py
│   │   ├── base_tcp_service.py
│   │   ├── network_service.py
│   │   ├── properties_service.py
│   │   ├── notification_service.py
│   │   ├── client_service.py
│   │   ├── access_request_service.py
│   │   ├── welcome_service.py
│   │   │
│   │   ├── session/
│   │   │   ├── session_factory.py
│   │   │   └── remote_session.py
│   │   │
│   │   └── messaging/
│   │       ├── MessageCreator.py    # Message construction
│   │       ├── MessageMatcher.py    # Pattern matching
│   │       ├── MinimalProtocol.py   # Minimal protocol (test/mock use)
│   │       ├── Protocol.py          # Full protocol with optional AES-GCM encryption
│   │       └── SocketMonitor.py     # Async listener (daemon thread)
│   │
│   └── data_transfer_objects/      # DTOs
│       ├── notification_model.py
│       ├── plugin_model.py
│       ├── user_model.py
│       └── ...
│
├── model/                         # Data Models
│   ├── remote_systems_model.py
│   ├── users_model.py
│   ├── roles_model.py
│   └── ...
│
├── view/                          # UI Components (PyQt6)
│   ├── custom_ui_components/
│   │   ├── main_control_bar.py     # Main window
│   │   ├── admin/
│   │   ├── remote_client/
│   │   ├── notifications/
│   │   ├── network_messages/
│   │   └── welcome/
│   │
│   ├── dialog/
│   │   ├── add_property_dialog.py
│   │   └── ...
│   │
│   └── mapper/
│       └── ...
│
├── tools/
│   ├── network_message_container.py # Message bus
│   └── filter/
│       └── message_filter.py
│
├── utils/
│   ├── utilities.py
│   ├── color_scheme.py            # Applies a theme to the Qt application
│   └── theme_files.py             # Qt-free theme files, search order, activation
│
├── theme_builder/                 # Stand-alone PyQt theme builder (see its README.md)
│   ├── app.py                     # Theme editor, color picker and live preview
│   ├── workspace.py               # Theme listing, file operations and draft editing
│   ├── terminal_app.py            # Retained terminal (curses) interface
│   ├── preview.py                 # Terminal preview for the retained interface
│   └── terminal_colors.py         # Terminal color conversion
│
├── server_manager/                # SubSpace Server menu-bar app (launchd agents, settings, ui/)
├── installer/                     # Installer wizard, upgrade logic and build tool
├── plugins/                       # Plugin bundles, registry and client runtime
│
├── color_scheme/                  # Bundled themes (<name>.properties)
│
└── tests/
    ├── base_server_test_with_ui.py
    ├── view/
    ├── controller/
    ├── services/
    ├── theme_builder/
    └── tools/
```

### Key Controllers

#### MainController
**File**: `controller/main_controller.py`

Manages the main application session lifecycle:
- `connect_to_subspace()`: Initiates connection
- `request_system_status()`: Requests the Main / System Status counts
- `compact_database()`: Runs the super-admin database cleanup
- Exposes: `network_status_model`, `system_status_model` and `server_version` (for UI state tracking)

#### EventController
**File**: `controller/event_controller.py`

Routes incoming events to registered listeners:
- Listens for messages from "EventComponent" originator
- Dispatches by `eventType` field
- Supports custom event listeners via `add_event_listener(type, callback)`

#### AdminController
**File**: `controller/admin_controller.py`

Manages system administration operations via PropertiesService.

#### ClientController
**File**: `controller/client_controller.py`

Manages remote system connections and client operations.

---

## Data Flow & Communication

### 1. **Application Initialization**

```python
# SubSpace_Gui_Main.py (simplified from main())
app = QtWidgets.QApplication(sys.argv)
config = load_config()
apply_color_scheme(app, config.color_scheme)
context = ApplicationContext(config=config)
MainWindow = QtWidgets.QMainWindow()
ui = UiMainWindow(MainWindow, context, context.message_container,
                  max_log_size_bytes=config.max_log_size_bytes)
write_startup_notice(sys.stdout)   # copyright notice in the Application log
ui.start()
exit_code = app.exec()
context.close()
```

### 2. **Connection Flow**

```sequence
Main window is shown
    ↓
UiMainWindow.start() opens StartupProgress
    ↓
MainController.connect_to_subspace()
    ↓
RemoteSession.connect()
    ↓
NetworkService.connect(address, port)
    ↓
BaseTcpService establishes TCP connection
    ↓
Protocol handshake (optional AES-GCM key exchange)
    ↓
RemoteSession sends AdminComponent / GET_SERVER_VERSION (open, no logon needed)
    ↓
RemoteSession.received_server_version_response() compares MAJOR.MINOR with utils.version.UI_VERSION
    ├─ mismatch / no version → server_version_incompatible + remote_system_connection_failed (no logon)
    ↓
Guest: GUEST_SERVICES, connected  |  User: NetworkService.login(req_id, user_id, user_name, password)
    ↓
SocketMonitor starts listening in daemon thread
    ↓
RemoteSession.received_logon_response() sets network_status_model.connected = True
    ↓
UI buttons enabled based on network_status_model signals
```

### 3. **Message Receiving**

```
Incoming TCP Data
    ↓
SocketMonitor.listen() (daemon thread)
    ↓
select() waits for socket data
    ↓
Message added to queue
    ↓
MessageMatcher filters against registered patterns
    ↓
Matching listeners called (async)
    ↓
EventController dispatches by eventType
    ↓
UI updates via PyQt6 signals
```

### 4. **Message Sending**

```
Controller/View initiates action
    ↓
MessageCreator builds JSON message
    ↓
NetworkService.send_object/string/bytes()
    ↓
Protocol encodes message
    ↓
TCP socket sends data
    ↓
Exception handling (closes on error)
```

---

## UI Implementation

### Main UI: UiMainWindow
**File**: `view/custom_ui_components/main_control_bar.py`

The primary user interface is a **unified window** (default 1280x860, limited by the available screen) with a
toolbar (Status & Notifications, Manage System…, Settings…) and the `RemoteClientWindow` as its central widget,
whose sidebar (`NAVIGATION_ITEMS`) drives the pages and whose profile bar shows the user's avatar.
Secondary windows: `status_window` (log, status, notifications), `SettingsWindow` (`view/dialog/settings_window.py`:
color scheme and avatar), `AdminHostWindow` (`view/custom_ui_components/admin/admin_host_window.py`, shown only
when the `("AdminComponent", "SET_PROPERTIES_BY_ID")` service is available). Minimizing shows `StatusRibbon`
(`view/custom_ui_components/status_ribbon.py`), a movable frameless ribbon fed by `system_status_change()`.
Avatars: `SET_USER_AVATAR` / `GET_USER_AVATARS` via `ClientService` and `ClientController` into `AvatarsModel`
(`model/avatars_model.py`); `utils/avatar.py` encodes (square crop, PNG, at most 60,000 base64 characters) and
renders avatars. The server omits users without an avatar, so the controller clears requested users missing from a reply.

#### Button Structure
```
Panels: [Main / System Status] [Notifications] [Client] [Admin]
Buttons: [Network Messages] [Compact Database] (super admin only)
```

#### Button States
- There are no Connect or Shutdown buttons: the connection starts automatically through `UiMainWindow.start()`
- **Client/Admin/Notifications** panels: filled in after a successful login; guests see only the guest options
- The status bar shows the connection phase (e.g. "Phase: not connected")

#### State Management
- Buttons enabled/disabled based on `network_status_model` signals
- Signal connection: `network_status_model.network_status_model_changed.connect(connected_status_change)`
- UI updates via `connected_status_change()` callback

#### PyQt6 Signal Integration
```python
# From main_control_bar.py (UiMainWindow.__init__)
self.__controller.network_status_model.network_status_model_changed.connect(
    self.connected_status_change
)
```

### Modal Dialogs

#### 1. RemoteClientWindow
**File**: `view/custom_ui_components/remote_client/remote_client_widget.py`

- Displays list of remote systems
- Connect button to establish P2P connections
- Panels for each connected remote system

#### 2. AdminWindow
**File**: `view/custom_ui_components/admin/admin_main_ui.py`

- System property management (tabs: Properties, System Properties, Plugins, Users, User Roles)
- Plugin administration
- User role management
- Composed with a `WelcomeEditWindow` (`view/custom_ui_components/admin/welcome_editor.py`) for editing welcome content

#### 3. NotificationsDash
**File**: `view/custom_ui_components/notifications/notification_widget.py`

- Displays notifications from the system
- Event-driven updates

#### 4. NetworkMessageViewer
**File**: `view/custom_ui_components/network_messages/network_message_viewer.py`

- Debugging tool to inspect network messages
- Message filtering and search

### UI Initialization Pattern

```python
class UiComponent:
    def __init__(self, parent_widget, context):
        self.__context = context
        self.__controller = context.get_controller("name")
        
        # Setup PyQt6 widgets
        # Connect signals to slots
        # Register event listeners
```

**Issue** ⚠️: **Tight Coupling**
- UiMainWindow directly instantiates all controller objects
- Creates complex dependency chains
- Reduces testability and reusability

---

## Testing Strategy

### Test Structure

```
tests/
├── base_server_test_with_ui.py      # Base class for UI tests
├── test_main_control_bar.py
├── controller/
├── services/
│   └── messaging/
├── tools/
│   ├── mock_server.py               # Mock server for testing
│   ├── test_mock_server.py
│   └── test_network_message_container.py
└── view/
    ├── test_welcome_widget.py       # Example: UI testing
    ├── test_admin_window.py
    └── ...
```

### Testing Approach

#### 1. **Unit Tests**
- Services tested in isolation
- Mock NetworkService dependencies
- Run with: `pytest tests/services/`

#### 2. **Integration Tests**
- UI tests with MockServer
- Simulate network messages
- Base class: `BaseServerTestWithUi`

#### 3. **UI Tests (pytest-qt)**
Uses `qtbot` fixture for PyQt6 GUI automation:

```python
class TestWelcomeWidget(BaseServerTestWithUi):
    @staticmethod
    def select_client_and_get_systems(
        qtbot: QtBot, 
        server_good_logon: MockServer,
        widget: UiMainWindow,
        main_window: QMainWindow,
        context: ApplicationContext
    ):
        # Connect and login
        TestWelcomeWidget.connect_and_login(qtbot, main_window, widget, context)
        
        # Wait for UI state
        qtbot.waitUntil(lambda: widget.client_button.isEnabled())
        
        # Simulate server response
        server_good_logon.send_to_client(create_response_message(...))
        
        # Assert UI state
        assert widget.client_window.systems_list.count() > 0
```

#### Key Test Utilities

- **BaseServerTestWithUi**: Base class providing mock server setup
  with a fixed test configuration from `tests/resources/application.properties`.
  Tests never read your local `application.properties`.
- **MockServer**: Simulates SubSpace server
- **qtbot.waitUntil()**: Waits for async UI updates
- **qtbot.mouseClick()**: Simulates user interactions

#### Running Tests

```bash
# All tests
python3 -m pytest tests/

# Specific test suite
python3 -m pytest tests/view/
python3 -m pytest tests/services/
python3 -m pytest tests/controller/

# Single test
python3 -m pytest tests/view/test_welcome_widget.py::TestWelcomeWidget::test_method

# Verbose output
python3 -m pytest -v tests/

# With line and branch coverage (pytest-cov is included in requirements.txt)
QT_QPA_PLATFORM=offscreen ./.venv/bin/python -m pytest tests/ \
  --cov=controller --cov=view --cov-branch --cov-report=term-missing
```

---

## Known Issues & Technical Debt

### 🔴 **Critical Issues**

#### 1. **Hard-Coded Credentials** (application_context.py) ✅ RESOLVED
**Severity**: HIGH - Security Risk

> Resolved: `ApplicationContext` now takes `user_id`, `user_name` and `password` from the `[connection]` section of `application.properties` via `config.py` (`AppConfig`).

Previously:
```python
session_id = SessionFactory.instance().create_session(
    "127.0.0.1", 1776, "8", "AdminGUI User", 
    "letmein",  # ← Hard-coded password
    use_encryption, self.__message_container
)
```

**Impact**: Default credentials exposed in source code.

**Fix**: 
- Move credentials to environment variables or config files
- Use `.env` with `python-dotenv`
- Implement proper authentication UI

---

#### 2. **Thread Safety Issues** (SocketMonitor.py) ✅ RESOLVED
**Severity**: HIGH - Data Race Condition → **FIXED**

The message queue in `SocketMonitor` is now fully synchronized:

```python
# Current implementation (SocketMonitor.py)
self.__lock = threading.Lock()
self.__stop_event = threading.Event()

def add_listener(self, matcher, listener_callback, is_transient: bool):
    with self.__lock:
        if is_transient:
            self.__transient_listeners.append((matcher, listener_callback))
        else:
            self.__listeners.append((matcher, listener_callback))
    self.__deliver_message()  # attempt late delivery under copy-under-lock pattern

def __deliver_message(self, msg=None):
    # Copy state under lock, execute callbacks WITHOUT holding lock
    with self.__lock:
        messages = list(self.__received_messages)
        listeners = list(self.__listeners)
        transient_listeners = list(self.__transient_listeners)
    # ... execute callbacks ...
    # Re-acquire lock for cleanup
    with self.__lock:
        # remove matched messages and transient listeners
```

**Key fixes implemented**:
- ✅ `threading.Lock()` protects all shared state
- ✅ Copy-under-lock, execute-without-lock pattern prevents deadlocks
- ✅ `threading.Event()` for graceful shutdown via `stop_listening()`
- ✅ Exception in callbacks does not crash the monitor thread
- ✅ No ConcurrentModificationException during listener removal

---

#### 3. **Resource Management** (SocketMonitor.py) ✅ RESOLVED
**Severity**: HIGH - Resource Leak → **FIXED**

```python
# Current implementation
def listen(self):
    if self.__listen_thread is not None and self.__listen_thread.is_alive():
        raise Exception("There is already a thread listening!")
    self.__stop_event.clear()
    self.__listen_thread = Thread(target=self.__listen, daemon=True)
    self.__listen_thread.start()

def stop_listening(self):
    self.__listening = False
    self.__stop_event.set()
    if self.__listen_thread is not None:
        self.__listen_thread.join(timeout=2.0)
        self.__listen_thread = None

def __listen(self):
    try:
        ...  # select() loop using self.__stop_event.is_set() to exit cleanly
    finally:
        self.__listening = False
        if self.__sock:
            self.__sock.close()
```

**Fixes implemented**:
- ✅ `stop_listening()` gracefully signals and joins the daemon thread
- ✅ `threading.Event()` replaces volatile boolean for prompt shutdown
- ✅ Socket closed in `finally` block regardless of exception
- ✅ Double-start guard prevents orphaned threads

---

### 🟡 **Medium Issues**

#### 4. **Silent Exception Handling** (network_service.py:33-35)
**Severity**: MEDIUM - Poor Debugging

```python
def send_bytes(self, message_bytes):
    try:
        self._protocol.send_all(self._socket, message_bytes)
    except Exception as e:
        self.close()  # Silently closes without logging
        raise e
```

**Impact**: Difficult to diagnose network issues.

**Fix**: Add logging
```python
import logging
logger = logging.getLogger(__name__)

except Exception as e:
    logger.error(f"Failed to send message: {e}", exc_info=True)
    self.close()
    raise
```

---

#### 5. **Tight Coupling in UiMainWindow** (main_control_bar.py:18-28)
**Severity**: MEDIUM - Maintainability

```python
def __init__(self, main_window, context, message_container):
    self.__controller = context.get_controller("main_controller")
    self.__notif_controller = self.__context.get_controller("notification_controller")
    self.__event_controller = self.__context.get_controller("event_controller")
    self.__access_request_controller = self.__context.get_controller("access_request_controller")
    self.__client_controller = self.__context.get_controller("client_controller")
    self.__welcome_controller = self.__context.get_controller("welcome_controller")
    # ... more controller references
```

**Impact**:
- Hard to test UI in isolation
- Difficult to refactor controller structure
- Complex initialization

**Fix**: Use dependency injection pattern
```python
class UiMainWindow:
    def __init__(self, main_window, context):
        self.__context = context
        # Lazy load controllers as needed
        
    def _get_controller(self, name):
        return self.__context.get_controller(name)
```

---

#### 6. **No Logging Framework** (Application-wide) ⚠️ PARTIALLY RESOLVED
**Severity**: MEDIUM - Observability

> Partially resolved: many modules now use the standard `logging` module (for example `controller/client_controller.py`, `controller/services/session/remote_session.py`), and the Server Manager, Installer and Theme Builder configure it at startup. The desktop client still writes much of its output with `print()`, which `SubSpace_Gui_Main.QtLogStream` shows in the Application log.

No centralized logging in place. Makes debugging production issues difficult.

**Fix**: Implement Python logging
```python
import logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('subspace.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)
```

---

### 🟢 **Minor Issues**

#### 7. **Magic String Constants** (controller/event_controller.py:24-26)
**Severity**: LOW - Code Quality

```python
.having("processingKey", "no_reply")
.having("originator", "EventComponent")
.having("targetAction", "send")
```

**Fix**: Extract to constants
```python
class MessageConstants:
    PROCESSING_KEY_NO_REPLY = "no_reply"
    ORIGINATOR_EVENT = "EventComponent"
    TARGET_ACTION_SEND = "send"
```

---

#### 8. **Print Statements Instead of Logging** ⚠️ PARTIALLY RESOLVED
**Severity**: LOW - Best Practices

Debug prints have been removed from `remote_session.py` (now commented out) and `event_controller.py`, but `print()` calls remain, for example:

- `base_tcp_service.py` — "Socket successfully connected"
- `Protocol.py` — "Unable to decode protocol message" in `__decrypt_aes_gcm`
- Controllers such as `main_controller.py`, `admin_controller.py`, `chat_controller.py` and `messaging_controller.py`, plus `SocketMonitor.py` and some admin views

**Recommendation**: Replace remaining `print()` statements with `logger` calls:
```python
import logging
logger = logging.getLogger(__name__)
logger.debug("Socket successfully connected")
logger.error(f"Failed to send: {e}", exc_info=True)
```

---

#### 9. **No Input Validation**
**Severity**: MEDIUM - Security

Message payloads and user inputs lack validation. Should validate:
- JSON structure
- Required fields
- Data types
- Field lengths

**Fix**: Use schema validation library like `jsonschema` or `pydantic`

---

#### 10. **Incomplete Error Handling in UI**
**Severity**: LOW - User Experience

No error dialogs or user feedback for network errors.

**Fix**: Catch exceptions in UI callbacks and show error messages
```python
def start_connection(self):
    try:
        self.__controller.connect_to_subspace()
    except Exception as e:
        QtWidgets.QMessageBox.critical(
            self, "Connection Error", 
            f"Failed to connect: {str(e)}"
        )
```

---

## Development Guidelines

### 1. **Code Organization**

**Models** → Handle data structure and validation
- Location: `model/` and `controller/data_transfer_objects/`
- No business logic

**Services** → Handle business logic and communication
- Location: `controller/services/`
- Dependency injection via constructor
- Extend `BaseService` for standard pattern

**Controllers** → Bridge between services and UI
- Location: `controller/`
- Receive UI events, delegate to services
- Expose signals for state changes

**Views** → PyQt6 UI components
- Location: `view/`
- Connect signals to controller methods
- No business logic

### 2. **Adding a New Feature**

**Step 1**: Create a Data Model
```python
# model/my_feature_model.py
class MyFeatureModel:
    def __init__(self, name, value):
        self.name = name
        self.value = value
```

**Step 2**: Create a Service
```python
# controller/services/my_feature_service.py
from controller.services.base_service import BaseService

class MyFeatureService(BaseService):
    def __init__(self, network_service):
        super().__init__(network_service)
    
    def fetch_data(self):
        # Send message via network
        # Add listener for response
        pass
```

**Step 3**: Create a Controller
```python
# controller/my_feature_controller.py
class MyFeatureController:
    def __init__(self, service):
        self.__service = service
    
    def action(self):
        result = self.__service.fetch_data()
        return result
```

**Step 4**: Add to ApplicationContext
```python
# application_context.py
my_feature_service = MyFeatureService(local_network)
self.__controllers["my_feature_controller"] = MyFeatureController(my_feature_service)
```

**Step 5**: Create UI Component
```python
# view/custom_ui_components/my_feature_widget.py
class MyFeatureWidget(QtWidgets.QWidget):
    def __init__(self, context):
        super().__init__()
        self.__controller = context.get_controller("my_feature_controller")
        self.setup_ui()
    
    def setup_ui(self):
        # Create PyQt6 widgets
        # Connect signals
        pass
```

**Step 6**: Add Tests
```python
# tests/view/test_my_feature_widget.py
def test_my_feature():
    # Test UI functionality
    pass
```

### 3. **Message Patterns**

#### Creating Messages

```python
from controller.services.messaging.MessageCreator import MessageCreator

# Send a message to a named component with a JSON payload
message_bytes = MessageCreator.create_socket_message(
    request_id="my_request_1",
    target_key="MyComponent",
    target_action="MY_ACTION",
    payload='{"key": "value"}'  # plain JSON string; payload is Base64-encoded internally
)
network_service.send_bytes(message_bytes)

# Extended form (includes originalRequestId for reply correlation)
message_bytes = MessageCreator.create_socket_message_extended(
    original_request_id="orig_123",
    request_id="req_456",
    target_key="MyComponent",
    target_action="MY_ACTION",
    payload='{"key": "value"}'
)
```

> **Note**: `MessageCreator.get_custom_message()` does not exist. Use `create_socket_message()` or `create_socket_message_extended()` instead.

#### Listening for Messages

```python
from controller.services.messaging.MessageMatcher import MessageMatcherBuilder

# decode_message=False means the raw bytes are JSON (most common case)
# decode_message=True means the raw bytes are Base64-encoded JSON
matcher = MessageMatcherBuilder(False) \
    .having("processingKey", "my_key") \
    .having("originator", "MyComponent") \
    .build()

# Optional: decode/unmarshal a specific field before matching
matcher = MessageMatcherBuilder(False) \
    .decode_and_unmarshal("payload") \
    .having("payload.someField", "value") \
    .build()

self.__network.add_message_listener(matcher, self.on_message_received)

def on_message_received(self, message):
    data = json.loads(message.decode('utf-8'))
    # Process message
```

### 4. **PyQt6 Best Practices**

#### Using Signals for State Management
```python
from PyQt6.QtCore import pyqtSignal, QObject

class StateModel(QObject):
    state_changed = pyqtSignal(str)  # Emitted when state changes
    
    def __init__(self):
        super().__init__()
        self._state = "initial"
    
    def set_state(self, new_state):
        self._state = new_state
        self.state_changed.emit(new_state)

# In UI
state_model.state_changed.connect(self.on_state_changed)
```

#### Async Operations
Use `QThread` or `QTimer` for non-blocking operations:
```python
from PyQt6.QtCore import QThread, pyqtSignal

class WorkerThread(QThread):
    finished = pyqtSignal(object)
    
    def run(self):
        result = perform_long_operation()
        self.finished.emit(result)

# In UI
thread = WorkerThread()
thread.finished.connect(self.on_result)
thread.start()
```

### 5. **Testing Guidelines**

#### Unit Test Template
```python
import pytest
from controller.services.my_service import MyService
from unittest.mock import Mock

class TestMyService:
    @pytest.fixture
    def mock_network(self):
        return Mock()
    
    @pytest.fixture
    def service(self, mock_network):
        return MyService(mock_network)
    
    def test_action(self, service):
        # Arrange
        expected = "result"
        
        # Act
        result = service.action()
        
        # Assert
        assert result == expected
```

#### UI Test Template (with qtbot)
```python
from pytestqt.qtbot import QtBot
from tests.base_server_test_with_ui import BaseServerTestWithUi

class TestMyUI(BaseServerTestWithUi):
    def test_button_click(self, qtbot: QtBot):
        # Setup
        widget = create_widget()
        
        # Act
        qtbot.mouseClick(widget.button, QtCore.Qt.MouseButton.LeftButton)
        qtbot.wait(100)  # Wait for signal processing
        
        # Assert
        assert widget.result == expected
```

### 6. **Code Review Checklist**

Before submitting code:

- [ ] No print statements (use logger instead — some still remain, e.g. in base_tcp_service.py, Protocol.py and several controllers)
- [x] Unused imports cleaned up
- [ ] Follows MVC pattern
- [ ] No hard-coded credentials or magic strings
- [ ] Proper error handling with try/except
- [ ] Thread-safe if accessing shared state
- [ ] Logging added for debugging (next phase)
- [ ] Unit tests written
- [ ] No unused imports
- [ ] Docstrings for public methods
- [ ] Type hints where applicable

### 7. **Common Patterns**

#### Message Listener Pattern
```python
def add_listener_for_events(self):
    matcher = MessageMatcherBuilder(False) \
        .having("originator", "EventComponent") \
        .having("targetAction", "send") \
        .build()
    self._local_network.add_message_listener(matcher, self.process_event)

def process_event(self, message_bytes):
    try:
        message = json.loads(message_bytes.decode('utf-8'))
        # Process message
    except Exception as e:
        logger.error(f"Error processing event: {e}", exc_info=True)
```

#### Service Method Pattern
```python
def fetch_resource(self, resource_id):
    """Fetch a resource and listen for response."""
    request_id = f"fetch_{resource_id}"
    
    # Setup listener for response
    matcher = MessageMatcherBuilder(False) \
        .having("requestId", request_id) \
        .build()
    
    self._local_network.add_message_listener(
        matcher, 
        self._on_resource_received,
        is_transient=True
    )
    
    # Send request using MessageCreator
    message = MessageCreator.create_socket_message(
        request_id, "TargetComponent", "GET_RESOURCE",
        f'{{"resourceId": "{resource_id}"}}'
    )
    self._local_network.send_bytes(message)

def _on_resource_received(self, message_bytes):
    data = json.loads(message_bytes.decode('utf-8'))
    # Process response
```

---

## Summary of Key Takeaways

1. **Architecture**: Three-tier MVC with service-oriented pattern and dependency injection
2. **Communication**: Event-driven with pattern-based message routing via SocketMonitor
3. **UI**: PyQt6 signals/slots for responsive UI, modal dialogs for features
4. **Testing**: pytest + pytest-qt with MockServer for integration testing
5. **Critical Issues**: Thread safety, hard-coded credentials, resource management
6. **Best Practices**: Follow MVC, use proper logging, validate inputs, handle errors

---

**Document Version**: 1.1  
**Last Updated**: August 16, 2026  
**Generated for**: SubSpace UI Development Team

