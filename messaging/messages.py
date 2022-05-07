import base64
import struct


def create_socket_message(request_id, target_key, target_action, payload):
    payload_bytes = payload.encode("ascii")
    base64_bytes = base64.b64encode(payload_bytes)
    return b'{"originalRequestId":"","' + request_id.encode("ascii") + \
           b'":"chg_prop_1","originator":"",' \
           b'"originatorType":0,"targetType":0,"targetKey":"' + target_key.encode("ascii") + \
           b'","targetAction":"' + target_action.encode("ascii") + \
           b'","payLoadType":0,"payload":"' + base64_bytes + b'"}'


# clear message: nnnnJSON message in the clear with base64-encoded payload
# encrypted message: nnnn... encrypted content ...
# Log-in message: nnnnLOGIN:USERID:xxxx

def send_all(socket, message, expect_response=True):
    socket.sendall(struct.pack("<1I", len(message)) + message)
    if expect_response:
        resp = recv_all(socket)
        print(resp)
        return resp


def recv_all(socket):
    buffer_size = 4096
    lengTup = struct.unpack_from("<1I", socket.recv(4))
    leng = lengTup[0]

    if leng < buffer_size:
        resp = socket.recv(leng)
        return resp

    resp = b''
    while leng > 0:
        data_chunk = socket.recv(buffer_size)
        resp += data_chunk
        leng -= buffer_size
        if leng < buffer_size:
            buffer_size = leng
    return resp
