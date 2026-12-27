# -*- coding: utf-8 -*-
"""Unit & real-Chrome end-to-end verification for ys-cdp-capture."""

import base64
import csv
import hashlib
import http.server
import json
import os
import shutil
import socket
import socketserver
import struct
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import openpyxl

PROJECT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_DIR))

from capture_ys import get_default_data_dir as cap_data_dir, redact_headers, should_capture_request  # noqa: E402
from cdp_client import CDPClient, _mask_bytes  # noqa: E402
from export_excel import export_to_excel, get_default_data_dir as exp_data_dir, resolve_target  # noqa: E402


def _ws_server_send(conn: socket.socket, opcode: int, payload: bytes, fin: bool = True) -> None:
    hdr = bytearray()
    hdr.append((0x80 if fin else 0x00) | (opcode & 0x0F))
    n = len(payload)
    if n < 126:
        hdr.append(n)
    elif n < 65536:
        hdr.append(126)
        hdr.extend(struct.pack("!H", n))
    else:
        hdr.append(127)
        hdr.extend(struct.pack("!Q", n))
    conn.sendall(bytes(hdr) + payload)


def _ws_server_recv_exact(conn: socket.socket, buf: bytearray, n: int) -> bytes:
    while len(buf) < n:
        chunk = conn.recv(65536)
        if not chunk:
            raise ConnectionError("client closed")
        buf.extend(chunk)
    out = bytes(buf[:n])
    del buf[:n]
    return out


def _ws_server_recv_frame(conn: socket.socket, buf: bytearray):
    b0, b1 = _ws_server_recv_exact(conn, buf, 2)
    opcode = b0 & 0x0F
    masked = (b1 & 0x80) != 0
    length = b1 & 0x7F
    if length == 126:
        length = struct.unpack("!H", _ws_server_recv_exact(conn, buf, 2))[0]
    elif length == 127:
        length = struct.unpack("!Q", _ws_server_recv_exact(conn, buf, 8))[0]
    mask_key = _ws_server_recv_exact(conn, buf, 4) if masked else b""
    payload = _ws_server_recv_exact(conn, buf, length)
    if masked:
        payload = _mask_bytes(payload, mask_key)
    return opcode, payload


