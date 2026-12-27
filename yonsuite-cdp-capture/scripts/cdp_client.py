# -*- coding: utf-8 -*-
"""Zero-dependency RFC 6455 WebSocket & Chrome DevTools Protocol (CDP) client.

Uses only Python 3.9+ standard library modules. Designed for attaching to a
browser-level CDP WebSocket endpoint with flattened sessions (supporting both
page targets and nested OOPIF iframes without deadlocking the reader thread).
"""

import base64
import hashlib
import json
import os
import queue
import socket
import struct
import threading
import urllib.parse
import urllib.request
from typing import Any, Callable, Dict, List, Optional, Tuple


class CDPError(Exception):
    """Raised when Chrome DevTools Protocol returns a protocol error."""

    def __init__(self, code: int, message: str):
        super().__init__(f"CDP Error {code}: {message}")
        self.code = code
        self.message = message


def _no_proxy_opener() -> urllib.request.OpenerDirector:
    """Return an opener that bypasses system/corporate proxies for 127.0.0.1."""
    return urllib.request.build_opener(urllib.request.ProxyHandler({}))


def get_browser_ws_url(port: int = 9222, timeout: float = 3.0) -> str:
    """Fetch browser-level webSocketDebuggerUrl from local Chrome CDP port."""
    url = f"http://127.0.0.1:{port}/json/version"
    opener = _no_proxy_opener()
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    with opener.open(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    ws_url = data.get("webSocketDebuggerUrl")
    if not ws_url:
        raise RuntimeError(f"No webSocketDebuggerUrl found in {url}: {data}")
    return ws_url


def _mask_bytes(data: bytes, mask: bytes) -> bytes:
    """Apply 4-byte RFC 6455 XOR mask."""
    if not data:
        return b""
    m0, m1, m2, m3 = mask[0], mask[1], mask[2], mask[3]
    out = bytearray(data)
    n = len(out)
    for i in range(0, n, 4):
        out[i] ^= m0
        if i + 1 < n:
            out[i + 1] ^= m1
        if i + 2 < n:
            out[i + 2] ^= m2
        if i + 3 < n:
            out[i + 3] ^= m3
    return bytes(out)


class RawWebSocket:
    """Minimal, complete RFC 6455 WebSocket client over stdlib socket."""

    OPCODE_CONT = 0x0
    OPCODE_TEXT = 0x1
    OPCODE_BINARY = 0x2
    OPCODE_CLOSE = 0x8
    OPCODE_PING = 0x9
    OPCODE_PONG = 0xA

    def __init__(self) -> None:
        self._sock: Optional[socket.socket] = None
        self._buf = bytearray()
        self._send_lock = threading.Lock()
        self._closed = False

    def connect(self, ws_url: str, timeout: float = 10.0) -> None:
        parsed = urllib.parse.urlparse(ws_url)
        if parsed.scheme != "ws":
            raise ValueError(f"Unsupported WebSocket scheme: {parsed.scheme}")
        host = parsed.hostname or "127.0.0.1"
        port = parsed.port or 80
        path = parsed.path or "/"
        if parsed.query:
            path += "?" + parsed.query

        sock = socket.create_connection((host, port), timeout=timeout)
        sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)

        key = base64.b64encode(os.urandom(16)).decode("ascii")
        expected_accept = base64.b64encode(
            hashlib.sha1((key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode("ascii")).digest()
        ).decode("ascii")

        handshake = (
            f"GET {path} HTTP/1.1\r\n"
            f"Host: {host}:{port}\r\n"
            f"Upgrade: websocket\r\n"
            f"Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\n"
            f"Sec-WebSocket-Version: 13\r\n"
            f"Origin: http://{host}:{port}\r\n"
            f"\r\n"
        ).encode("ascii")
        sock.sendall(handshake)

        # Read HTTP response headers until \r\n\r\n, preserving trailing bytes
        header_buf = bytearray()
        while b"\r\n\r\n" not in header_buf:
            chunk = sock.recv(4096)
            if not chunk:
                sock.close()
                raise ConnectionError("Connection closed during WebSocket handshake")
            header_buf.extend(chunk)
            if len(header_buf) > 65536:
                sock.close()
                raise ConnectionError("WebSocket handshake header too large")

        sep_idx = header_buf.index(b"\r\n\r\n")
        raw_headers = bytes(header_buf[:sep_idx]).decode("iso-8859-1")
        leftover = header_buf[sep_idx + 4 :]

        lines = raw_headers.split("\r\n")
        if not lines or " 101 " not in lines[0]:
            sock.close()
            raise ConnectionError(f"WebSocket handshake failed: {lines[0] if lines else 'empty'}")

        resp_headers: Dict[str, str] = {}
        for line in lines[1:]:
            if ":" in line:
                k, v = line.split(":", 1)
                resp_headers[k.strip().lower()] = v.strip()

        accept = resp_headers.get("sec-websocket-accept")
        if accept and accept != expected_accept:
            sock.close()
            raise ConnectionError("Invalid Sec-WebSocket-Accept header")

        sock.settimeout(None)
        self._sock = sock
        self._buf = bytearray(leftover)
        self._closed = False

    def _recv_exact(self, n: int) -> bytes:
        if n == 0:
            return b""
        assert self._sock is not None
        while len(self._buf) < n:
            chunk = self._sock.recv(max(65536, n - len(self._buf)))
            if not chunk:
                raise ConnectionError("WebSocket connection closed by peer")
            self._buf.extend(chunk)
        result = bytes(self._buf[:n])
        del self._buf[:n]
        return result

    def send_frame(self, opcode: int, payload: bytes) -> None:
        if self._closed or self._sock is None:
            raise ConnectionError("WebSocket is closed")
        mask = os.urandom(4)
        length = len(payload)
        header = bytearray()
        header.append(0x80 | (opcode & 0x0F))
        if length < 126:
            header.append(0x80 | length)
        elif length < 65536:
            header.append(0x80 | 126)
            header.extend(struct.pack("!H", length))
        else:
            header.append(0x80 | 127)
            header.extend(struct.pack("!Q", length))
        header.extend(mask)
        masked_payload = _mask_bytes(payload, mask)
        with self._send_lock:
            if self._closed or self._sock is None:
                raise ConnectionError("WebSocket is closed")
            self._sock.sendall(bytes(header) + masked_payload)

    def send_text(self, text: str) -> None:
        self.send_frame(self.OPCODE_TEXT, text.encode("utf-8"))

    def recv_message(self) -> Optional[str]:
        """Receive one complete WebSocket text message, handling control & fragmented frames."""
        fragments: List[bytes] = []
        msg_opcode: Optional[int] = None

        while True:
            hdr = self._recv_exact(2)
            b0, b1 = hdr[0], hdr[1]
            fin = (b0 & 0x80) != 0
            opcode = b0 & 0x0F
            masked = (b1 & 0x80) != 0
            length = b1 & 0x7F

            if length == 126:
                length = struct.unpack("!H", self._recv_exact(2))[0]
            elif length == 127:
                length = struct.unpack("!Q", self._recv_exact(8))[0]

            mask_key = self._recv_exact(4) if masked else b""
            payload = self._recv_exact(length)
            if masked:
                payload = _mask_bytes(payload, mask_key)

            # Control frames may be interleaved inside fragmented messages
            if opcode == self.OPCODE_PING:
                try:
                    self.send_frame(self.OPCODE_PONG, payload)
                except Exception:
                    pass
                continue
            if opcode == self.OPCODE_PONG:
                continue
            if opcode == self.OPCODE_CLOSE:
                try:
                    self.send_frame(self.OPCODE_CLOSE, b"")
                except Exception:
                    pass
                self.close()
                return None

            if opcode != self.OPCODE_CONT:
                msg_opcode = opcode
                fragments = [payload]
            else:
                fragments.append(payload)

            if fin:
                full = b"".join(fragments)
                if msg_opcode == self.OPCODE_BINARY:
                    return full.decode("utf-8", errors="replace")
                return full.decode("utf-8")

    def close(self) -> None:
        self._closed = True
        sock = self._sock
        self._sock = None
        if sock is not None:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except Exception:
                pass
            try:
                sock.close()
            except Exception:
                pass


EventCallback = Callable[[str, Dict[str, Any], Optional[str]], None]


class CDPClient:
    """Thread-safe Chrome DevTools Protocol client with decoupled event dispatch."""

    def __init__(self) -> None:
        self._ws = RawWebSocket()
        self._next_id = 1
        self._id_lock = threading.Lock()
        self._pending: Dict[int, Tuple[threading.Event, Dict[str, Any]]] = {}
        self._pending_lock = threading.Lock()
        self._listeners: List[EventCallback] = []
        self._event_queue: "queue.Queue[Optional[Tuple[str, Dict[str, Any], Optional[str]]]]" = queue.Queue()
        self._closed = threading.Event()
        self._reader_thread: Optional[threading.Thread] = None
        self._dispatcher_thread: Optional[threading.Thread] = None

    def on_event(self, callback: EventCallback) -> None:
        self._listeners.append(callback)

    def connect(self, ws_url: str, timeout: float = 10.0) -> None:
        self._ws.connect(ws_url, timeout=timeout)
        self._closed.clear()
        self._reader_thread = threading.Thread(target=self._read_loop, name="cdp-reader", daemon=True)
        self._dispatcher_thread = threading.Thread(target=self._dispatch_loop, name="cdp-dispatch", daemon=True)
        self._reader_thread.start()
        self._dispatcher_thread.start()

    @property
    def is_closed(self) -> bool:
        return self._closed.is_set()

    def _read_loop(self) -> None:
        try:
            while not self._closed.is_set():
                text = self._ws.recv_message()
                if text is None:
                    break
                try:
                    msg = json.loads(text)
                except json.JSONDecodeError:
                    continue

                if "id" in msg:
                    msg_id = msg["id"]
                    with self._pending_lock:
                        entry = self._pending.pop(msg_id, None)
                    if entry is not None:
                        evt, holder = entry
                        holder["msg"] = msg
                        evt.set()
                elif "method" in msg:
                    self._event_queue.put(
                        (msg["method"], msg.get("params") or {}, msg.get("sessionId"))
                    )
        except Exception as exc:
            self._fail_all_pending(exc)
        finally:
            self._closed.set()
            self._fail_all_pending(ConnectionError("CDP connection closed"))
            self._event_queue.put(None)

    def _dispatch_loop(self) -> None:
        while True:
            item = self._event_queue.get()
            if item is None:
                break
            method, params, session_id = item
            for cb in list(self._listeners):
                try:
                    cb(method, params, session_id)
                except Exception:
                    pass

    def _fail_all_pending(self, exc: Exception) -> None:
        with self._pending_lock:
            pending = list(self._pending.values())
            self._pending.clear()
        for evt, holder in pending:
            holder["exc"] = exc
            evt.set()

    def call(
        self,
        method: str,
        params: Optional[Dict[str, Any]] = None,
        session_id: Optional[str] = None,
        timeout: float = 15.0,
    ) -> Dict[str, Any]:
        if self._closed.is_set():
            raise ConnectionError("CDP client is closed")

        with self._id_lock:
            req_id = self._next_id
            self._next_id += 1

        payload: Dict[str, Any] = {"id": req_id, "method": method}
        if params is not None:
            payload["params"] = params
        if session_id is not None:
            payload["sessionId"] = session_id

        evt = threading.Event()
        holder: Dict[str, Any] = {}
        with self._pending_lock:
            self._pending[req_id] = (evt, holder)

        try:
            self._ws.send_text(json.dumps(payload, ensure_ascii=False))
        except Exception as exc:
            with self._pending_lock:
                self._pending.pop(req_id, None)
            raise ConnectionError(f"Failed sending CDP request {method}: {exc}") from exc

        if not evt.wait(timeout=timeout):
            with self._pending_lock:
                self._pending.pop(req_id, None)
            raise TimeoutError(f"CDP call timed out after {timeout}s: {method}")

        if "exc" in holder:
            raise holder["exc"]

        msg = holder["msg"]
        if "error" in msg:
            err = msg["error"]
            raise CDPError(err.get("code", -1), err.get("message", str(err)))
        return msg.get("result") or {}

    def close(self) -> None:
        self._closed.set()
        self._ws.close()
        self._fail_all_pending(ConnectionError("CDP client closed"))
        self._event_queue.put(None)
