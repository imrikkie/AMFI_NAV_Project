"""
scripts/04_reconcile.py

Check 3 - Reconciliation of weekly AMFI files vs the consolidated file.

Part A  Byte-level forensics  (explains the 573,771-byte size difference)
Part B  Segment comparison    (each SOURCE block in consolidated vs its weekly file)
Part C  Record-level compare  ((Scheme Code, Date, NAV) multiset, per source file)

Outputs (reports/):
  byte_profile.csv          per-file byte characteristics (BOM, EOLs, trailing ws, ...)
  segment_compare.csv       per weekly file: weekly vs consolidated segment bytes/lines
  reconciliation_report.csv summary, one row per weekly file + TOTAL
  reconciliation_diffs.csv  every record-level difference found (detail)
"""
from pathlib import Path
from collections import Counter
from datetime import datetime
from decimal import Decimal, InvalidOperation
import csv
import re

RAW_DIR = Path("data/raw/historical")
REPORT_DIR = Path("reports")
REPORT_DIR.mkdir(exist_ok=True)

CONSOLIDATED_NAME = "AMFI_NAV_90_DAYS.txt"
DELIM = ";"
DATE_FMT = "%d-%b-%Y"
SEP_RE = re.compile(r"^===== SOURCE: (\S+) =====$")
WEEKLY_GLOB = "NAV_*.txt"


# --------------------------------------------------------------------------
# Low-level helpers
# --------------------------------------------------------------------------
def read_lines(path):
    """Return list of (raw_bytes_without_LF, has_lf) preserving CR. Never alters file."""
    data = path.read_bytes()
    parts = data.split(b"\n")
    lines = []
    for i, p in enumerate(parts):
        is_last = i == len(parts) - 1
        if is_last and p == b"":
            break  # file ended with LF
        lines.append((p, not is_last))
    return data, lines


def split_eol(raw):
    """Split a raw line (no LF) into (content, cr_bytes)."""
    if raw.endswith(b"\r"):
        return raw[:-1], b"\r"
    return raw, b""


def decode(b):
    return b.decode("utf-8", errors="replace")


def parse_record(text):
    """Return (code, date_iso, nav_str, nav_decimal, line_fields) or None if not a NAV record."""
    fields = text.split(DELIM)
    if len(fields) != 8:
        return None
    code = fields[0].strip()
    if not code.isdigit():
        return None  # header row
    try:
        d = datetime.strptime(fields[7].strip(), DATE_FMT).date().isoformat()
    except ValueError:
        return None
    nav_str = fields[6].strip()
    try:
        nav_dec = Decimal(nav_str)
    except InvalidOperation:
        nav_dec = None
    return code, d, nav_str, nav_dec, fields


# --------------------------------------------------------------------------
# Part A: byte profile
# --------------------------------------------------------------------------
def byte_profile(path):
    data, lines = read_lines(path)
    n = len(lines)
    crlf = sum(1 for raw, lf in lines if lf and raw.endswith(b"\r"))
    lf_only = sum(1 for raw, lf in lines if lf and not raw.endswith(b"\r"))
    cr_no_lf = sum(1 for raw, lf in lines if not lf and raw.endswith(b"\r"))
    stray_cr = sum(raw[:-1].count(b"\r") if raw.endswith(b"\r") else raw.count(b"\r")
                   for raw, _ in lines)
    blank = trail_ws = trail_ws_bytes = tabs = nbsp = 0
    quotes = non_ascii_lines = 0
    for raw, _ in lines:
        content, _cr = split_eol(raw)
        if content.strip() == b"":
            blank += 1
            if content:  # whitespace-only line
                trail_ws += 1
                trail_ws_bytes += len(content)
            continue
        stripped = content.rstrip(b" \t")
        if len(stripped) != len(content):
            trail_ws += 1
            trail_ws_bytes += len(content) - len(stripped)
        tabs += content.count(b"\t")
        nbsp += content.count(b"\xc2\xa0")
        quotes += content.count(b'"')
        if any(c > 127 for c in content):
            non_ascii_lines += 1
    try:
        data.decode("utf-8")
        utf8_ok = True
    except UnicodeDecodeError:
        utf8_ok = False
    return {
        "file_name": path.name,
        "bytes": len(data),
        "lines": n,
        "bom_utf8": data.startswith(b"\xef\xbb\xbf"),
        "bom_utf16": data.startswith((b"\xff\xfe", b"\xfe\xff")),
        "valid_utf8": utf8_ok,
        "crlf_lines": crlf,
        "lf_only_lines": lf_only,
        "final_line_has_eol": data.endswith(b"\n"),
        "cr_without_lf_at_eof": cr_no_lf,
        "stray_cr_inside_line": stray_cr,
        "blank_lines": blank,
        "lines_with_trailing_ws": trail_ws,
        "trailing_ws_bytes": trail_ws_bytes,
        "tab_chars": tabs,
        "nbsp_chars": nbsp,
        "double_quote_chars": quotes,
        "lines_with_non_ascii": non_ascii_lines,
    }


