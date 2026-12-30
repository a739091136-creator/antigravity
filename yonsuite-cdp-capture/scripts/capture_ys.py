# -*- coding: utf-8 -*-
"""YonSuite JSON Packet Capture Tool (Python + Chrome DevTools Protocol).

Launches (or attaches to) a dedicated Chrome debugging instance, automatically
attaches to all pages and nested OOPIF iframes, captures complete business JSON
requests (full URL + POST body + untruncated JSON response), redacts sensitive
headers by default, writes each response to disk, and maintains a live index.csv.
"""

import argparse
import base64
import csv
import datetime
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.parse
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from cdp_client import CDPClient, get_browser_ws_url


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


SENSITIVE_HEADER_KEYWORDS = (
    "cookie",
    "token",
    "auth",
    "secret",
    "session",
    "xsrf",
    "csrf",
    "apikey",
    "api-key",
)

NOISE_SUBSTRINGS = (
    "ubasdk",
    "uba-",
    "/heartbeat",
    "/ping",
    "/log/upload",
    "/monitor/",
    "/collect",
    "sockjs",
    "/static/",
    "browsing-history",
    "msg/unread",
    "notice/count",
    "favicon.ico",
)

STATIC_EXTENSIONS = (
    ".js",
    ".css",
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".svg",
    ".woff",
    ".woff2",
    ".ttf",
    ".ico",
    ".map",
    ".webp",
    ".mp4",
    ".mp3",
)

INDEX_FIELDS = [
    "seq",
    "captured_at",
    "method",
    "status",
    "service_code",
    "billnum",
    "path",
    "record_count",
    "response_kb",
    "file",
    "url",
]


def get_default_data_dir() -> Path:
    """Return runtime data directory outside the skill/repo folder."""
    env_dir = os.environ.get("YS_CDP_DATA_DIR", "").strip()
    if env_dir:
        return Path(env_dir).expanduser().resolve()
    return (Path.home() / ".yonsuite-cdp-capture").resolve()


def find_chrome_path(explicit_path: Optional[str] = None) -> Optional[str]:
    """Find installed Google Chrome executable (Windows/macOS/Linux)."""
    if explicit_path:
        return explicit_path if os.path.isfile(explicit_path) else None

    candidates = [
        os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), r"Google\Chrome\Application\chrome.exe"),
        os.path.join(
            os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
            r"Google\Chrome\Application\chrome.exe",
        ),
        os.path.join(
            os.environ.get("LocalAppData", ""),
            r"Google\Chrome\Application\chrome.exe",
        ),
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    ]
    for path in candidates:
        if path and os.path.isfile(path):
            return path
    for cmd in ("google-chrome", "chromium", "chromium-browser"):
        found = shutil.which(cmd)
        if found:
            return found
    return None


