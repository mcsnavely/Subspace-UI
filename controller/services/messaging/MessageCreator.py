import base64


class MessageCreator:
    shutdown_message = b'{"originalRequestId":"","requestId":"test_1","originator":"TEST","originatorType":0,' \
                       b'"targetType":0,"targetKey":"AdminComponent","targetAction":"SHUTDOWN",' \
                       b'"payLoadType":0,"payload":""}'

    @staticmethod
    def get_shutdown_message() -> bytes:
        return MessageCreator.shutdown_message

    @staticmethod
    def create_socket_message(request_id, target_key, target_action, payload):
        payload_bytes = payload.encode("utf-8")
        base64_bytes = base64.b64encode(payload_bytes)
        return b'{"requestId":"' + request_id.encode("utf-8") + b'","originator":"",' \
               b'"originatorType":1,"targetType":0,"targetKey":"' + \
               target_key.encode("utf-8") + \
               b'","targetAction":"' + target_action.encode("utf-8") + \
               b'","payLoadType":0,"payload":"' + base64_bytes + b'"}'

    @staticmethod
    def create_socket_message_extended(original_request_id, request_id, target_key, target_action, payload):
        payload_bytes = payload.encode("utf-8")
        base64_bytes = base64.b64encode(payload_bytes)
        return b'{"originalRequestId":"' + original_request_id.encode("utf-8") + b'","requestId":"' + request_id.encode("utf-8") + b'","originator":"",' \
               b'"originatorType":1,"targetType":0,"targetKey":"' + \
               target_key.encode("utf-8") + \
               b'","targetAction":"' + target_action.encode("utf-8") + \
               b'","payLoadType":0,"payload":"' + base64_bytes + b'"}'


