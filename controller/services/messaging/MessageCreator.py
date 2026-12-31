# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64


class MessageCreator:
    @staticmethod
    def create_get_available_services_message(session_id, user_id) -> bytes:
        payload = '{"userId":"'+user_id+'"}'
        payload_bytes = payload.encode("utf-8")
        base64_payload_bytes = base64.b64encode(payload_bytes)

        message = (b'{"originalRequestId":"",'
                   b'"isIsc":false,'
                   b'"requestId":"' + session_id.encode("utf-8") + b'",'
                   b'"processingKey":"",'
                   b'"originator":"",'
                   b'"originatorType":1,'
                   b'"targetType":0,'
                   b'"targetKey":"AvailableServicesComponent",'
                   b'"targetAction":"GET_AVAILABLE_SERVICES",'
                   b'"payloadType":0,'
                   b'"payload":"' + base64_payload_bytes + b'"}')
        return message

    @staticmethod
    def create_socket_message(request_id, target_key, target_action, payload) -> bytes:
        payload_bytes = payload.encode("utf-8")
        base64_bytes = base64.b64encode(payload_bytes)
        return b'{"requestId":"' + str(request_id).encode("utf-8") + b'","originator":"",' \
               b'"originatorType":1,"targetType":0,"targetKey":"' + \
               target_key.encode("utf-8") + \
               b'","targetAction":"' + target_action.encode("utf-8") + \
               b'","payloadType":0,"payload":"' + base64_bytes + b'"}'

    @staticmethod
    def create_socket_message_extended(original_request_id, request_id, target_key, target_action, payload) -> bytes:
        payload_bytes = payload.encode("utf-8")
        base64_bytes = base64.b64encode(payload_bytes)
        return b'{"originalRequestId":"' + original_request_id.encode("utf-8") + b'","requestId":"' + request_id.encode("utf-8") + b'","originator":"",' \
               b'"originatorType":1,"targetType":0,"targetKey":"' + \
               target_key.encode("utf-8") + \
               b'","targetAction":"' + target_action.encode("utf-8") + \
               b'","payloadType":0,"payload":"' + base64_bytes + b'"}'