def wait_for_cdp(port: int, timeout: float = 15.0) -> Optional[str]:
    """Poll local Chrome CDP port until browser WebSocket URL is available."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            return get_browser_ws_url(port=port, timeout=1.5)
        except Exception:
            time.sleep(0.3)
    return None


def launch_chrome(
    chrome_path: str,
    port: int,
    profile_dir: Path,
    initial_url: str = "about:blank",
    headless_test: bool = False,
) -> subprocess.Popen:
    """Launch Chrome with dedicated user-data-dir and remote debugging enabled."""
    profile_dir.mkdir(parents=True, exist_ok=True)
    args = [
        chrome_path,
        f"--remote-debugging-port={port}",
        f"--user-data-dir={str(profile_dir)}",
        "--no-first-run",
        "--no-default-browser-check",
    ]
    if headless_test:
        args.extend(["--headless=new", "--disable-gpu", "--window-size=1280,800"])
    args.append(initial_url)

    return subprocess.Popen(
        args,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def redact_headers(headers: Optional[Dict[str, Any]], include_raw: bool = False) -> Dict[str, Any]:
    """Redact sensitive authentication/cookie/token headers unless include_raw=True."""
    if not headers:
        return {}
    if include_raw:
        return dict(headers)
    out: Dict[str, Any] = {}
    for k, v in headers.items():
        lower_k = str(k).lower()
        if any(kw in lower_k for kw in SENSITIVE_HEADER_KEYWORDS):
            out[k] = "[REDACTED]"
        else:
            out[k] = v
    return out


def should_capture_request(
    url: str,
    resource_type: str,
    mime_type: str,
    all_domains: bool = False,
) -> bool:
    """Decide whether a completed network request is a target business JSON API."""
    if not url or not (url.startswith("http://") or url.startswith("https://")):
        return False

    parsed = urllib.parse.urlparse(url)
    host = (parsed.hostname or "").lower()
    path_lower = (parsed.path or "").lower()
    url_lower = url.lower()

    if not all_domains:
        if host != "yonyoucloud.com" and not host.endswith(".yonyoucloud.com"):
            return False

    if any(path_lower.endswith(ext) for ext in STATIC_EXTENSIONS):
        return False

    if any(noise in url_lower for noise in NOISE_SUBSTRINGS):
        return False

    rt = (resource_type or "").lower()
    mt = (mime_type or "").lower()
    if rt in ("xhr", "fetch"):
        return True
    if "json" in mt:
        return True
    return False


def _count_tree_nodes(nodes: Any) -> int:
    if isinstance(nodes, dict):
        total = 1
        for key in ("children", "childs", "subList", "nodes"):
            child_list = nodes.get(key)
            if isinstance(child_list, list):
                total += _count_tree_nodes(child_list)
        return total
    if isinstance(nodes, list):
        return sum(_count_tree_nodes(item) for item in nodes if isinstance(item, dict))
    return 0


def compute_record_count(resp_obj: Any) -> Optional[int]:
    """Estimate number of business records or tree nodes inside a YonSuite JSON response."""
    if isinstance(resp_obj, list):
        return len(resp_obj)
    if not isinstance(resp_obj, dict):
        return None

    data = resp_obj.get("data")
    if data is None:
        return None

    if isinstance(data, list):
        has_children = any(
            isinstance(item, dict)
            and any(isinstance(item.get(k), list) and len(item.get(k)) > 0 for k in ("children", "childs", "subList", "nodes"))
            for item in data
        )
        return _count_tree_nodes(data) if has_children else len(data)

    if isinstance(data, dict):
        for list_key in ("recordList", "list", "rows", "records", "items"):
            val = data.get(list_key)
            if isinstance(val, list):
                return len(val)
        for tree_key in ("children", "childs", "subList", "nodes"):
            val = data.get(tree_key)
            if isinstance(val, list):
                return _count_tree_nodes(data)
        if "recordCount" in data and isinstance(data["recordCount"], int):
            return data["recordCount"]
        return 1
    return None


def _extract_meta(url: str, req_body: Any) -> Tuple[str, str, Dict[str, Any]]:
    parsed = urllib.parse.urlparse(url)
    raw_qs = urllib.parse.parse_qs(parsed.query, keep_blank_values=True)
    query_flat: Dict[str, Any] = {k: (v[0] if len(v) == 1 else v) for k, v in raw_qs.items()}

    service_code = str(query_flat.get("serviceCode") or query_flat.get("servicecode") or "")
    billnum = str(
        query_flat.get("billnum")
        or query_flat.get("switchBillNum")
        or query_flat.get("billNo")
        or query_flat.get("busiObj")
        or ""
    )

    if isinstance(req_body, dict):
        if not service_code:
            service_code = str(req_body.get("serviceCode") or req_body.get("servicecode") or "")
        if not billnum:
            billnum = str(
                req_body.get("billnum")
                or req_body.get("billNo")
                or req_body.get("switchBillNum")
                or ""
            )

    return service_code, billnum, query_flat


def _make_slug(service_code: str, path: str) -> str:
    parts: List[str] = []
    if service_code:
        parts.append(service_code)
    segs = [s for s in path.strip("/").split("/") if s]
    if segs:
        parts.extend(segs[-2:])
    raw = "_".join(parts) if parts else "api"
    slug = re.sub(r"[^A-Za-z0-9._-]+", "_", raw).strip("_")
    return slug[:64] or "api"


class YSCaptureSession:
    """Captures YonSuite JSON API calls across all browser pages and OOPIF iframes."""

    def __init__(
        self,
        out_dir: Path,
        all_domains: bool = False,
        include_raw_headers: bool = False,
    ) -> None:
        self.out_dir = out_dir
        self.all_domains = all_domains
        self.include_raw_headers = include_raw_headers
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self.index_path = self.out_dir / "index.csv"

        self.client = CDPClient()
        self._enabled_sessions: Set[str] = set()
        self._enabled_targets: Set[str] = set()
        self._page_sessions: List[str] = []
        self._sessions_lock = threading.Lock()
        self._in_flight: Dict[Tuple[Optional[str], str], Dict[str, Any]] = {}
        self._flight_lock = threading.Lock()
        self._work_queue: "queue.Queue[Optional[Tuple[Any, ...]]]" = queue.Queue()
        self._worker_thread: Optional[threading.Thread] = None
        self._seq = 0
        self._seq_lock = threading.Lock()
        self._stop_event = threading.Event()

        self._init_index_csv()

    def _init_index_csv(self) -> None:
        if not self.index_path.exists():
            with open(self.index_path, "w", encoding="utf-8-sig", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=INDEX_FIELDS)
                writer.writeheader()

    @property
    def captured_count(self) -> int:
        with self._seq_lock:
            return self._seq

    def start(self, ws_url: str, navigate_url: Optional[str] = None) -> None:
        self.client.on_event(self._on_cdp_event)
        self.client.connect(ws_url)

        self._worker_thread = threading.Thread(target=self._worker_loop, name="ys-worker", daemon=True)
        self._worker_thread.start()

        # Auto-attach both existing AND future page & iframe targets (flat session mode, never pause)
        self.client.call(
            "Target.setAutoAttach",
            {"autoAttach": True, "waitForDebuggerOnStart": False, "flatten": True},
        )

        # Wait briefly for auto-attached page session before navigating
        if navigate_url:
            deadline = time.time() + 3.0
            while time.time() < deadline:
                with self._sessions_lock:
                    if self._page_sessions:
                        break
                time.sleep(0.05)

            # Fallback if no page session arrived via auto-attach
            with self._sessions_lock:
                first_page_session = self._page_sessions[0] if self._page_sessions else None
            if first_page_session is None:
                targets_resp = self.client.call("Target.getTargets")
                for info in targets_resp.get("targetInfos", []):
                    ttype = info.get("type", "")
                    tid = info.get("targetId")
                    if ttype == "page" and tid:
                        try:
                            res = self.client.call("Target.attachToTarget", {"targetId": tid, "flatten": True})
                            sid = res.get("sessionId")
                            if sid:
                                self._enable_session(sid, ttype, target_id=tid)
                                first_page_session = sid
                                break
                        except Exception:
                            pass

            if first_page_session:
                try:
                    self.client.call("Page.enable", {}, session_id=first_page_session)
                    self.client.call("Page.navigate", {"url": navigate_url}, session_id=first_page_session)
                except Exception:
                    pass

    def _resume_if_waiting(self, session_id: str) -> None:
        try:
            self.client.call("Runtime.runIfWaitingForDebugger", {}, session_id=session_id, timeout=3.0)
        except Exception:
            pass

    def _enable_session(
        self,
        session_id: str,
        target_type: str,
        target_id: Optional[str] = None,
        waiting_for_debugger: bool = False,
    ) -> None:
        if target_type not in ("page", "iframe"):
            if waiting_for_debugger:
                self._resume_if_waiting(session_id)
            return
        with self._sessions_lock:
            if session_id in self._enabled_sessions or (target_id and target_id in self._enabled_targets):
                already = True
            else:
                already = False
                self._enabled_sessions.add(session_id)
                if target_id:
                    self._enabled_targets.add(target_id)
                if target_type == "page":
                    self._page_sessions.append(session_id)

        if already:
            self._resume_if_waiting(session_id)
            return

        try:
            self.client.call(
                "Network.enable",
                {
                    "maxTotalBufferSize": 50_000_000,
                    "maxResourceBufferSize": 20_000_000,
                },
                session_id=session_id,
                timeout=10.0,
            )
        except Exception:
            pass

        # Also enable nested auto-attach so OOPIFs inside pages are captured
        try:
            self.client.call(
                "Target.setAutoAttach",
                {"autoAttach": True, "waitForDebuggerOnStart": False, "flatten": True},
                session_id=session_id,
                timeout=5.0,
            )
        except Exception:
            pass

        # Always resume newly attached popups/OOPIFs (Chrome may pause window.open popups even with waitForDebuggerOnStart=False)
        self._resume_if_waiting(session_id)

    def _on_cdp_event(self, method: str, params: Dict[str, Any], session_id: Optional[str]) -> None:
        if method == "Target.attachedToTarget":
            sid = params.get("sessionId")
            tinfo = params.get("targetInfo") or {}
            ttype = tinfo.get("type", "")
            tid = tinfo.get("targetId")
            waiting = bool(params.get("waitingForDebugger"))
            if sid and (ttype in ("page", "iframe") or waiting):
                self._work_queue.put(("attach", sid, ttype, tid, waiting))
            return

        if method == "Network.requestWillBeSent":
            req_id = params.get("requestId")
            req = params.get("request") or {}
            if not req_id:
                return
            key = (session_id, req_id)
            with self._flight_lock:
                self._in_flight[key] = {
                    "url": req.get("url", ""),
                    "method": req.get("method", "GET"),
                    "request_headers": req.get("headers") or {},
                    "post_data": req.get("postData"),
                    "has_post_data": bool(req.get("hasPostData")),
                    "resource_type": params.get("type", ""),
                    "status": None,
                    "status_text": "",
                    "mime_type": "",
                    "response_headers": {},
                }
            return

        if method == "Network.responseReceived":
            req_id = params.get("requestId")
            resp = params.get("response") or {}
            if not req_id:
                return
            key = (session_id, req_id)
            with self._flight_lock:
                entry = self._in_flight.get(key)
                if entry is not None:
                    entry["status"] = resp.get("status")
                    entry["status_text"] = resp.get("statusText", "")
                    entry["mime_type"] = resp.get("mimeType", "")
                    entry["response_headers"] = resp.get("headers") or {}
                    if not entry["resource_type"] and params.get("type"):
                        entry["resource_type"] = params.get("type", "")
            return

        if method == "Network.loadingFailed":
            req_id = params.get("requestId")
            if req_id:
                with self._flight_lock:
                    self._in_flight.pop((session_id, req_id), None)
            return

        if method == "Network.loadingFinished":
            req_id = params.get("requestId")
            if not req_id:
                return
            key = (session_id, req_id)
            with self._flight_lock:
                entry = self._in_flight.pop(key, None)
            if entry is not None:
                self._work_queue.put(("finish", session_id, req_id, entry))

    def _worker_loop(self) -> None:
        while not self._stop_event.is_set():
            item = self._work_queue.get()
            if item is None:
                break
            kind = item[0]
            if kind == "attach":
                _, sid, ttype, tid, waiting = item
                self._enable_session(sid, ttype, target_id=tid, waiting_for_debugger=waiting)
            elif kind == "finish":
                _, sid, req_id, entry = item
                self._handle_finished_request(sid, req_id, entry)

    def _handle_finished_request(
        self,
        session_id: Optional[str],
        request_id: str,
        entry: Dict[str, Any],
    ) -> None:
        url = entry["url"]
        if not should_capture_request(
            url=url,
            resource_type=entry.get("resource_type", ""),
            mime_type=entry.get("mime_type", ""),
            all_domains=self.all_domains,
        ):
            return

        try:
            body_res = self.client.call(
                "Network.getResponseBody",
                {"requestId": request_id},
                session_id=session_id,
                timeout=15.0,
            )
        except Exception:
            return

        raw_body = body_res.get("body", "")
        if body_res.get("base64Encoded"):
            try:
                raw_body = base64.b64decode(raw_body).decode("utf-8", errors="replace")
            except Exception:
                return

        if not raw_body or not raw_body.strip():
            return

        try:
            parsed_resp = json.loads(raw_body)
        except json.JSONDecodeError:
            # Skip non-JSON 2xx responses (HTML/text noise)
            return

        if not isinstance(parsed_resp, (dict, list)):
            return

        # Resolve full POST body if present
        raw_post = entry.get("post_data")
        if entry.get("has_post_data") and not raw_post:
            try:
                post_res = self.client.call(
                    "Network.getRequestPostData",
                    {"requestId": request_id},
                    session_id=session_id,
                    timeout=5.0,
                )
                raw_post = post_res.get("postData")
            except Exception:
                raw_post = None

        parsed_post: Any = raw_post
        if isinstance(raw_post, str) and raw_post.strip():
            try:
                parsed_post = json.loads(raw_post)
            except json.JSONDecodeError:
                parsed_post = raw_post

        parsed_url = urllib.parse.urlparse(url)
        service_code, billnum, query_flat = _extract_meta(url, parsed_post)
        record_count = compute_record_count(parsed_resp)
        resp_size_bytes = len(raw_body.encode("utf-8"))
        resp_kb = round(resp_size_bytes / 1024.0, 2)

        now = datetime.datetime.now().astimezone()
        with self._seq_lock:
            self._seq += 1
            seq = self._seq

        slug = _make_slug(service_code, parsed_url.path)
        filename = f"{seq:04d}_{now.strftime('%H%M%S')}_{slug}.json"
        filepath = self.out_dir / filename

        record = {
            "seq": seq,
            "captured_at": now.isoformat(timespec="seconds"),
            "method": entry["method"],
            "url": url,
            "path": parsed_url.path,
            "query": query_flat,
            "service_code": service_code,
            "billnum": billnum,
            "status": entry["status"],
            "request_headers": redact_headers(entry.get("request_headers"), self.include_raw_headers),
            "request_body": parsed_post,
            "response_headers": redact_headers(entry.get("response_headers"), self.include_raw_headers),
            "response_body": parsed_resp,
            "response_size_bytes": resp_size_bytes,
        }

        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(record, f, ensure_ascii=False, indent=2)

        with open(self.index_path, "a", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=INDEX_FIELDS)
            writer.writerow(
                {
                    "seq": seq,
                    "captured_at": record["captured_at"],
                    "method": entry["method"],
                    "status": entry["status"],
                    "service_code": service_code,
                    "billnum": billnum,
                    "path": parsed_url.path,
                    "record_count": "" if record_count is None else record_count,
                    "response_kb": resp_kb,
                    "file": filename,
                    "url": url,
                }
            )

        cnt_str = f"{record_count}条" if record_count is not None else "-"
        sc_str = service_code or "-"
        print(
            f"[{seq:04d}] {now.strftime('%H:%M:%S')} {entry['method']} {entry['status']} | "
            f"{sc_str} | {parsed_url.path} | {cnt_str} | {resp_kb:.1f}KB -> {filename}",
            flush=True,
        )

    def stop(self) -> None:
        self._stop_event.set()
        self._work_queue.put(None)
        self.client.close()
        if self._worker_thread is not None:
            self._worker_thread.join(timeout=3.0)


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    data_dir = get_default_data_dir()
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")

    parser = argparse.ArgumentParser(
        description="YonSuite JSON 抓包工具 (Python + Chrome DevTools Protocol)"
    )
    parser.add_argument("--port", type=int, default=9222, help="Chrome 远程调试端口 (默认 9222)")
    parser.add_argument("--chrome-path", type=str, default=None, help="Chrome 可执行文件路径")
    parser.add_argument(
        "--profile-dir",
        type=str,
        default=str(data_dir / "chrome_profile"),
        help="专用调试 Chrome 用户数据目录 (默认位于 ~/.yonsuite-cdp-capture/chrome_profile，保持登录态)",
    )
    parser.add_argument(
        "--out-dir",
        type=str,
        default=str(data_dir / "captures" / ts),
        help="本次抓包输出目录 (默认位于 ~/.yonsuite-cdp-capture/captures/<时间戳>)",
    )
    parser.add_argument(
        "--url",
        type=str,
        default="https://c2.yonyoucloud.com/",
        help="首次启动 Chrome 打开的初始页面",
    )
    parser.add_argument(
        "--open-url",
        type=str,
        default=None,
        help="可选：启动或附加到已有 Chrome 后自动新开标签页访问该 URL（立即开始抓包）",
    )
    parser.add_argument(
        "--no-launch",
        action="store_true",
        help="不自动启动 Chrome，仅连接已有调试端口",
    )
    parser.add_argument(
        "--all-domains",
        action="store_true",
        help="捕获所有域名的 JSON 接口 (默认仅捕获 *.yonyoucloud.com)",
    )
    parser.add_argument(
        "--include-raw-headers",
        action="store_true",
        help="保留原始请求/响应头不脱敏 (默认自动脱敏 Cookie/Token)",
    )
    parser.add_argument(
        "--headless-test",
        action="store_true",
        help="内部测试参数：无头模式启动 Chrome，退出时自动关闭该进程",
    )
    parser.add_argument(
        "--duration",
        type=float,
        default=0.0,
        help="可选：运行指定秒数后自动退出 (0 表示持续运行直到 Ctrl+C)",
    )
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    script_dir = Path(__file__).resolve().parent
    out_dir = Path(args.out_dir).resolve()
    profile_dir = Path(args.profile_dir).resolve()

    chrome_proc: Optional[subprocess.Popen] = None
    launched_fresh = False

    ws_url = None
    try:
        ws_url = get_browser_ws_url(port=args.port, timeout=1.0)
        print(f"[INFO] 检测到端口 {args.port} 上已有 Chrome 调试实例，直接连接。", flush=True)
    except Exception:
        ws_url = None

    if ws_url is None:
        if args.no_launch:
            print(f"[ERROR] 端口 {args.port} 未开启 Chrome 远程调试，且指定了 --no-launch。", file=sys.stderr)
            return 1
        chrome_exe = find_chrome_path(args.chrome_path)
        if not chrome_exe:
            print("[ERROR] 未找到 Chrome 安装路径，请通过 --chrome-path 指定 chrome.exe。", file=sys.stderr)
            return 1
        print(f"[INFO] 正在启动专用调试 Chrome (端口 {args.port})...", flush=True)
        print(f"[INFO] 用户目录: {profile_dir}", flush=True)
        # Launch on about:blank first so CDP Network.enable is active before first navigation
        chrome_proc = launch_chrome(
            chrome_path=chrome_exe,
            port=args.port,
            profile_dir=profile_dir,
            initial_url="about:blank",
            headless_test=args.headless_test,
        )
        launched_fresh = True
        ws_url = wait_for_cdp(port=args.port, timeout=15.0)
        if not ws_url:
            print(f"[ERROR] 等待 Chrome 调试端口 {args.port} 超时。", file=sys.stderr)
            if chrome_proc and chrome_proc.poll() is None:
                chrome_proc.terminate()
            return 1

    session = YSCaptureSession(
        out_dir=out_dir,
        all_domains=args.all_domains,
        include_raw_headers=args.include_raw_headers,
    )

    try:
        initial_nav = (args.open_url or args.url) if launched_fresh else None
        session.start(ws_url, navigate_url=initial_nav)
        if not launched_fresh and args.open_url:
            try:
                session.client.send("Target.createTarget", {"url": args.open_url})
                print(f"[INFO] 已在现有 Chrome 实例新开标签页: {args.open_url}", flush=True)
            except Exception as exc:
                print(f"[WARN] 新开标签页失败: {exc}", flush=True)
        print("=" * 72, flush=True)
        print("[READY] YonSuite JSON 抓包已启动!", flush=True)
        print(f"  输出目录 : {out_dir}", flush=True)
        print(f"  域名过滤 : {'全部域名' if args.all_domains else '*.yonyoucloud.com'}", flush=True)
        print(f"  敏感头   : {'保留原始头' if args.include_raw_headers else '已自动脱敏 Cookie/Token'}", flush=True)
        print("  使用方法 : 在弹出的 Chrome 里登录并点击任意菜单，业务 JSON 将自动落盘。", flush=True)
        print("  退出方式 : 按 Ctrl+C 停止抓包。", flush=True)
        print("=" * 72, flush=True)

        start_time = time.time()
        while not session.client.is_closed:
            if args.duration > 0 and (time.time() - start_time) >= args.duration:
                break
            time.sleep(0.2)
    except KeyboardInterrupt:
        print("\n[INFO] 收到停止信号，正在收尾...", flush=True)
    finally:
        session.stop()
        if args.headless_test and chrome_proc is not None and chrome_proc.poll() is None:
            chrome_proc.terminate()
            try:
                chrome_proc.wait(timeout=5)
            except Exception:
                chrome_proc.kill()

    print("-" * 72, flush=True)
    print(f"[DONE] 本次共捕获 {session.captured_count} 个业务 JSON 接口。", flush=True)
    print(f"  抓包目录 : {out_dir}", flush=True)
    print(f"  实时索引 : {out_dir / 'index.csv'}", flush=True)
    print(f"  导出Excel: python \"{script_dir / 'export_excel.py'}\" \"{out_dir}\"", flush=True)
    print(f"  仅导80类 : python \"{script_dir / 'export_excel.py'}\" \"{out_dir}\" --code-prefix 80", flush=True)
    print("-" * 72, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
