---
name: yonsuite-cdp-capture
description: >-
  Automatically capture complete, untruncated HTTP/JSON API requests and
  responses (full URL, POST payload, and nested iframe traffic) from Yonyou
  YonSuite (*.yonyoucloud.com, default) or any web application (--all-domains)
  using a local Python + Chrome DevTools Protocol (CDP) daemon, inspect live
  index.csv and JSON payloads, and export captured lists, trees, or detail
  records to Excel (.xlsx). Use whenever the user asks to 抓包, capture network
  JSON, discover menu API URLs/POST bodies, or extract complete YonSuite data
  where built-in browser previews truncate responses.
---

# YonSuite 自动 JSON 抓包技能（Chrome CDP）

零第三方抓包依赖（仅 Python 3.9+ 标准库 + `openpyxl`），通过本地 Chrome DevTools Protocol 自动抓取主页面及嵌套 iframe 的完整业务 JSON（含完整 URL、POST 请求体、无截断响应体），并支持一键导出格式化 Excel。

> **脚本路径**：本技能目录为 `C:\Users\32710\.gemini\config\skills\yonsuite-cdp-capture`（下称 `<SKILL_DIR>`）
> - 抓包主程序：[capture_ys.py](./scripts/capture_ys.py)
> - CDP 客户端：[cdp_client.py](./scripts/cdp_client.py)
> - Excel 导出：[export_excel.py](./scripts/export_excel.py)
> - 自检测试：[test_capture.py](./scripts/tests/test_capture.py)

---

## 安全与目录隔离约定

1. **自动脱敏敏感头**：默认将请求/响应头中的 `Cookie`、`Authorization`、`Token`、`XSRF/CSRF`、`Secret`、`Session`、`API-Key` 替换为 `[REDACTED]`（仅在用户明确要求时使用 `--include-raw-headers`）。
2. **运行时数据与技能目录隔离**：默认登录态目录 `~/.yonsuite-cdp-capture/chrome_profile` 与抓包目录 `~/.yonsuite-cdp-capture/captures/<时间戳>/` 均存放在用户主目录下，**绝不写入 Git 同步的技能目录**（可通过环境变量 `YS_CDP_DATA_DIR` 覆盖）。
3. **合规边界**：不绕过登录/认证/权限控制，由用户在弹出的专用 Chrome 窗口中正常登录。

---

## 前置就绪检查（所有 YS 任务强制执行）

开始任何涉及 YonSuite / YonBuilder（建模、语义模型、报表、仪表板、前后端脚本、审批流等）的实操任务前，**先执行以下预检**：

1. **检查 `9222` 端口与抓包进程**：
   ```powershell
   $prof = "$env:USERPROFILE\.yonsuite-cdp-capture\chrome_profile"
   $conn = Get-NetTCPConnection -LocalPort 9222 -State Listen -ErrorAction SilentlyContinue
   Write-Output "ProfileExists=$(Test-Path $prof) | Port9222=$(if($conn){'LISTENING:' + ($conn.OwningProcess -join ',')}else{'NOT_LISTENING'})"
   ```
   同时检查后台任务列表（`manage_task` `list`）是否已有运行中的 `capture_ys.py` 抓包进程。
2. **未就绪则主动拉起**：
   - 若 `9222` 未监听或无抓包进程，直接后台启动（`IsDaemon: true`, `WaitMsBeforeAsync: 2000`）：
     ```powershell
     python "C:\Users\32710\.gemini\config\skills\yonsuite-cdp-capture\scripts\capture_ys.py" --url "https://<目标租户域名>.yonyoucloud.com/"
     ```
     *(若 `9222` 已被专用 Chrome 监听但抓包进程未运行，追加 `--no-launch` 即可秒连复用。)*
   - 调用 `manage_task(Action="status", ...)` 确认输出 `[READY] YonSuite JSON 抓包已启动!`。
3. **登录门禁（绝不代登或搬运凭据）**：
   - 提示用户在弹出的专用 Chrome 窗口中确认已登录目标租户（首次登录一次后会话会保存在 `~/.yonsuite-cdp-capture/chrome_profile`，后续只要未过期即可秒连复用）；
   - **确认用户已登录就绪后再继续**后续摸底、抓包或设计器操作，避免盲走内置 `/browser` 长步骤点击。

---

## 自动抓包执行流程（Agent Runbook）

### 1. 后台启动抓包守护进程
使用 `run_command`（`IsDaemon: true`, `WaitMsBeforeAsync: 2000`）启动：
```powershell
python "C:\Users\32710\.gemini\config\skills\yonsuite-cdp-capture\scripts\capture_ys.py"
```
按需追加参数：
- **指定初始页面 / 在已开 Chrome 新开标签页**：`--url "https://c2.yonyoucloud.com/..."` 或 `--open-url "https://..."`
- **抓非 YonSuite 网站**：`--all-domains`
- **定时自动退出**：`--duration 60`（用于自动化采集后自动结束）
- **自定义端口**：`--port 9222`

