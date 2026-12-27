# -*- coding: utf-8 -*-
"""YonSuite Captured JSON -> Excel (.xlsx) Converter.

Supports:
- Single captured .json file
- Full capture session directory (exports all list/tree/detail captures into sheets)
- Shortcut 'latest' (automatically picks the newest folder under captures/)
- Optional --filter (match filename/path/serviceCode) and --code-prefix (e.g. 80)
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


PRIORITY_COLUMNS = [
    "_level",
    "_parent_code",
    "_path_codes",
    "_path_names",
    "code",
    "cCode",
    "name",
    "cName",
    "id",
    "parent",
    "parentId",
    "manageClass",
    "manageClass_code",
    "manageClass_name",
    "productClass",
    "productClass_code",
    "productClass_name",
    "unit",
    "unit_name",
    "enable",
    "stopstatus",
    "mnemonicCode",
    "shortName",
    "memo",
    "remark",
    "createTime",
    "creator",
]

CHILD_KEYS = ("children", "childs", "subList", "nodes")
LIST_KEYS = ("recordList", "list", "rows", "records", "items")

HEADER_FILL = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
HEADER_FONT = Font(name="Microsoft YaHei", size=10, bold=True, color="FFFFFF")
BODY_FONT = Font(name="Microsoft YaHei", size=10)
EXCEL_MAX_CELL = 32000


def normalize_value(val: Any) -> Any:
    """Normalize YonSuite JSON values into clean Excel cell values."""
    if val is None or isinstance(val, (int, float, bool)):
        return val
    if isinstance(val, str):
        return val[:EXCEL_MAX_CELL] if len(val) > EXCEL_MAX_CELL else val
    if isinstance(val, dict):
        # Unwrap YonSuite multi-language objects like {"zh_CN": "费用类采购", "en_US": "..."}
        if "zh_CN" in val:
            zh = val.get("zh_CN")
            if zh is not None and str(zh).strip() != "":
                return normalize_value(zh)
            for v in val.values():
                if v is not None and str(v).strip() != "":
                    return normalize_value(v)
            return ""
        text = json.dumps(val, ensure_ascii=False)
        return text[:EXCEL_MAX_CELL] if len(text) > EXCEL_MAX_CELL else text
    if isinstance(val, list):
        if all(not isinstance(x, (dict, list)) for x in val):
            text = ", ".join("" if x is None else str(x) for x in val)
        else:
            text = json.dumps(val, ensure_ascii=False)
        return text[:EXCEL_MAX_CELL] if len(text) > EXCEL_MAX_CELL else text
    return str(val)[:EXCEL_MAX_CELL]


def _extract_code(node: Dict[str, Any]) -> str:
    for k in ("code", "cCode", "productCode", "classCode"):
        v = node.get(k)
        if v is not None and str(v).strip() != "":
            return str(normalize_value(v))
    return ""


def _extract_name(node: Dict[str, Any]) -> str:
    for k in ("name", "cName", "productName", "className", "title"):
        v = node.get(k)
        if v is not None and str(v).strip() != "":
            return str(normalize_value(v))
    return ""


def _find_child_key(node: Dict[str, Any]) -> Optional[str]:
    for k in CHILD_KEYS:
        if isinstance(node.get(k), list):
            return k
    return None


def _is_tree_data(data: Any, path_hint: str = "") -> bool:
    nodes: List[Dict[str, Any]] = []
    if isinstance(data, dict):
        nodes = [data]
    elif isinstance(data, list):
        nodes = [n for n in data if isinstance(n, dict)]
    if not nodes:
        return False

    for n in nodes:
        for k in CHILD_KEYS:
            v = n.get(k)
            if isinstance(v, list) and len(v) > 0:
                return True

    if "querytree" in path_hint.lower():
        if any(_find_child_key(n) is not None or "parent" in n or "parentId" in n for n in nodes):
            return True
    return False


def flatten_tree(data: Any) -> List[Dict[str, Any]]:
    """Recursively flatten a YonSuite tree JSON into tabular rows with hierarchy columns."""
    rows: List[Dict[str, Any]] = []
    roots = [data] if isinstance(data, dict) else [x for x in data if isinstance(x, dict)]

    def walk(node: Dict[str, Any], level: int, parent_code: str, path_codes: List[str], path_names: List[str]) -> None:
        code = _extract_code(node)
        name = _extract_name(node)
        cur_codes = path_codes + ([code] if code else [])
        cur_names = path_names + ([name] if name else [])

        row: Dict[str, Any] = {
            "_level": level,
            "_parent_code": parent_code,
            "_path_codes": "/".join(cur_codes),
            "_path_names": "/".join(cur_names),
        }
        child_list: Optional[List[Any]] = None
        for k, v in node.items():
            if k in CHILD_KEYS and isinstance(v, list):
                child_list = v
                continue
            row[k] = normalize_value(v)
        rows.append(row)

        if child_list:
            for child in child_list:
                if isinstance(child, dict):
                    walk(child, level + 1, code, cur_codes, cur_names)

    for root in roots:
        walk(root, 1, "", [], [])
    return rows


def flatten_list(records: List[Any]) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for item in records:
        if isinstance(item, dict):
            rows.append({k: normalize_value(v) for k, v in item.items()})
        else:
            rows.append({"value": normalize_value(item)})
    return rows


def filter_rows_by_code_prefix(rows: List[Dict[str, Any]], shape: str, prefix: Optional[str]) -> List[Dict[str, Any]]:
    if not prefix:
        return rows
    filtered: List[Dict[str, Any]] = []
    for row in rows:
        code = str(row.get("code") or row.get("cCode") or "")
        if shape == "tree":
            path_codes = str(row.get("_path_codes") or "")
            segs = [s for s in path_codes.split("/") if s]
            if code.startswith(prefix) or any(s.startswith(prefix) for s in segs):
                filtered.append(row)
        else:
            if code.startswith(prefix):
                filtered.append(row)
    return filtered


def order_columns(rows: List[Dict[str, Any]]) -> List[str]:
    seen: Set[str] = set()
    all_cols: List[str] = []
    for row in rows:
        for k in row.keys():
            if k not in seen:
                seen.add(k)
                all_cols.append(k)
    priority = [c for c in PRIORITY_COLUMNS if c in seen]
    rest = [c for c in all_cols if c not in set(priority)]
    return priority + rest


def extract_tables_from_json(raw_obj: Any, source_name: str = "") -> List[Tuple[str, str, List[Dict[str, Any]]]]:
    """Extract one or more (sheet_suffix, shape, rows) tables from a capture or raw JSON object."""
    path_hint = source_name
    payload = raw_obj
    if isinstance(raw_obj, dict) and "response_body" in raw_obj:
        path_hint = f"{raw_obj.get('service_code', '')}_{raw_obj.get('path', '')}"
        payload = raw_obj["response_body"]

    data = payload.get("data") if isinstance(payload, dict) and "data" in payload else payload
    if data is None:
        return []

    # 1. Tree shape
    if _is_tree_data(data, path_hint=path_hint):
        rows = flatten_tree(data)
        return [("tree", "tree", rows)] if rows else []

    # 2. List shape (wrapped)
    if isinstance(data, dict):
        for lk in LIST_KEYS:
            val = data.get(lk)
            if isinstance(val, list) and len(val) > 0:
                return [("list", "list", flatten_list(val))]

    # 3. List shape (direct)
    if isinstance(data, list):
        if len(data) == 0:
            return []
        return [("list", "list", flatten_list(data))]

    # 4. Detail shape (single dict + nested child lists)
    if isinstance(data, dict) and len(data) > 0:
        tables: List[Tuple[str, str, List[Dict[str, Any]]]] = []
        main_rows: List[Dict[str, Any]] = []
        child_tables: List[Tuple[str, str, List[Dict[str, Any]]]] = []
        for k, v in data.items():
            if isinstance(v, list) and v and all(isinstance(x, dict) for x in v):
                child_tables.append((k, "child_list", flatten_list(v)))
                main_rows.append({"字段名": k, "字段值": f"[子表: {len(v)} 行，见对应工作表]"})
            else:
                main_rows.append({"字段名": k, "字段值": normalize_value(v)})
        tables.append(("detail", "detail", main_rows))
        tables.extend(child_tables)
        return tables

    return []


def _safe_sheet_name(name: str, existing: Set[str]) -> str:
    cleaned = re.sub(r"[\[\]:*?/\\]+", "_", name).strip("_") or "Sheet"
    base = cleaned[:31]
    candidate = base
    idx = 2
    while candidate in existing:
        suffix = f"_{idx}"
        candidate = base[: 31 - len(suffix)] + suffix
        idx += 1
    existing.add(candidate)
    return candidate


def _display_width(text: str) -> int:
    width = 0
    for ch in text:
        width += 2 if ord(ch) > 127 else 1
    return width


def write_sheet(ws: openpyxl.worksheet.worksheet.Worksheet, rows: List[Dict[str, Any]], columns: Optional[List[str]] = None) -> None:
    if not rows:
        ws.append(["(无匹配数据)"])
        return

    cols = columns or order_columns(rows)
    ws.append(cols)
    for col_idx in range(1, len(cols) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="left", vertical="center")

    col_widths = [_display_width(str(c)) for c in cols]
    for row in rows:
        vals = [row.get(c, "") for c in cols]
        ws.append(vals)
        for i, v in enumerate(vals):
            s = "" if v is None else str(v)
            first_line = s.splitlines()[0] if s else ""
            w = _display_width(first_line[:60])
            if w > col_widths[i]:
                col_widths[i] = w

    for r_idx in range(2, len(rows) + 2):
        for c_idx in range(1, len(cols) + 1):
            ws.cell(row=r_idx, column=c_idx).font = BODY_FONT

    for idx, w in enumerate(col_widths, start=1):
        ws.column_dimensions[get_column_letter(idx)].width = min(max(w + 3, 10), 50)

    ws.freeze_panes = "A2"
    last_col = get_column_letter(len(cols))
    ws.auto_filter.ref = f"A1:{last_col}{len(rows) + 1}"


def get_default_data_dir() -> Path:
    """Return runtime data directory outside the skill/repo folder."""
    env_dir = os.environ.get("YS_CDP_DATA_DIR", "").strip()
    if env_dir:
        return Path(env_dir).expanduser().resolve()
    return (Path.home() / ".yonsuite-cdp-capture").resolve()


def resolve_target(target_arg: str, script_dir: Path, captures_dir: Optional[Path] = None) -> Path:
    if target_arg.lower() == "latest":
        candidates: List[Path] = []
        if captures_dir is not None:
            candidates.append(captures_dir.resolve())
        else:
            candidates.append(get_default_data_dir() / "captures")
            candidates.append(script_dir / "captures")

        for captures_root in candidates:
            if not captures_root.is_dir():
                continue
            dirs = sorted(
                [p for p in captures_root.iterdir() if p.is_dir()],
                key=lambda p: p.stat().st_mtime,
                reverse=True,
            )
            if dirs:
                return dirs[0]
        searched = ", ".join(str(c) for c in candidates)
        raise FileNotFoundError(f"未找到任何抓包会话目录，已查找: {searched}")
    p = Path(target_arg).resolve()
    if not p.exists():
        raise FileNotFoundError(f"目标路径不存在: {p}")
    return p


def export_to_excel(
    target_path: Path,
    out_path: Optional[Path] = None,
    name_filter: Optional[str] = None,
    code_prefix: Optional[str] = None,
) -> Path:
    if target_path.is_file():
        json_files = [target_path]
        default_out = target_path.with_suffix(".xlsx")
    else:
        json_files = sorted(target_path.glob("*.json"))
        suffix = f"_{code_prefix}" if code_prefix else ""
        default_out = target_path / f"exported{suffix}.xlsx"

    out_xlsx = out_path.resolve() if out_path else default_out

    wb = openpyxl.Workbook()
    summary_ws = wb.active
    summary_ws.title = "索引_Index"
    existing_names: Set[str] = {summary_ws.title}
    summary_rows: List[Dict[str, Any]] = []

    filter_lower = name_filter.lower() if name_filter else None

    for jf in json_files:
        try:
            with open(jf, "r", encoding="utf-8") as f:
                raw_obj = json.load(f)
        except Exception:
            continue

        service_code = raw_obj.get("service_code", "") if isinstance(raw_obj, dict) else ""
        api_path = raw_obj.get("path", "") if isinstance(raw_obj, dict) else ""
        match_haystack = f"{jf.name} {service_code} {api_path}".lower()
        if filter_lower and filter_lower not in match_haystack:
            continue

        tables = extract_tables_from_json(raw_obj, source_name=jf.stem)
        for suffix_name, shape, rows in tables:
            filtered_rows = (
                filter_rows_by_code_prefix(rows, shape, code_prefix)
                if shape in ("tree", "list")
                else rows
            )
            if code_prefix and shape in ("tree", "list") and not filtered_rows:
                continue

            prefix_tag = jf.stem.split("_")[0] if "_" in jf.stem else jf.stem[:8]
            label = f"{prefix_tag}_{service_code or suffix_name}"
            if suffix_name not in ("tree", "list", "detail"):
                label = f"{prefix_tag}_{suffix_name}"
            sheet_name = _safe_sheet_name(label, existing_names)
            ws = wb.create_sheet(title=sheet_name)
            cols = ["字段名", "字段值"] if shape == "detail" else None
            write_sheet(ws, filtered_rows, columns=cols)

            summary_rows.append(
                {
                    "工作表": sheet_name,
                    "数据结构": shape,
                    "导出行数": len(filtered_rows),
                    "serviceCode": service_code,
                    "接口路径": api_path,
                    "源文件": jf.name,
                }
            )

    if summary_rows:
        write_sheet(
            summary_ws,
            summary_rows,
            columns=["工作表", "数据结构", "导出行数", "serviceCode", "接口路径", "源文件"],
        )
    else:
        summary_ws.append(["未找到可导出的列表/树/详情 JSON 数据"])

    out_xlsx.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out_xlsx)
    if summary_rows:
        print(f"[INFO] 共导出 {len(summary_rows)} 个工作表:", flush=True)
        for row in summary_rows:
            print(f"  - {row['工作表']} ({row['数据结构']}, {row['导出行数']} 行)", flush=True)
    return out_xlsx


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="将抓包得到的 YonSuite JSON 转换为格式化 Excel (.xlsx)")
    parser.add_argument(
        "target",
        nargs="?",
        default="latest",
        help="单个 .json 文件、抓包会话目录，或 'latest' (默认从 ~/.yonsuite-cdp-capture/captures 选择最新会话)",
    )
    parser.add_argument("-o", "--out", type=str, default=None, help="输出 .xlsx 文件路径")
    parser.add_argument("--filter", type=str, default=None, help="按文件名/接口路径/serviceCode 模糊过滤")
    parser.add_argument(
        "--code-prefix",
        type=str,
        default=None,
        help="按编码前缀过滤（例如 --code-prefix 80 仅导出 80 分类树和 80 物料）",
    )
    parser.add_argument(
        "--captures-dir",
        type=str,
        default=None,
        help="可选：指定 captures 根目录（配合 latest 使用）",
    )
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    script_dir = Path(__file__).resolve().parent
    captures_dir = Path(args.captures_dir) if args.captures_dir else None
    try:
        target = resolve_target(args.target, script_dir, captures_dir=captures_dir)
    except FileNotFoundError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1

    out_path = Path(args.out) if args.out else None
    result = export_to_excel(
        target_path=target,
        out_path=out_path,
        name_filter=args.filter,
        code_prefix=args.code_prefix,
    )
    print(f"[OK] Excel 已导出: {result}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
