import base64


def create_socket_message(request_id, target_key, target_action, payload):
    payload_bytes = payload.encode("ascii")
    base64_bytes = base64.b64encode(payload_bytes)
    return b'{"originalRequestId":"","' + request_id.encode("ascii") + \
           b'":"chg_prop_1","originator":"",' \
           b'"originatorType":0,"targetType":0,"targetKey":"' + target_key.encode("ascii") + \
           b'","targetAction":"' + target_action.encode("ascii") + \
           b'","payLoadType":0,"payload":"' + base64_bytes + b'"}\n'


def send_all(socket, message):
    socket.sendall(message)
    resp = recv_all(socket)
    print(resp)
    return resp


def recv_all(socket):
    buffer_size = 4096
    resp = b''
    while True:
        data_chunk = socket.recv(buffer_size)
        if len(data_chunk) == buffer_size:
            resp += data_chunk
        else:
            resp += data_chunk
            break
    return resp