### 2. 确认就绪并提示用户操作
调用 `manage_task(Action="status", TaskId=...)` 确认输出包含 `[READY] YonSuite JSON 抓包已启动!`，记录本次输出目录（`~/.yonsuite-cdp-capture/captures/<时间戳>/`），告知用户：
- 在弹出的专用 Chrome 窗口中登录（首次需登录一次，后续自动保留登录态）并点击目标菜单/单据；
- 操作完成后回复“抓完了”即可。

### 3. 读取实时索引与完整 JSON
无需等待结束即可随时查看抓到的接口：
- 索引文件：`<out_dir>/index.csv`（列：`seq, captured_at, method, status, service_code, billnum, path, record_count, response_kb, file, url`）
- 单个接口完整文件：`<out_dir>/NNNN_*.json`（含 `url`、`method`、`request_headers`、`request_body`、`response_body`、`response_size_bytes`）

### 4. 一键导出 Excel（按需）
```powershell
# 导出最新会话全部列表/树/详情
python "C:\Users\32710\.gemini\config\skills\yonsuite-cdp-capture\scripts\export_excel.py" latest

# 按接口关键词与编码前缀过滤（如仅导出 80 费用类）
python "C:\Users\32710\.gemini\config\skills\yonsuite-cdp-capture\scripts\export_excel.py" latest --filter querytree --code-prefix 80
```
输出文件默认为 `<会话目录>/exported[_<前缀>].xlsx`（含 `索引_Index` 工作表与各数据表）。

### 5. 停止抓包进程
抓包完成后调用 `manage_task(Action="kill", TaskId=...)` 终止守护进程。**停止脚本不会关闭用户的专用 Chrome 窗口**，登录态继续保留供下次秒连复用。

---

## 常用参数速查

| 脚本 | 参数 | 说明 |
| :--- | :--- | :--- |
| `capture_ys.py` | `--port 9222` | 远程调试端口；若该端口已有 Chrome 运行则直接附着复用 |
| `capture_ys.py` | `--open-url <URL>` | 附加到已有实例（或新启动）后自动新开标签页并抓包 |
| `capture_ys.py` | `--all-domains` | 捕获所有域名 JSON（默认仅 `*.yonyoucloud.com`） |
| `capture_ys.py` | `--no-launch` | 仅连接已有调试端口，不自动启动 Chrome |
| `capture_ys.py` | `--duration <秒>` | 运行指定秒数后自动退出 |
| `capture_ys.py` | `--out-dir <路径>` | 指定输出目录 |
| `capture_ys.py` | `--profile-dir <路径>` | 指定专用 Chrome 用户数据目录 |
| `export_excel.py` | `latest \| <目录/json>` | 导出目标（默认 `latest`） |
| `export_excel.py` | `--filter <关键词>` | 按文件名/接口路径/`serviceCode` 模糊过滤 |
| `export_excel.py` | `--code-prefix <前缀>` | 按编码前缀过滤（如 `80`） |
| `export_excel.py` | `-o <路径.xlsx>` | 指定输出 Excel 文件路径 |
| `export_excel.py` | `--captures-dir <路径>` | 指定 `captures` 根目录（配合 `latest` 使用） |

---

## 故障排查与自检
- **未抓到 iframe 请求**：确认不是用内置浏览器打开的页面，而是在脚本启动（或附着）的 `--remote-debugging-port` Chrome 窗口中操作；脚本已通过 `Target.setAutoAttach` 自动捕获嵌套 iframe。
- **`window.open` 新弹窗白屏/卡死原页面**：Chrome 对同进程 `window.open` 弹窗自动附着后可能暂停执行直到收到 `Runtime.runIfWaitingForDebugger`；`capture_ys.py` 已在每次 `_enable_session` 末尾自动调用 `Runtime.runIfWaitingForDebugger` 恢复执行（同时避免启用 `Runtime.enable` 触发部分站点的反调试冻结）。
- **多站并行抓包隔离**：若 `9222` 端口已用于 YonSuite 抓包，抓取其他网站时请使用 `--port 9223 --all-domains --profile-dir <独立目录> --out-dir <独立输出目录>` 彻底隔离，避免端口冲突或 Cookie 混用。
- **端口未响应**：检查是否已有旧调试实例占用了 9222，或改用 `--port 9223`。
- **运行端到端自检**：
  ```powershell
  python "C:\Users\32710\.gemini\config\skills\yonsuite-cdp-capture\scripts\tests\test_capture.py"
  ```
  预期输出 `ALL TESTS PASSED!`（退出码 `0`）。
