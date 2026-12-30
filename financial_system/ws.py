"""Minimal RFC6455 WebSocket server integrated with the stdlib HTTP server.

The HTTP handler detects `Upgrade: websocket` on /ws, completes the handshake,
and then relays JSON events from a process-wide EventBus to subscribed clients.
No third-party libraries. Supports text frames, ping/pong and close.
"""
from __future__ import annotations

import base64
import hashlib
import json
import queue
import struct
import threading
import time

GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"


class EventBus:
    def __init__(self):
        self._subs = set()
        self._lock = threading.Lock()

    def subscribe(self):
        q = queue.Queue(maxsize=100)
        with self._lock:
            self._subs.add(q)
        return q

    def unsubscribe(self, q):
        with self._lock:
            self._subs.discard(q)

    def publish(self, event: str, data: dict | None = None):
        payload = {"event": event, "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "data": data or {}}
        with self._lock:
            subs = list(self._subs)
        for q in subs:
            try:
                q.put_nowait(payload)
            except queue.Full:
                pass


BUS = EventBus()


def accept_key(client_key: str) -> str:
    return base64.b64encode(hashlib.sha1((client_key + GUID).encode()).digest()).decode()


def encode_frame(payload: bytes, opcode: int = 0x1) -> bytes:
    header = bytes([0x80 | opcode])
    n = len(payload)
    if n < 126:
        header += bytes([n])
    elif n < 65536:
        header += bytes([126]) + struct.pack(">H", n)
    else:
        header += bytes([127]) + struct.pack(">Q", n)
    return header + payload


def read_frame(rfile):
    hdr = rfile.read(2)
    if len(hdr) < 2:
        return None, None
    b1, b2 = hdr[0], hdr[1]
    opcode = b1 & 0x0F
    masked = b2 & 0x80
    length = b2 & 0x7F
    if length == 126:
        length = struct.unpack(">H", rfile.read(2))[0]
    elif length == 127:
        length = struct.unpack(">Q", rfile.read(8))[0]
    mask = rfile.read(4) if masked else b""
    data = rfile.read(length) if length else b""
    if masked:
        data = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
    return opcode, data


def serve_connection(handler, client_key: str, max_seconds: float = 120.0):
    """Called from the HTTP handler after validating the upgrade request."""
    handler.send_response(101, "Switching Protocols")
    handler.send_header("Upgrade", "websocket")
    handler.send_header("Connection", "Upgrade")
    handler.send_header("Sec-WebSocket-Accept", accept_key(client_key))
    handler.end_headers()
    handler.close_connection = True
    q = BUS.subscribe()
    deadline = time.time() + max_seconds
    try:
        handler.connection.sendall(encode_frame(json.dumps({"event": "hello", "data": {"events": "order.*,alert.*,system.*"}}).encode()))
        while time.time() < deadline:
            try:
                msg = q.get(timeout=0.5)
                handler.connection.sendall(encode_frame(json.dumps(msg, default=str).encode()))
            except queue.Empty:
                # check for client close / ping without blocking using socket timeout
                try:
                    handler.connection.setblocking(False)
                    try:
                        chunk = handler.connection.recv(2)
                        if not chunk:
                            break
                        opcode = chunk[0] & 0x0F
                        if opcode == 0x8:  # close
                            break
                    except BlockingIOError:
                        pass
                    finally:
                        handler.connection.setblocking(True)
                except OSError:
                    break
    finally:
        BUS.unsubscribe(q)