def segment_stats(raw_lines):
    """Byte accounting for a list of (raw, has_lf)."""
    raw_bytes = content_bytes = eol_bytes = 0
    for raw, lf in raw_lines:
        content, cr = split_eol(raw)
        raw_bytes += len(raw) + (1 if lf else 0)
        content_bytes += len(content)
        eol_bytes += len(cr) + (1 if lf else 0)
    return raw_bytes, content_bytes, eol_bytes


# --------------------------------------------------------------------------
# Part B/C: load weekly + consolidated segments
# --------------------------------------------------------------------------
def load_weekly(path):
    _, lines = read_lines(path)
    return lines


def load_consolidated_segments(path):
    """Return {source_name: [lines...]} plus list of separator-adjacent info."""
    _, lines = read_lines(path)
    segments = {}
    current = "__PREAMBLE__"
    segments[current] = []
    sep_bytes = 0
    for raw, lf in lines:
        content, _ = split_eol(raw)
        m = SEP_RE.match(decode(content).strip())
        if m:
            current = m.group(1)
            segments.setdefault(current, [])
            sep_bytes += len(raw) + (1 if lf else 0)
            continue
        segments[current].append((raw, lf))
    return segments, sep_bytes


def first_diff_line(a_lines, b_lines):
    """First line index where content differs ignoring EOL; None if identical."""
    def norm(lines):
        return [decode(split_eol(r)[0]) for r, _ in lines]
    a, b = norm(a_lines), norm(b_lines)
    for i in range(min(len(a), len(b))):
        if a[i] != b[i]:
            return i + 1, a[i][:120], b[i][:120]
    if len(a) != len(b):
        return min(len(a), len(b)) + 1, "<length differs>", f"{len(a)} vs {len(b)} lines"
    return None


def records_of(lines):
    """Counter of (code, date, nav_str) + dict (code,date)->set(nav_dec) + parse issues."""
    c = Counter()
    by_key = {}
    nav_decimals = Counter()
    for raw, _ in lines:
        rec = parse_record(decode(split_eol(raw)[0]))
        if rec is None:
            continue
        code, d, nav_str, nav_dec, _f = rec
        c[(code, d, nav_str)] += 1
        by_key.setdefault((code, d), Counter())[nav_str] += 1
        if nav_dec is not None:
            nav_decimals[(code, d, nav_dec.normalize())] += 1
    return c, by_key, nav_decimals


