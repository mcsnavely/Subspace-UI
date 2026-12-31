# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

"""Small AppKit bridges that Qt does not expose, used only when running on macOS."""
import ctypes
import ctypes.util
import logging
import sys


logger = logging.getLogger(__name__)
ACTIVATION_POLICY_REGULAR = 0
ACTIVATION_POLICY_ACCESSORY = 1


def _shared_application():
    library = ctypes.util.find_library("objc")
    if sys.platform != "darwin" or not library:
        return None, None
    objc = ctypes.cdll.LoadLibrary(library)
    objc.objc_getClass.restype = ctypes.c_void_p
    objc.objc_getClass.argtypes = [ctypes.c_char_p]
    objc.sel_registerName.restype = ctypes.c_void_p
    objc.sel_registerName.argtypes = [ctypes.c_char_p]
    send = ctypes.cast(objc.objc_msgSend, ctypes.c_void_p).value
    shared = ctypes.CFUNCTYPE(ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)(send)
    application = shared(objc.objc_getClass(b"NSApplication"), objc.sel_registerName(b"sharedApplication"))
    return objc, (application, send)


def _send(selector, argument_type, value):
    objc, handle = _shared_application()
    if objc is None or not handle[0]:
        return False
    application, send = handle
    # arm64 requires objc_msgSend to be called through a correctly typed prototype.
    function = ctypes.CFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p, argument_type)(send)
    try:
        function(application, objc.sel_registerName(selector), value)
    except (OSError, ctypes.ArgumentError):
        logger.exception("Unable to call NSApplication %s.", selector.decode())
        return False
    return True


def set_menu_bar_only(enabled):
    """Hide (accessory) or show (regular) the Dock icon for this process."""
    policy = ACTIVATION_POLICY_ACCESSORY if enabled else ACTIVATION_POLICY_REGULAR
    return _send(b"setActivationPolicy:", ctypes.c_long, policy)


def activate():
    """Bring the app forward; menu-bar apps are not activated by showing a window."""
    return _send(b"activateIgnoringOtherApps:", ctypes.c_bool, True)
