import zmq
import time

ctx = zmq.Context()
sock = ctx.socket(zmq.PUSH)
sock.connect("tcp://127.0.0.1:8130") # ports probably subject to change

test_payload = {
    "active": [{
        "status": "BUILDING",
        "commit": {
            "hash": "b01lers_sampletext",
            "name": "eCTF things",
            "author": "tom scott",
            "runId": "lorem ipsum"
        },
        "start": int(time.time())
    }],
    "queue": []
}

print("sending test payload...")
sock.send_json(test_payload)
print("sent msg")

sock.close(linger=1000)
ctx.term()
print("Done.")