# --------------------------------------------------------------------------
def main():
    cons_path = RAW_DIR / CONSOLIDATED_NAME
    weekly_paths = sorted(RAW_DIR.glob(WEEKLY_GLOB))
    if not cons_path.exists() or not weekly_paths:
        raise SystemExit(f"Expected files not found under {RAW_DIR.resolve()}")

    # ---- Part A: byte profile ------------------------------------------
    profiles = [byte_profile(cons_path)] + [byte_profile(p) for p in weekly_paths]
    with open(REPORT_DIR / "byte_profile.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(profiles[0].keys()))
        w.writeheader()
        w.writerows(profiles)

    cons_size = profiles[0]["bytes"]
    weekly_total = sum(p["bytes"] for p in profiles[1:])
    print(f"Consolidated bytes : {cons_size:,}")
    print(f"Sum of weekly bytes: {weekly_total:,}")
    print(f"Difference         : {cons_size - weekly_total:,}  (reported: 573,771)")

    # ---- Part B: segment comparison ------------------------------------
    segments, sep_bytes = load_consolidated_segments(cons_path)
    seg_rows = []
    tot = Counter()
    for p in weekly_paths:
        wl = load_weekly(p)
        sl = segments.get(p.name)
        if sl is None:
            seg_rows.append({"weekly_file": p.name, "segment_found": False})
            continue
        w_raw, w_con, w_eol = segment_stats(wl)
        s_raw, s_con, s_eol = segment_stats(sl)
        wb = b"\n".join(r for r, _ in wl)
        sb = b"\n".join(r for r, _ in sl)
        fd = first_diff_line(wl, sl)
        row = {
            "weekly_file": p.name,
            "segment_found": True,
            "weekly_lines": len(wl),
            "segment_lines": len(sl),
            "weekly_bytes": w_raw,
            "segment_bytes": s_raw,
            "byte_delta": s_raw - w_raw,
            "content_bytes_delta": s_con - w_con,
            "eol_bytes_delta": s_eol - w_eol,
            "raw_identical": wb == sb,
            "content_identical_ignoring_eol": fd is None,
            "first_diff_line": fd[0] if fd else "",
            "first_diff_weekly": fd[1] if fd else "",
            "first_diff_consolidated": fd[2] if fd else "",
        }
        seg_rows.append(row)
        tot["byte_delta"] += row["byte_delta"]
        tot["content"] += row["content_bytes_delta"]
        tot["eol"] += row["eol_bytes_delta"]
    with open(REPORT_DIR / "segment_compare.csv", "w", newline="") as f:
        keys = []
        for r in seg_rows:
            for k in r:
                if k not in keys:
                    keys.append(k)
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(seg_rows)

    pre = segments.get("__PREAMBLE__", [])
    pre_raw, _, _ = segment_stats(pre)
    unknown = [k for k in segments if k not in {p.name for p in weekly_paths} | {"__PREAMBLE__"}]
    print("\nByte accounting (consolidated - weekly):")
    print(f"  separator lines   : +{sep_bytes:,}")
    print(f"  preamble lines    : +{pre_raw:,}")
    print(f"  segment deltas    : {tot['byte_delta']:+,} "
          f"(content {tot['content']:+,}, EOL {tot['eol']:+,})")
    print(f"  unexplained total : "
          f"{cons_size - weekly_total - sep_bytes - pre_raw - tot['byte_delta']:+,} (should be 0)")
    if unknown:
        print(f"  WARNING unknown segments: {unknown}")

    # ---- Part C: record-level reconciliation ---------------------------
    summary = []
    diffs = []
    all_w = Counter()
    all_c = Counter()
    for p in weekly_paths:
        wl = load_weekly(p)
        sl = segments.get(p.name, [])
        wc, w_by_key, w_dec = records_of(wl)
        cc, c_by_key, c_dec = records_of(sl)
        all_w.update(wc)
        all_c.update(cc)

        only_w = wc - cc
        only_c = cc - wc
        # same (code,date) present both sides but NAV text differs
        nav_conflicts = 0
        for key in set(w_by_key) & set(c_by_key):
            if w_by_key[key] != c_by_key[key]:
                nav_conflicts += 1
                diffs.append({"weekly_file": p.name, "diff_type": "NAV_MISMATCH",
                              "scheme_code": key[0], "date": key[1],
                              "weekly_value": dict(w_by_key[key]),
                              "consolidated_value": dict(c_by_key[key])})
        for (code, d, nav), n in only_w.items():
            diffs.append({"weekly_file": p.name, "diff_type": "ONLY_IN_WEEKLY",
                          "scheme_code": code, "date": d, "weekly_value": nav,
                          "consolidated_value": "", "count": n})
        for (code, d, nav), n in only_c.items():
            diffs.append({"weekly_file": p.name, "diff_type": "ONLY_IN_CONSOLIDATED",
                          "scheme_code": code, "date": d, "weekly_value": "",
                          "consolidated_value": nav, "count": n})
        text_equal = wc == cc
        numeric_equal = w_dec == c_dec
        dup_w = sum(1 for v in w_by_key.values() if sum(v.values()) > 1)
        dup_c = sum(1 for v in c_by_key.values() if sum(v.values()) > 1)
        summary.append({
            "weekly_file": p.name,
            "weekly_records": sum(wc.values()),
            "consolidated_records": sum(cc.values()),
            "distinct_keys_weekly": len(wc),
            "distinct_keys_consolidated": len(cc),
            "only_in_weekly": sum(only_w.values()),
            "only_in_consolidated": sum(only_c.values()),
            "nav_text_mismatch_keys": nav_conflicts,
            "dup_code_date_weekly": dup_w,
            "dup_code_date_consolidated": dup_c,
            "match_exact_text": text_equal,
            "match_numeric_nav": numeric_equal,
            "status": "PASS" if text_equal else ("PASS_NUMERIC_ONLY" if numeric_equal else "FAIL"),
        })

    only_w_t = all_w - all_c
    only_c_t = all_c - all_w
    summary.append({
        "weekly_file": "TOTAL",
        "weekly_records": sum(all_w.values()),
        "consolidated_records": sum(all_c.values()),
        "distinct_keys_weekly": len(all_w),
        "distinct_keys_consolidated": len(all_c),
        "only_in_weekly": sum(only_w_t.values()),
        "only_in_consolidated": sum(only_c_t.values()),
        "nav_text_mismatch_keys": sum(s["nav_text_mismatch_keys"] for s in summary),
        "dup_code_date_weekly": sum(s["dup_code_date_weekly"] for s in summary),
        "dup_code_date_consolidated": sum(s["dup_code_date_consolidated"] for s in summary),
        "match_exact_text": all_w == all_c,
        "match_numeric_nav": "",
        "status": "PASS" if all_w == all_c else "FAIL",
    })

    with open(REPORT_DIR / "reconciliation_report.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(summary[0].keys()))
        w.writeheader()
        w.writerows(summary)

    diff_keys = ["weekly_file", "diff_type", "scheme_code", "date",
                 "weekly_value", "consolidated_value", "count"]
    with open(REPORT_DIR / "reconciliation_diffs.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=diff_keys, extrasaction="ignore")
        w.writeheader()
        w.writerows(diffs)

    # ---- Console summary ------------------------------------------------
    print("\nRecord-level reconciliation:")
    for s in summary:
        print(f"  {s['weekly_file']:<28} W={s['weekly_records']:>7,} "
              f"C={s['consolidated_records']:>7,} "
              f"onlyW={s['only_in_weekly']:>4} onlyC={s['only_in_consolidated']:>4} "
              f"navMismatch={s['nav_text_mismatch_keys']:>4}  {s['status']}")
    print(f"\nDifferences logged: {len(diffs):,}")
    print(f"Reports written to: {REPORT_DIR.resolve()}")


if __name__ == "__main__":
    main()