def test_websocket_and_cdp_protocol() -> None:
    print("[TEST 1] RFC 6455 framing + CDP concurrent call/event...")
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    port = srv.getsockname()[1]

    pong_received = threading.Event()
    server_errors = []

    def serve():
        try:
            conn, _ = srv.accept()
            buf = bytearray()
            while b"\r\n\r\n" not in buf:
                buf.extend(conn.recv(4096))
            sep = buf.index(b"\r\n\r\n")
            hdr_text = bytes(buf[:sep]).decode("iso-8859-1")
            del buf[: sep + 4]
            ws_key = ""
            for line in hdr_text.split("\r\n"):
                if line.lower().startswith("sec-websocket-key:"):
                    ws_key = line.split(":", 1)[1].strip()
            accept = base64.b64encode(
                hashlib.sha1((ws_key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode("ascii")).digest()
            ).decode("ascii")
            resp = (
                "HTTP/1.1 101 Switching Protocols\r\n"
                "Upgrade: websocket\r\n"
                "Connection: Upgrade\r\n"
                f"Sec-WebSocket-Accept: {accept}\r\n"
                "\r\n"
            ).encode("ascii")
            conn.sendall(resp)

            while True:
                try:
                    opcode, payload = _ws_server_recv_frame(conn, buf)
                except (ConnectionError, OSError):
                    break
                if opcode == 0x8:  # CLOSE
                    _ws_server_send(conn, 0x8, b"")
                    break
                if opcode == 0xA:  # PONG
                    if payload == b"ping-check":
                        pong_received.set()
                    continue
                msg = json.loads(payload.decode("utf-8"))
                req_id = msg["id"]
                method = msg["method"]
                if method == "echo.small":
                    _ws_server_send(conn, 0x1, json.dumps({"id": req_id, "result": {"data": "ok"}}).encode("utf-8"))
                elif method == "echo.medium":
                    big = "M" * 10240
                    _ws_server_send(conn, 0x1, json.dumps({"id": req_id, "result": {"data": big}}).encode("utf-8"))
                elif method == "echo.large":
                    # >128KB triggers 64-bit extended length (127)
                    huge = "L" * 200000
                    # Interleave a Ping before final frame
                    _ws_server_send(conn, 0x9, b"ping-check")
                    raw = json.dumps({"id": req_id, "result": {"data": huge}}).encode("utf-8")
                    _ws_server_send(conn, 0x1, raw)
                elif method == "echo.fragmented":
                    raw = json.dumps({"id": req_id, "result": {"data": "F" * 15000}}).encode("utf-8")
                    chunk1, chunk2, chunk3 = raw[:5000], raw[5000:10000], raw[10000:]
                    _ws_server_send(conn, 0x1, chunk1, fin=False)
                    _ws_server_send(conn, 0x0, chunk2, fin=False)
                    _ws_server_send(conn, 0x0, chunk3, fin=True)
                elif method == "echo.event_call":
                    # Trigger an event that itself calls echo.small from callback
                    _ws_server_send(conn, 0x1, json.dumps({"method": "custom.trigger", "params": {"x": 1}}).encode("utf-8"))
                    _ws_server_send(conn, 0x1, json.dumps({"id": req_id, "result": {"triggered": True}}).encode("utf-8"))
            conn.close()
        except Exception as exc:
            server_errors.append(exc)
        finally:
            srv.close()

    t = threading.Thread(target=serve, daemon=True)
    t.start()

    client = CDPClient()
    nested_event_done = threading.Event()
    nested_result = {}

    def on_evt(method, params, sid):
        if method == "custom.trigger":
            # Calling client.call() inside event callback must NOT deadlock
            nested_result["val"] = client.call("echo.small", timeout=3.0)
            nested_event_done.set()

    client.on_event(on_evt)
    client.connect(f"ws://127.0.0.1:{port}/devtools/browser/test")

    assert client.call("echo.small")["data"] == "ok"
    assert len(client.call("echo.medium")["data"]) == 10240
    assert len(client.call("echo.large")["data"]) == 200000
    assert pong_received.wait(timeout=2.0), "Client did not reply Pong to server Ping"
    assert len(client.call("echo.fragmented")["data"]) == 15000
    assert client.call("echo.event_call")["triggered"] is True
    assert nested_event_done.wait(timeout=3.0), "Event callback deadlocked or failed"
    assert nested_result["val"]["data"] == "ok"

    client.close()
    t.join(timeout=2.0)
    assert not server_errors, f"Server errors: {server_errors}"
    print("  PASS: small, 10KB(16-bit), 200KB(64-bit), Ping/Pong, fragmented, nested event call")


def test_redaction_and_export_excel() -> None:
    print("[TEST 2] Header redaction + Excel export (tree/list/detail + --code-prefix 80)...")
    redacted = redact_headers(
        {
            "Cookie": "yht_access_token=abc",
            "Authorization": "Bearer xyz",
            "X-XSRF-Token": "123",
            "Set-Cookie": "sid=999",
            "yht_access_token": "secret",
            "domain-key": "productcenter",
            "Content-Type": "application/json",
        }
    )
    assert redacted["Cookie"] == "[REDACTED]"
    assert redacted["Authorization"] == "[REDACTED]"
    assert redacted["X-XSRF-Token"] == "[REDACTED]"
    assert redacted["Set-Cookie"] == "[REDACTED]"
    assert redacted["yht_access_token"] == "[REDACTED]"
    assert redacted["domain-key"] == "productcenter"
    assert redacted["Content-Type"] == "application/json"

    assert should_capture_request("https://c2.yonyoucloud.com/iuap-apdoc-material/bill/list", "Fetch", "application/json")
    assert not should_capture_request("https://c2.yonyoucloud.com/static/uba-init.js", "Script", "application/javascript")
    assert not should_capture_request("https://design.yonyoucloud.com/static/ucf/ubasdk/collect", "XHR", "application/json")
    assert not should_capture_request("https://other.example.com/api/data", "Fetch", "application/json", all_domains=False)

    tmp_dir = Path(tempfile.mkdtemp(prefix="ys_export_test_"))
    try:
        tree_cap = {
            "seq": 1,
            "service_code": "pc_managementclass",
            "path": "/iuap-apdoc-material/bill/querytree",
            "response_body": {
                "code": "200",
                "data": [
                    {
                        "code": "10",
                        "name": {"zh_CN": "原材料", "en_US": "Raw"},
                        "children": [{"code": "1001", "name": {"zh_CN": "基础化工"}, "children": []}],
                    },
                    {
                        "code": "80",
                        "name": {"zh_CN": "费用类采购", "en_US": "Expense"},
                        "children": [
                            {
                                "code": "8001",
                                "name": {"zh_CN": "咨询服务类"},
                                "children": [
                                    {"code": "800110", "name": {"zh_CN": "咨询服务费"}, "children": []}
                                ],
                            }
                        ],
                    },
                ],
            },
        }
        list_cap = {
            "seq": 2,
            "service_code": "pc_product",
            "path": "/iuap-apdoc-material/bill/list",
            "response_body": {
                "code": "200",
                "data": {
                    "recordCount": 2,
                    "recordList": [
                        {"code": "1001000001", "name": {"zh_CN": "聚偏氟乙烯"}, "unit_name": "kg"},
                        {"code": "800110000001", "name": {"zh_CN": "咨询服务费"}, "unit_name": "次"},
                    ],
                },
            },
        }
        detail_cap = {
            "seq": 3,
            "service_code": "pc_product",
            "path": "/iuap-apdoc-material/bill/detail",
            "response_body": {
                "code": "200",
                "data": {
                    "code": "800110000001",
                    "name": {"zh_CN": "咨询服务费"},
                    "productApplyRange": [
                        {"orgCode": "GF", "orgName": "公司A"},
                        {"orgCode": "KJ", "orgName": "公司B"},
                    ],
                },
            },
        }
        (tmp_dir / "0001_120000_pc_managementclass_querytree.json").write_text(
            json.dumps(tree_cap, ensure_ascii=False), encoding="utf-8"
        )
        (tmp_dir / "0002_120001_pc_product_list.json").write_text(
            json.dumps(list_cap, ensure_ascii=False), encoding="utf-8"
        )
        (tmp_dir / "0003_120002_pc_product_detail.json").write_text(
            json.dumps(detail_cap, ensure_ascii=False), encoding="utf-8"
        )

        # Export filtered by --code-prefix 80
        out_80 = export_to_excel(tmp_dir, code_prefix="80")
        wb = openpyxl.load_workbook(out_80)
        assert "索引_Index" in wb.sheetnames
        assert len(wb.sheetnames) == 5, f"Expected 5 sheets, got {wb.sheetnames}"

        tree_ws = wb["0001_pc_managementclass"]
        # Header + 3 nodes under 80 (80, 8001, 800110)
        assert tree_ws.max_row == 4, f"Expected 4 rows in tree sheet, got {tree_ws.max_row}"
        headers = [c.value for c in tree_ws[1]]
        assert "_path_codes" in headers and "_path_names" in headers
        last_row = {headers[i]: tree_ws.cell(4, i + 1).value for i in range(len(headers))}
        assert last_row["_level"] == 3
        assert last_row["_path_codes"] == "80/8001/800110"
        assert last_row["_path_names"] == "费用类采购/咨询服务类/咨询服务费"
        assert last_row["name"] == "咨询服务费"

        list_ws = wb["0002_pc_product"]
        assert list_ws.max_row == 2, f"Expected 1 filtered row + header, got {list_ws.max_row}"
        wb.close()
        print("  PASS: redaction rules, tree flattening, zh_CN unwrap, --code-prefix 80 filter")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def test_real_chrome_e2e() -> None:
    print("[TEST 3] Real Chrome CDP end-to-end (main page + iframe + >70KB payload + POST body)...")
    large_records = [
        {
            "code": f"800110{i:06d}",
            "name": {"zh_CN": f"测试费用物料_{i}"},
            "memo": "用于验证超过70KB大响应体不被截断的完整备注信息_" * 4,
            "unit_name": "次",
        }
        for i in range(1, 320)
    ]
    large_payload = json.dumps(
        {"code": "200", "message": "操作成功", "data": {"recordCount": len(large_records), "recordList": large_records}},
        ensure_ascii=False,
    ).encode("utf-8")
    assert len(large_payload) > 70_000, f"Expected >70KB payload, got {len(large_payload)}"

    tree_payload = json.dumps(
        {
            "code": "200",
            "message": "操作成功",
            "data": [
                {
                    "code": "80",
                    "name": {"zh_CN": "费用类采购"},
                    "children": [
                        {
                            "code": "8001",
                            "name": {"zh_CN": "咨询服务类"},
                            "children": [{"code": "800110", "name": {"zh_CN": "咨询服务费"}, "children": []}],
                        }
                    ],
                }
            ],
        },
        ensure_ascii=False,
    ).encode("utf-8")

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def do_GET(self):
            if self.path.startswith("/iframe"):
                html = (
                    "<!doctype html><html><body>iframe"
                    "<script>"
                    "fetch('/api/bill/querytree?serviceCode=pc_managementclass', {"
                    "  method: 'POST',"
                    "  headers: {'Content-Type': 'application/json', 'domain-key': 'productcenter'},"
                    "  body: JSON.stringify({code: '80', includeChildren: true})"
                    "});"
                    "</script></body></html>"
                ).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(html)))
                self.end_headers()
                self.wfile.write(html)
            else:
                html = (
                    "<!doctype html><html><body>main"
                    "<iframe src='/iframe'></iframe>"
                    "<script>"
                    "fetch('/api/bill/list?serviceCode=pc_product', {"
                    "  method: 'POST',"
                    "  headers: {'Content-Type': 'application/json', 'domain-key': 'productcenter', 'Authorization': 'Bearer demo-secret'},"
                    "  body: JSON.stringify({pageSize: 500, category: '80'})"
                    "});"
                    "</script></body></html>"
                ).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(html)))
                self.end_headers()
                self.wfile.write(html)

        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0"))
            if length:
                _ = self.rfile.read(length)
            body = tree_payload if "querytree" in self.path else large_payload
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Set-Cookie", "demo_session=xyz")
            self.end_headers()
            self.wfile.write(body)

    httpd = socketserver.TCPServer(("127.0.0.1", 0), Handler)
    http_port = httpd.server_address[1]
    http_thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    http_thread.start()

    tmp_root = Path(tempfile.mkdtemp(prefix="ys_e2e_test_"))
    tmp_profile = tmp_root / "profile"
    tmp_out = tmp_root / "captures"

    try:
        proc = subprocess.run(
            [
                sys.executable,
                str(PROJECT_DIR / "capture_ys.py"),
                "--port",
                "9229",
                "--all-domains",
                "--headless-test",
                "--duration",
                "6",
                "--profile-dir",
                str(tmp_profile),
                "--out-dir",
                str(tmp_out),
                "--url",
                f"http://127.0.0.1:{http_port}/",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
        )
        print("  capture_ys stdout:\n" + "\n".join("    " + ln for ln in proc.stdout.strip().splitlines()))
        if proc.returncode != 0:
            print("  capture_ys stderr:\n" + proc.stderr)
            raise AssertionError(f"capture_ys exited with {proc.returncode}")

        json_files = sorted(tmp_out.glob("*.json"))
        assert len(json_files) >= 2, f"Expected >=2 captured JSON files (main+iframe), got {[f.name for f in json_files]}"

        captures = [json.loads(f.read_text(encoding="utf-8")) for f in json_files]
        list_cap = next((c for c in captures if c.get("service_code") == "pc_product"), None)
        tree_cap = next((c for c in captures if c.get("service_code") == "pc_managementclass"), None)

        assert list_cap is not None, "Main-page bill/list capture missing!"
        assert tree_cap is not None, "Iframe querytree capture missing!"
        assert list_cap["request_body"] == {"pageSize": 500, "category": "80"}, f"Unexpected list POST body: {list_cap['request_body']}"
        assert tree_cap["request_body"] == {"code": "80", "includeChildren": True}, f"Unexpected tree POST body: {tree_cap['request_body']}"
        assert list_cap["response_size_bytes"] > 70_000, f"List response truncated: {list_cap['response_size_bytes']}"
        assert len(list_cap["response_body"]["data"]["recordList"]) == 319
        # Verify redaction happened in live capture
        auth_val = next((v for k, v in list_cap["request_headers"].items() if k.lower() == "authorization"), None)
        assert auth_val == "[REDACTED]", f"Expected Authorization redacted, got {auth_val}"

        # Verify index.csv
        with open(tmp_out / "index.csv", "r", encoding="utf-8-sig") as f:
            idx_rows = list(csv.DictReader(f))
        assert len(idx_rows) == len(json_files)
        sc_set = {r["service_code"] for r in idx_rows}
        assert "pc_product" in sc_set and "pc_managementclass" in sc_set

        # Verify export_excel.py converts captured session cleanly
        xlsx_path = export_to_excel(tmp_out, code_prefix="80")
        wb = openpyxl.load_workbook(xlsx_path)
        assert "索引_Index" in wb.sheetnames
        assert len(wb.sheetnames) >= 3
        wb.close()
        print("  PASS: real Chrome main+iframe capture, >70KB untruncated JSON, POST body, redaction, index.csv, Excel export")
    finally:
        httpd.shutdown()
        httpd.server_close()
        # Give Chrome process a brief moment to release profile lock before cleanup
        time.sleep(0.5)
        shutil.rmtree(tmp_root, ignore_errors=True)


def test_default_data_dir_isolation() -> None:
    print("[TEST 4] External default data dir & YS_CDP_DATA_DIR override...")
    old_env = os.environ.pop("YS_CDP_DATA_DIR", None)
    tmp_data = Path(tempfile.mkdtemp(prefix="ys_cdp_datadir_"))
    try:
        default_cap = cap_data_dir()
        default_exp = exp_data_dir()
        assert default_cap == default_exp
        assert default_cap == (Path.home() / ".yonsuite-cdp-capture").resolve()
        assert not str(default_cap).startswith(str(PROJECT_DIR)), f"Data dir must be outside skill folder: {default_cap}"

        os.environ["YS_CDP_DATA_DIR"] = str(tmp_data)
        assert cap_data_dir() == tmp_data.resolve()
        assert exp_data_dir() == tmp_data.resolve()

        old_sess = tmp_data / "captures" / "20260101_000001"
        new_sess = tmp_data / "captures" / "20260101_000002"
        old_sess.mkdir(parents=True)
        new_sess.mkdir(parents=True)
        os.utime(old_sess, (1700000000, 1700000000))
        os.utime(new_sess, (1700000100, 1700000100))

        resolved = resolve_target("latest", PROJECT_DIR)
        assert resolved == new_sess.resolve(), f"Expected newest session {new_sess}, got {resolved}"
        print("  PASS: data dir isolated outside skill dir, YS_CDP_DATA_DIR & latest resolution verified")
    finally:
        if old_env is None:
            os.environ.pop("YS_CDP_DATA_DIR", None)
        else:
            os.environ["YS_CDP_DATA_DIR"] = old_env
        shutil.rmtree(tmp_data, ignore_errors=True)


if __name__ == "__main__":
    test_websocket_and_cdp_protocol()
    test_redaction_and_export_excel()
    test_real_chrome_e2e()
    test_default_data_dir_isolation()
    print("\nALL TESTS PASSED!")
