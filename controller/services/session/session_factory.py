# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from typing import Dict

from controller.services.session.remote_session import RemoteSession
from tools.network_message_container import MessageContainer


class SessionFactory:
    factory_instance = None

    def __init__(self):
        self.all_sessions: Dict[str, RemoteSession] = {}    # session_id -> RemoteSession

    @staticmethod
    def instance():
        if SessionFactory.factory_instance is None:
            SessionFactory.factory_instance = SessionFactory()
        return SessionFactory.factory_instance

    def get_session(self, session_id: str) -> RemoteSession | None:
        if session_id in self.all_sessions:
            return self.all_sessions[session_id]
        return None

    def create_session(self, ip_address: str, port: str, user_id: str, user_name: str, password: str,
                       is_encrypted: bool, message_container: MessageContainer) -> str:
        session =  RemoteSession(ip_address, port, user_id, user_name, password, is_encrypted, message_container)
        self.all_sessions[session.id] = session
        return session.id

    def destroy_session(self, session_id: str) -> None:
        self.all_sessions[session_id].disconnect()
        del self.all_sessions[session_id]

    def destroy(self) -> None:
        for session in self.all_sessions.values():
            session.disconnect()
        self.all_sessions.clear()

    @staticmethod
    def reset() -> None:
        """Tear down all sessions and clear the singleton instance."""
        if SessionFactory.factory_instance is not None:
            SessionFactory.factory_instance.destroy()
            SessionFactory.factory_instance = None


