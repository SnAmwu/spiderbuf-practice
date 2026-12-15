#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""拼多多 (PDD) SSL 明文抓包 JSONL -> HTTP flows 离线还原器.

输入格式 (Lead 的 Frida SSL hook 固定落盘, 每行一个 JSON):
    {"tag":"ssl","mod":"libboringssl.dylib","dir":"W"|"R","ssl":"0x...",
     "total":N,"cap":M,"alpn":"h2"|"http/1.1"|"","_ts":1234.567,"_b64":"<base64>"}
非 ssl 行 (tag=hook/modules/ready/conn/digest/... 或坏行) 一律忽略.

能力:
  * 按 ssl 连接指针分组; 每组按 dir 分 W/R, 再按 _ts 排序拼接字节流
    (缺 _ts 的记录保持文件内原始顺序, 排在带 _ts 的记录之后)
  * HTTP/2: 优先看 alpn; alpn 缺失时探测客户端 h2 preface
    "PRI * HTTP/2.0\\r\\n\\r\\nSM\\r\\n\\r\\n" 后按 h2 解.
    帧重组 HEADERS/CONTINUATION/DATA, 处理 PADDED/PRIORITY/END_STREAM,
    按 stream id 配对请求与响应, HPACK 解码 (单方向一个 Decoder 实例)
  * HTTP/1.1: 顺序解析请求/响应, 支持 content-length 与 chunked,
    按序配对; HEAD/204/304/1xx 不读 body; 绝对 URI 还原 authority;
    报文错位时按下一个头部终点重同步并记录跳过字节
  * body: content-encoding gzip/deflate/br 解压, 尝试 JSON; 文本/二进制分别输出
    (二进制用 {"_b64":..., "_len":...}); 截断的 gzip 尽量保留部分明文
  * 输出:
      artifacts/flows_<timestamp>.json                  完整 flows 数组
      artifacts/registration_candidates_<timestamp>.json 关键字命中的 flow 子集
    终端打印 host 统计 + 每条 flow 的 status/method/host/path 摘要

用法:
    python parse_flows.py                     # 取 capture/ 下最新 pdd_ssl_*.jsonl
    python parse_flows.py path/to/x.jsonl     # 显式指定
    python parse_flows.py x.jsonl -o artifacts --tag 20261021_120000
    python parse_flows.py x.jsonl --keywords device,register,pdd_id

依赖: 标准库 + hpack (仅 h2 必需; 缺失时 h2 连接跳过并明确告警).
"""
from __future__ import annotations

import argparse
import base64
import glob
import gzip
import json
import os
import re
import sys
import zlib
from collections import Counter, defaultdict
from datetime import datetime
from typing import Any, Iterable
from urllib.parse import urlsplit

try:  # h2 头表解码; 不可用时 h1 仍可完整解析
    from hpack import Decoder as HPACKDecoder
except Exception:  # pragma: no cover - 依赖缺失路径
    HPACKDecoder = None  # type: ignore[assignment]

try:  # 可选: br 编码
    import brotli as _brotli
except Exception:  # pragma: no cover
    _brotli = None

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.normpath(os.path.join(HERE, ".."))
CAPTURE_DIR = os.path.join(PROJECT_DIR, "capture")
ARTIFACT_DIR = os.path.join(PROJECT_DIR, "artifacts")
CAPTURE_GLOB = "pdd_ssl_*.jsonl"

H2_PREFACE = b"PRI * HTTP/2.0\r\n\r\nSM\r\n\r\n"
MAX_TEXT_CHARS = 1_000_000
H2_MAX_FRAME = 1 << 20          # 单帧长度上限 (SETTINGS_MAX_FRAME_SIZE 最大 16MB, 取保守值)
H2_RESYNC_WINDOW = 1 << 16      # 帧边界断裂后的重同步扫描窗口

# 设备注册/风控相关关键字 (大小写不敏感; path/query/req_body/resp_body 任一命中)
DEFAULT_KEYWORDS: tuple[str, ...] = (
    "device", "register", "activate", "activation", "token", "install",
    "pdd_id", "pddid", "attest", "keychain", "init", "boot", "risk",
    "verify", "login", "auth", "sign", "session", "idfa", "idfv", "uuid",
    "fingerprint", "captcha", "tracking", "account", "user_id", "uid",
)

_REQ_LINE = re.compile(r"^([A-Z][A-Z0-9_-]*)\s+(\S+)\s+HTTP/(\d)\.(\d)$")
_RESP_LINE = re.compile(r"^HTTP/(\d)\.(\d)\s+(\d{3})(?:\s+(.*))?$")


# --------------------------------------------------------------------------- #
# 通用小工具
# --------------------------------------------------------------------------- #

def _utf8_stdio() -> None:
    """Windows 控制台默认 cp936, 统一成 UTF-8 避免中文/符号打印崩溃."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
        except Exception:
            pass


def now_tag() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def latest_capture(
    glob_pattern: str | None = None,
    capture_dir: str | None = None,
) -> str | None:
    """capture/ 下最新的 pdd_ssl_*.jsonl (按 mtime; 再按名字兜底)."""
    pattern = glob_pattern or CAPTURE_GLOB
    directory = capture_dir or CAPTURE_DIR
    files = glob.glob(os.path.join(directory, pattern))
    if not files:
        return None
    files.sort(key=lambda p: (os.path.getmtime(p), p))
    return files[-1]


def _ordered(chunks: list[tuple[float | None, int, bytes]]) -> list[bytes]:
    """按 (_ts, 文件内序号) 排序; 缺 _ts 的记录排在带 _ts 之后并保持原序."""
    ordered = sorted(
        chunks,
        key=lambda item: (item[0] is None, item[0] if item[0] is not None else 0.0, item[1]),
    )
    return [raw for _, _, raw in ordered]


# --------------------------------------------------------------------------- #
# 抓包 JSONL 读取
# --------------------------------------------------------------------------- #

def load_capture(path: str) -> tuple[dict[str, dict[str, Any]], dict[str, int]]:
    """读 JSONL -> {ssl: {"W":[(ts,seq,raw)], "R":[...], "alpns":set(), ...}}.

    只收 tag=="ssl" 且带非空 _b64 的行; 其余 (hook/modules/ready/conn/坏行) 忽略并计数.
    """
    conns: dict[str, dict[str, Any]] = defaultdict(
        lambda: {
            "W": [], "R": [], "alpns": set(), "records": 0, "bytes": 0,
            "truncated": 0, "missing_ts": 0, "first_ts": None, "last_ts": None,
        }
    )
    stats = {
        "lines": 0, "ssl_records": 0, "non_ssl_lines": 0,
        "bad_lines": 0, "bad_ssl_records": 0,
    }
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        for seq, line in enumerate(fh):
            stats["lines"] += 1
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except Exception:
                stats["bad_lines"] += 1
                continue
            if not isinstance(rec, dict) or rec.get("tag") != "ssl":
                stats["non_ssl_lines"] += 1
                continue
            b64 = rec.get("_b64")
            if not b64 or not isinstance(b64, str):
                stats["bad_ssl_records"] += 1
                continue
            try:
                raw = base64.b64decode(b64, validate=False)
            except Exception:
                stats["bad_ssl_records"] += 1
                continue
            direction = str(rec.get("dir") or "").strip().upper()
            if direction not in ("W", "R"):
                stats["bad_ssl_records"] += 1
                continue
            key = rec.get("ssl")
            if key in (None, ""):
                key = rec.get("conn") or rec.get("fd") or f"seq-{seq}"
            key = str(key)

            conn = conns[key]
            ts = rec.get("_ts")
            if isinstance(ts, bool) or not isinstance(ts, (int, float)):
                ts = None
                conn["missing_ts"] += 1
            else:
                ts = float(ts)
                conn["first_ts"] = ts if conn["first_ts"] is None else min(conn["first_ts"], ts)
                conn["last_ts"] = ts if conn["last_ts"] is None else max(conn["last_ts"], ts)
            conn[direction].append((ts, seq, raw))
            conn["records"] += 1
            conn["bytes"] += len(raw)
            alpn = rec.get("alpn")
            if isinstance(alpn, str) and alpn.strip():
                conn["alpns"].add(alpn.strip().lower())
            total, cap = rec.get("total"), rec.get("cap")
            if isinstance(total, int) and isinstance(cap, int) and cap < total:
                conn["truncated"] += 1
            stats["ssl_records"] += 1
    return dict(conns), stats


# --------------------------------------------------------------------------- #
# body 解码
# --------------------------------------------------------------------------- #

def _gunzip(data: bytes) -> tuple[bytes, bool]:
    try:
        return gzip.decompress(data), True
    except Exception:
        pass
    try:  # 抓包截断时尽量拿部分明文
        obj = zlib.decompressobj(16 + zlib.MAX_WBITS)
        out = obj.decompress(data)
        try:
            out += obj.flush()
        except Exception:
            pass
        return out, bool(out)
    except Exception:
        return data, False


def _inflate(data: bytes) -> tuple[bytes, bool]:
    for wbits in (zlib.MAX_WBITS, -zlib.MAX_WBITS):
        try:
            return zlib.decompress(data, wbits), True
        except Exception:
            continue
    try:
        obj = zlib.decompressobj()
        out = obj.decompress(data)
        try:
            out += obj.flush()
        except Exception:
            pass
        return out, bool(out)
    except Exception:
        return data, False


def _decompress(data: bytes, encoding: str) -> tuple[bytes, dict[str, Any]]:
    info: dict[str, Any] = {"decompressed": False}
    codings = [c.strip().lower() for c in encoding.split(",") if c.strip()]
    for coding in reversed(codings):  # Content-Encoding 按应用顺序的逆序解码
        if coding in ("gzip", "x-gzip"):
            data, ok = _gunzip(data)
            info["decompressed"] = info["decompressed"] or ok
        elif coding == "deflate":
            data, ok = _inflate(data)
            info["decompressed"] = info["decompressed"] or ok
        elif coding in ("br", "brotli") and _brotli is not None:
            try:
                data = _brotli.decompress(data)
                info["decompressed"] = True
            except Exception:
                pass
        elif coding == "identity":
            continue
        else:
            info["unknown_encoding"] = coding
    if not info["decompressed"] and codings:
        info["decompress_failed"] = True
    return data, info


def _looks_like_text(text: str) -> bool:
    if not text:
        return True
    sample = text[:4096]
    printable = sum(1 for ch in sample if ch.isprintable() or ch in "\r\n\t")
    return printable / len(sample) >= 0.92


def _cap_text(text: str, info: dict[str, Any]) -> str:
    if len(text) <= MAX_TEXT_CHARS:
        return text
    info["truncated"] = True
    return text[:MAX_TEXT_CHARS] + "...[truncated]"


def decode_body(headers: dict[str, str], raw: bytes) -> tuple[Any, dict[str, Any]]:
    """按 content-type/content-encoding 解 body, 返回 (可 JSON 化的值, 元信息)."""
    ctype = (headers.get("content-type") or "").strip()
    info: dict[str, Any] = {
        "len": len(raw),
        "content_type": ctype,
    }
    if not raw:
        return "", info

    data = raw
    encoding = (headers.get("content-encoding") or "").strip()
    if encoding:
        data, dinfo = _decompress(raw, encoding)
        info.update(dinfo)
        info["encoding"] = encoding
        info["decoded_len"] = len(data)

    if data.startswith(b"\xef\xbb\xbf"):  # UTF-8 BOM
        data = data[3:]

    text: str | None
    try:
        text = data.decode("utf-8")
    except Exception:
        text = None

    texty = "json" in ctype.lower() or ctype.lower().startswith("text/") or ctype.lower() in (
        "application/xml", "application/javascript", "application/x-javascript",
        "application/x-www-form-urlencoded", "application/graphql",
    )
    if text is None or (not texty and not _looks_like_text(text)):
        return (
            {"_b64": base64.b64encode(data).decode("ascii"), "_len": len(data)},
            info,
        )

    stripped = text.lstrip()
    if stripped[:1] in ("{", "[") or "json" in ctype.lower():
        try:
            return json.loads(text), info
        except Exception:
            pass
    return _cap_text(text, info), info


def _body_text(value: Any) -> str:
    """把 body 值压成用于关键字匹配的文本 (二进制 b64 不参与匹配)."""
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        if "_b64" in value:
            return ""
        try:
            return json.dumps(value, ensure_ascii=False)
        except Exception:
            return str(value)
    if isinstance(value, list):
        try:
            return json.dumps(value, ensure_ascii=False)
        except Exception:
            return str(value)
    return str(value)


# --------------------------------------------------------------------------- #
# HTTP/2
# --------------------------------------------------------------------------- #

def _h2_frame_payload(payload: bytes, flags: int, padding_supported: bool) -> bytes:
    """去掉 PADDED 的 pad length/padding (HEADERS/DATA), 保留 PRIORITY 由调用方处理."""
    if padding_supported and flags & 0x08 and payload:
        pad_len = payload[0]
        payload = payload[1:]
        if pad_len:
            payload = payload[:-pad_len] if pad_len <= len(payload) else b""
    return payload


def _h2_headers_block(payload: bytes, flags: int) -> bytes:
    payload = _h2_frame_payload(payload, flags, padding_supported=True)
    if flags & 0x20:  # PRIORITY: 5 字节独占位+依赖+权重
        payload = payload[5:]
    return payload


def _h2_data_block(payload: bytes, flags: int) -> bytes:
    return _h2_frame_payload(payload, flags, padding_supported=True)


def _h2_plausible_header(stream: bytes, off: int) -> tuple[int, int, int, int] | None:
    """判断 off 处是否是可信的 h2 帧头; 返回 (length,type,flags,sid) 或 None."""
    if off + 9 > len(stream):
        return None
    length = int.from_bytes(stream[off:off + 3], "big")
    typ = stream[off + 3]
    flags = stream[off + 4]
    sid = int.from_bytes(stream[off + 5:off + 9], "big") & 0x7FFFFFFF
    if length > H2_MAX_FRAME:
        return None
    if typ > 0x09:  # 只认标准帧; 未知帧类型不足以作为重同步锚点
        return None
    if typ in (0x04, 0x06, 0x07) and sid != 0:  # SETTINGS/PING/GOAWAY 必须 sid=0
        return None
    if typ in (0x00, 0x01, 0x02, 0x03, 0x05, 0x09) and sid == 0:  # 流级帧必须 sid!=0
        return None
    return length, typ, flags, sid


def _h2_chain_ok(stream: bytes, off: int, need: int) -> bool:
    """从 off 起连续 need 个帧头都能完整落在流内 (用于重同步校验)."""
    for _ in range(need):
        header = _h2_plausible_header(stream, off)
        if header is None:
            return False
        length = header[0]
        if off + 9 + length > len(stream):
            return False
        off += 9 + length
    return True


def _h2_find_resync(stream: bytes, off: int) -> int | None:
    """帧边界断裂时向后扫描下一个可信帧头 (带 2 帧链校验, 防 payload 误锚定)."""
    n = len(stream)
    limit = min(n - 9, off + H2_RESYNC_WINDOW)
    for candidate in range(off + 1, limit + 1):
        header = _h2_plausible_header(stream, candidate)
        if header is None:
            continue
        end = candidate + 9 + header[0]
        if end > n:
            continue
        if _h2_chain_ok(stream, candidate, 2) or end == n:
            return candidate
    return None


def h2_frames(stream: bytes) -> tuple[list[tuple[int, int, int, bytes]], dict[str, Any]]:
    """拆 h2 帧; 返回 (frames, info).

    info: preface / truncated_frames / trailing_bytes / resyncs / skipped_bytes.
    帧边界断裂 (hook 记录错位/重复/截断) 时向后重同步, 避免一个坏帧丢掉后续整条流.
    """
    info: dict[str, Any] = {
        "preface": False, "truncated_frames": 0, "trailing_bytes": 0,
        "resyncs": 0, "skipped_bytes": 0, "resync_offsets": [],
    }
    off = 0
    if stream.startswith(H2_PREFACE):
        off = len(H2_PREFACE)
        info["preface"] = True
    frames: list[tuple[int, int, int, bytes]] = []
    n = len(stream)
    while off + 9 <= n:
        header = _h2_plausible_header(stream, off)
        if header is not None:
            length, typ, flags, sid = header
            end = off + 9 + length
            if end <= n:
                frames.append((typ, flags, sid, stream[off + 9:end]))
                off = end
                continue
        candidate = _h2_find_resync(stream, off)
        if candidate is None:
            if header is not None and off + 9 + header[0] > n:
                info["truncated_frames"] += 1
            info["trailing_bytes"] = n - off
            break
        info["resyncs"] += 1
        info["skipped_bytes"] += candidate - off
        if len(info["resync_offsets"]) < 20:
            info["resync_offsets"].append([off, candidate])
        off = candidate
    if off < n:
        info["trailing_bytes"] = n - off
        if info["trailing_bytes"] >= 9:
            info["truncated_frames"] = max(info["truncated_frames"], 1)
    return frames, info


def _hdr_text(value: Any) -> str:
    if isinstance(value, bytes):
        return value.decode("utf-8", "replace")
    return str(value)


def _pairs_to_headers(pairs: Iterable[tuple[Any, Any]]) -> tuple[dict[str, str], list[str]]:
    """[(k,v)] -> ({lower(k): v}, set-cookie 列表); 同名头用 ", " 拼接保留."""
    headers: dict[str, str] = {}
    set_cookies: list[str] = []
    for key, value in pairs:
        name = _hdr_text(key).strip().lower()
        text = _hdr_text(value)
        if name == "set-cookie":
            set_cookies.append(text)
        if name in headers:
            headers[name] += ", " + text
        else:
            headers[name] = text
    return headers, set_cookies


def _split_authority_path(authority: str, path: str) -> tuple[str, str, str]:
    """返回 (authority, path_with_query, query)."""
    if path.startswith("http://") or path.startswith("https://"):
        parts = urlsplit(path)
        authority = parts.netloc or authority
        path = parts.path or "/"
        if parts.query:
            path += "?" + parts.query
    query = path.split("?", 1)[1] if "?" in path else ""
    return authority, path, query


def decode_h2_dir(
    conn_key: str,
    chunks: list[tuple[float | None, int, bytes]],
    notes: list[str],
) -> tuple[dict[int, dict[str, Any]], dict[str, Any]]:
    """单方向 h2 解码: 帧重组 + HPACK (该方向独立 Decoder)."""
    stream = b"".join(_ordered(chunks))
    frames, frame_info = h2_frames(stream)
    states: dict[int, dict[str, Any]] = {}
    partial: dict[int, bytearray] = {}
    decoder = HPACKDecoder() if HPACKDecoder is not None else None
    hpack_errors = 0

    def _new_state() -> dict[str, Any]:
        return {
            "header_pairs": [], "trailers": [], "body": bytearray(),
            "end_stream": False, "hpack_err": None,
        }

    def _decode_block(state: dict[str, Any], block: bytes) -> None:
        nonlocal hpack_errors
        if not block:
            return
        if decoder is None:
            state["hpack_err"] = "hpack module unavailable"
            hpack_errors += 1
            return
        try:
            pairs = decoder.decode(block)
        except Exception as exc:  # 动态表不同步/抓包截断
            state["hpack_err"] = f"{type(exc).__name__}: {exc}"
            hpack_errors += 1
            return
        pairs = [(k, v) for k, v in pairs]
        if not state["header_pairs"]:
            state["header_pairs"] = pairs
        else:  # 第二次 HEADERS 视为 trailer
            state["trailers"].extend(pairs)

    for typ, flags, sid, payload in frames:
        if sid == 0:  # SETTINGS/PING/GOAWAY 等连接级帧
            continue
        state = states.setdefault(sid, _new_state())
        if typ == 0x1:  # HEADERS
            if flags & 0x01:
                state["end_stream"] = True
            partial[sid] = bytearray(_h2_headers_block(payload, flags))
            if flags & 0x04:  # END_HEADERS
                _decode_block(state, bytes(partial.pop(sid, b"")))
        elif typ == 0x9:  # CONTINUATION
            if sid not in partial:
                notes.append(f"{conn_key}: CONTINUATION without HEADERS (sid={sid})")
                continue
            partial[sid].extend(payload)
            if flags & 0x04:
                _decode_block(state, bytes(partial.pop(sid, b"")))
        elif typ == 0x0:  # DATA
            state["body"].extend(_h2_data_block(payload, flags))
            if flags & 0x01:
                state["end_stream"] = True
        # 其它帧 (SETTINGS/WINDOW_UPDATE/PING/PRIORITY/PUSH_PROMISE/GOAWAY) 忽略

    info = dict(frame_info)
    info["streams"] = len(states)
    info["hpack_errors"] = hpack_errors
    if partial:
        info["incomplete_header_blocks"] = len(partial)
    if frame_info.get("resyncs"):
        notes.append(
            f"{conn_key}: h2 stream resynced {frame_info['resyncs']}x "
            f"(skipped {frame_info['skipped_bytes']} bytes; capture record misalignment)"
        )
    return states, info


def h2_flows(
    conn_key: str,
    conn: dict[str, Any],
    notes: list[str],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    requests, winfo = decode_h2_dir(conn_key, conn["W"], notes)
    responses, rinfo = decode_h2_dir(conn_key, conn["R"], notes)
    flows: list[dict[str, Any]] = []
    conn_ts = conn.get("first_ts")

    for sid in sorted(requests):
        req = requests[sid]
        if not req["header_pairs"] and req.get("hpack_err"):
            notes.append(f"{conn_key}: sid={sid} request headers undecodable: {req['hpack_err']}")
            continue
        req_headers_all, req_set_cookies = _pairs_to_headers(req["header_pairs"])
        method = req_headers_all.get(":method")
        path = req_headers_all.get(":path")
        if method is None and path is None:
            continue  # push/grease 等非请求
        authority = req_headers_all.get(":authority") or req_headers_all.get("host") or ""
        authority, path_full, query = _split_authority_path(authority, path or "")
        req_headers = {k: v for k, v in req_headers_all.items() if not k.startswith(":")}

        resp = responses.get(sid)
        resp_headers: dict[str, str] = {}
        resp_set_cookies: list[str] = []
        resp_body_raw = b""
        resp_body_info: dict[str, Any] = {"len": 0}
        status: int | None = None
        flow_notes: list[str] = []
        if resp is None:
            flow_notes.append("no response captured")
        else:
            resp_headers_all, resp_set_cookies = _pairs_to_headers(resp["header_pairs"])
            raw_status = resp_headers_all.get(":status")
            if raw_status is not None and raw_status.strip().isdigit():
                status = int(raw_status.strip())
            resp_headers = {k: v for k, v in resp_headers_all.items() if not k.startswith(":")}
            resp_body_raw = bytes(resp["body"])
            if resp.get("hpack_err"):
                flow_notes.append(f"resp hpack: {resp['hpack_err']}")
            if resp["trailers"]:
                trailer_headers, trailer_cookies = _pairs_to_headers(resp["trailers"])
                resp_headers["_trailers"] = json.dumps(trailer_headers, ensure_ascii=False)
                resp_set_cookies.extend(trailer_cookies)
        if req.get("hpack_err"):
            flow_notes.append(f"req hpack: {req['hpack_err']}")

        req_body_raw = bytes(req["body"])
        req_body, req_body_info = decode_body(req_headers, req_body_raw)
        resp_body, resp_body_info = decode_body(resp_headers, resp_body_raw)

        flow: dict[str, Any] = {
            "ssl": conn_key,
            "proto": "h2",
            "sid": sid,
            "conn_ts": conn_ts,
            "method": method,
            "authority": authority,
            "path": path_full,
            "query": query,
            "req_headers": req_headers,
            "req_body": req_body,
            "req_len": len(req_body_raw),
            "req_body_info": req_body_info,
            "status": status,
            "resp_headers": resp_headers,
            "resp_body": resp_body,
            "resp_len": len(resp_body_raw),
            "resp_body_info": resp_body_info,
        }
        if req_set_cookies:
            flow["req_set_cookies"] = req_set_cookies
        if resp_set_cookies:
            flow["resp_set_cookies"] = resp_set_cookies
        if flow_notes:
            flow["notes"] = flow_notes
        flows.append(flow)

    info = {
        "proto": "h2",
        "conn_ts": conn_ts,
        "frames": winfo.get("truncated_frames", 0) + rinfo.get("truncated_frames", 0),
        "hpack_errors": winfo.get("hpack_errors", 0) + rinfo.get("hpack_errors", 0),
        "resyncs": winfo.get("resyncs", 0) + rinfo.get("resyncs", 0),
        "skipped_bytes": winfo.get("skipped_bytes", 0) + rinfo.get("skipped_bytes", 0),
        "preface": winfo.get("preface", False),
        "streams": len(requests),
    }
    return flows, info


# --------------------------------------------------------------------------- #
# HTTP/1.1
# --------------------------------------------------------------------------- #

def _parse_h1_head(head: bytes) -> tuple[str, dict[str, str], list[str]]:
    lines = head.split(b"\r\n")
    start = lines[0].decode("latin1", "replace").strip()
    pairs: list[tuple[str, str]] = []
    for line in lines[1:]:
        if not line:
            continue
        if line[:1] in (b" ", b"\t") and pairs:  # obsolete line folding
            name, value = pairs[-1]
            pairs[-1] = (name, value + " " + line.strip().decode("latin1", "replace"))
            continue
        if b":" in line:
            name, value = line.split(b":", 1)
            pairs.append((
                name.strip().decode("latin1", "replace"),
                value.strip().decode("latin1", "replace"),
            ))
    headers, set_cookies = _pairs_to_headers(pairs)
    return start, headers, set_cookies


def _h1_framing(headers: dict[str, str]) -> tuple[str, int]:
    te = (headers.get("transfer-encoding") or "").lower()
    if "chunked" in te:
        return "chunked", 0
    cl = headers.get("content-length")
    if cl is not None:
        try:
            return "length", max(0, int(str(cl).split(",")[0].strip()))
        except Exception:
            return "length", 0
    return "none", 0


def _read_chunked(stream: bytes, off: int) -> tuple[bytes, int, bool, dict[str, str]]:
    """读 chunked body; 返回 (body, next_off, complete, trailers)."""
    n = len(stream)
    pos = off
    chunks: list[bytes] = []
    trailers: dict[str, str] = {}
    complete = False
    while pos < n:
        line_end = stream.find(b"\r\n", pos)
        if line_end < 0:
            break
        size_field = stream[pos:line_end].split(b";")[0].strip()
        if not size_field:  # 容忍多余空行
            pos = line_end + 2
            continue
        try:
            size = int(size_field, 16)
        except ValueError:
            break
        pos = line_end + 2
        if size == 0:
            while True:  # 读 trailer 直到空行
                trailer_end = stream.find(b"\r\n", pos)
                if trailer_end < 0:
                    pos = n
                    break
                if trailer_end == pos:
                    pos += 2
                    complete = True
                    break
                name, _, value = stream[pos:trailer_end].partition(b":")
                trailers[name.strip().decode("latin1", "replace").lower()] = (
                    value.strip().decode("latin1", "replace")
                )
                pos = trailer_end + 2
            break
        if pos + size > n:
            chunks.append(stream[pos:n])
            pos = n
            break
        chunks.append(stream[pos:pos + size])
        pos += size
        if stream[pos:pos + 2] == b"\r\n":
            pos += 2
        else:
            break
    return b"".join(chunks), pos, complete, trailers


def parse_h1_requests(stream: bytes) -> tuple[list[dict[str, Any]], int]:
    """顺序解析 h1 请求; 返回 (messages, skipped_bytes)."""
    messages: list[dict[str, Any]] = []
    skipped = 0
    n = len(stream)
    off = 0
    while off < n:
        head_end = stream.find(b"\r\n\r\n", off)
        if head_end < 0:
            skipped += n - off
            break
        start, headers, set_cookies = _parse_h1_head(stream[off:head_end])
        match = _REQ_LINE.match(start)
        if not match:
            skipped += head_end + 4 - off  # 错位: 跳到下一个头部终点重新同步
            off = head_end + 4
            continue
        method, target = match.group(1), match.group(2)
        body_off = head_end + 4
        framing, length = _h1_framing(headers)
        partial = False
        trailers: dict[str, str] = {}
        if framing == "chunked":
            body, next_off, complete, trailers = _read_chunked(stream, body_off)
            if not complete:
                partial = True
                skipped += max(0, n - next_off)
                off = n
            else:
                off = next_off
        elif framing == "length" and length:
            if body_off + length > n:
                body = stream[body_off:n]
                partial = True
                skipped += max(0, n - (body_off + length))
                off = n
            else:
                body = stream[body_off:body_off + length]
                off = body_off + length
        else:
            body = b""
            off = body_off
        messages.append({
            "method": method,
            "target": target,
            "headers": headers,
            "set_cookies": set_cookies,
            "body": body,
            "trailers": trailers,
            "partial": partial,
        })
        if partial:
            break
    return messages, skipped


def parse_h1_responses(stream: bytes, request_methods: list[str]) -> tuple[list[dict[str, Any]], int]:
    """顺序解析 h1 响应; 用请求 method 序列处理 HEAD 无 body (尽力配对)."""
    messages: list[dict[str, Any]] = []
    skipped = 0
    n = len(stream)
    off = 0
    resp_index = 0
    while off < n:
        head_end = stream.find(b"\r\n\r\n", off)
        if head_end < 0:
            skipped += n - off
            break
        start, headers, set_cookies = _parse_h1_head(stream[off:head_end])
        match = _RESP_LINE.match(start)
        if not match:
            skipped += head_end + 4 - off
            off = head_end + 4
            continue
        status = int(match.group(3))
        reason = (match.group(4) or "").strip()
        informational = 100 <= status < 200 and status != 101
        req_method = request_methods[resp_index] if resp_index < len(request_methods) else None
        if not informational:  # 1xx 不是该请求的最终响应, 不消耗请求位
            resp_index += 1
        body_off = head_end + 4
        no_body = (
            (req_method or "").upper() == "HEAD"
            or status in (204, 304)
            or 100 <= status < 200
        )
        partial = False
        trailers: dict[str, str] = {}
        body = b""
        if no_body:
            off = body_off
        else:
            framing, length = _h1_framing(headers)
            if framing == "chunked":
                body, next_off, complete, trailers = _read_chunked(stream, body_off)
                if not complete:
                    partial = True
                    skipped += max(0, n - next_off)
                    off = n
                else:
                    off = next_off
            elif framing == "length" and length:
                if body_off + length > n:
                    body = stream[body_off:n]
                    partial = True
                    skipped += max(0, n - (body_off + length))
                    off = n
                else:
                    body = stream[body_off:body_off + length]
                    off = body_off + length
            else:
                off = body_off
        messages.append({
            "status": status,
            "reason": reason,
            "headers": headers,
            "set_cookies": set_cookies,
            "body": body,
            "trailers": trailers,
            "partial": partial,
        })
        if partial:
            break
    return messages, skipped


def h1_flows(
    conn_key: str,
    conn: dict[str, Any],
    notes: list[str],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    req_stream = b"".join(_ordered(conn["W"]))
    resp_stream = b"".join(_ordered(conn["R"]))
    requests, req_skipped = parse_h1_requests(req_stream)
    responses, resp_skipped = parse_h1_responses(
        resp_stream, [str(m["method"]) for m in requests]
    )
    if req_skipped:
        notes.append(f"{conn_key}: h1 request stream skipped {req_skipped} bytes (desync/truncation)")
    if resp_skipped:
        notes.append(f"{conn_key}: h1 response stream skipped {resp_skipped} bytes (desync/truncation)")

    final_responses = [
        item for item in responses
        if not (100 <= int(item["status"]) < 200 and int(item["status"]) != 101)
    ]
    informational_count = len(responses) - len(final_responses)
    if informational_count:
        notes.append(f"{conn_key}: ignored {informational_count} h1 informational (1xx) response(s)")
    if len(final_responses) > len(requests):
        notes.append(
            f"{conn_key}: {len(final_responses) - len(requests)} orphan h1 response(s) without paired request"
        )

    flows: list[dict[str, Any]] = []
    for index, req in enumerate(requests):
        resp = final_responses[index] if index < len(final_responses) else None
        headers: dict[str, str] = req["headers"]
        authority = headers.get("host", "")
        authority, path_full, query = _split_authority_path(authority, str(req["target"]))
        flow_notes: list[str] = []
        if resp is None:
            flow_notes.append("no response captured")
        if req.get("partial"):
            flow_notes.append("request body truncated")
        req_headers = dict(headers)
        req_body, req_body_info = decode_body(req_headers, req["body"])
        resp_headers: dict[str, str] = {}
        resp_cookies: list[str] = []
        resp_body: Any = ""
        resp_body_info: dict[str, Any] = {"len": 0}
        resp_len = 0
        status: int | None = None
        if resp is not None:
            resp_headers = dict(resp["headers"])
            resp_cookies = list(resp["set_cookies"])
            resp_len = len(resp["body"])
            if resp.get("partial"):
                flow_notes.append("response body truncated")
            if resp.get("trailers"):
                resp_headers["_trailers"] = json.dumps(resp["trailers"], ensure_ascii=False)
            resp_body, resp_body_info = decode_body(resp_headers, resp["body"])
            status = int(resp["status"])
        flow: dict[str, Any] = {
            "ssl": conn_key,
            "proto": "h1",
            "sid": None,
            "conn_ts": conn.get("first_ts"),
            "method": req["method"],
            "authority": authority,
            "path": path_full,
            "query": query,
            "req_headers": req_headers,
            "req_body": req_body,
            "req_len": len(req["body"]),
            "req_body_info": req_body_info,
            "status": status,
            "resp_headers": resp_headers,
            "resp_body": resp_body,
            "resp_len": resp_len,
            "resp_body_info": resp_body_info,
        }
        if req.get("set_cookies"):
            flow["req_set_cookies"] = req["set_cookies"]
        if resp_cookies:
            flow["resp_set_cookies"] = resp_cookies
        if flow_notes:
            flow["notes"] = flow_notes
        flows.append(flow)

    info = {
        "proto": "h1",
        "conn_ts": conn.get("first_ts"),
        "requests": len(requests),
        "responses": len(responses),
        "skipped_bytes": req_skipped + resp_skipped,
    }
    return flows, info


# --------------------------------------------------------------------------- #
# 连接分派
# --------------------------------------------------------------------------- #

def conn_proto(conn: dict[str, Any]) -> tuple[str, str]:
    """返回 (proto, 判定依据)."""
    alpns = conn.get("alpns") or set()
    w_stream = b"".join(_ordered(conn["W"]))[:len(H2_PREFACE)]
    if w_stream == H2_PREFACE:
        return "h2", "h2 preface"
    if "h2" in alpns:
        return "h2", "alpn=h2"
    if "http/1.1" in alpns:
        return "h1", "alpn=http/1.1"
    return "h1", "default h1"


def build_flows(conns: dict[str, dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """所有连接 -> flows (带连接级统计)."""
    all_flows: list[dict[str, Any]] = []
    notes: list[str] = []
    conn_stats: list[dict[str, Any]] = []
    skipped_conns: list[dict[str, Any]] = []

    for conn_key in sorted(
        conns,
        key=lambda k: (
            conns[k].get("first_ts") is None,
            conns[k].get("first_ts") or 0.0,
            k,
        ),
    ):
        conn = conns[conn_key]
        if not conn["W"] and not conn["R"]:
            continue
        proto, reason = conn_proto(conn)
        if proto == "h2" and HPACKDecoder is None:
            skipped_conns.append({
                "ssl": conn_key, "reason": "hpack module unavailable",
                "records": conn["records"], "bytes": conn["bytes"],
            })
            continue
        if proto == "h2":
            flows, info = h2_flows(conn_key, conn, notes)
        else:
            flows, info = h1_flows(conn_key, conn, notes)
        for flow in flows:
            flow["alpn_detect"] = reason
            if conn.get("truncated"):
                flow.setdefault("notes", []).append(
                    f"{conn['truncated']} ssl record(s) reported cap<total (partial capture)"
                )
        all_flows.extend(flows)
        info.update({
            "ssl": conn_key,
            "reason": reason,
            "records_W": len(conn["W"]),
            "records_R": len(conn["R"]),
            "bytes_W": sum(len(x[2]) for x in conn["W"]),
            "bytes_R": sum(len(x[2]) for x in conn["R"]),
            "conn_ts": conn.get("first_ts"),
            "truncated_records": conn.get("truncated", 0),
            "missing_ts": conn.get("missing_ts", 0),
            "flows": len(flows),
        })
        conn_stats.append(info)

    meta = {
        "connections": len(conn_stats),
        "skipped_connections": skipped_conns,
        "notes": notes,
        "conn_stats": conn_stats,
    }
    return all_flows, meta


# --------------------------------------------------------------------------- #
# 统计 / 关键字过滤 / 输出
# --------------------------------------------------------------------------- #

def build_stats(flows: list[dict[str, Any]]) -> dict[str, Any]:
    hosts: Counter[str] = Counter()
    protos: Counter[str] = Counter()
    statuses: Counter[str] = Counter()
    methods: Counter[str] = Counter()
    for flow in flows:
        hosts[flow.get("authority") or "<unknown>"] += 1
        protos[str(flow.get("proto"))] += 1
        statuses[str(flow.get("status")) if flow.get("status") is not None else "<none>"] += 1
        methods[str(flow.get("method"))] += 1
    return {
        "total": len(flows),
        "h2": protos.get("h2", 0),
        "h1": protos.get("h1", 0),
        "hosts": dict(hosts.most_common()),
        "statuses": dict(statuses.most_common()),
        "methods": dict(methods.most_common()),
    }


def find_registration_candidates(
    flows: list[dict[str, Any]],
    keywords: Iterable[str] = DEFAULT_KEYWORDS,
) -> list[dict[str, Any]]:
    """path/query/req_body/resp_body 命中关键字 (大小写不敏感) 的 flow 子集."""
    lowered = [kw.strip().lower() for kw in keywords if kw and kw.strip()]
    candidates: list[dict[str, Any]] = []
    for flow in flows:
        fields = {
            "path": str(flow.get("path") or ""),
            "query": str(flow.get("query") or ""),
            "req_body": _body_text(flow.get("req_body")),
            "resp_body": _body_text(flow.get("resp_body")),
        }
        matched_keywords: set[str] = set()
        locations: list[str] = []
        for field_name, text in fields.items():
            if not text:
                continue
            haystack = text.lower()
            for keyword in lowered:
                if keyword in haystack:
                    matched_keywords.add(keyword)
                    locations.append(f"{field_name}:{keyword}")
        if matched_keywords:
            item = dict(flow)
            item["_matches"] = sorted(matched_keywords)
            item["_match_locations"] = sorted(set(locations))
            candidates.append(item)
    return candidates


def _write_json(path: str, payload: Any) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)
        fh.write("\n")


def write_outputs(
    flows: list[dict[str, Any]],
    candidates: list[dict[str, Any]],
    art_dir: str = ARTIFACT_DIR,
    tag: str | None = None,
) -> tuple[str, str, str]:
    """写 flows_<tag>.json 与 registration_candidates_<tag>.json; 返回 (tag, 两路径)."""
    os.makedirs(art_dir, exist_ok=True)
    base_tag = tag or now_tag()
    actual_tag = base_tag
    suffix = 1
    while (
        os.path.exists(os.path.join(art_dir, f"flows_{actual_tag}.json"))
        or os.path.exists(os.path.join(art_dir, f"registration_candidates_{actual_tag}.json"))
    ):
        actual_tag = f"{base_tag}_{suffix}"
        suffix += 1
    flows_path = os.path.join(art_dir, f"flows_{actual_tag}.json")
    candidates_path = os.path.join(art_dir, f"registration_candidates_{actual_tag}.json")
    _write_json(flows_path, flows)
    _write_json(candidates_path, candidates)
    return actual_tag, flows_path, candidates_path


def print_report(
    source: str,
    load_stats: dict[str, int],
    stats: dict[str, Any],
    meta: dict[str, Any],
    candidates: list[dict[str, Any]],
    flows: list[dict[str, Any]],
    flows_path: str | None,
    candidates_path: str | None,
    verbose: bool = True,
) -> None:
    print("=" * 78)
    print(f"source          : {source}")
    print(f"ssl records     : {load_stats.get('ssl_records', 0)} "
          f"(non-ssl/ignored lines: {load_stats.get('non_ssl_lines', 0)}, "
          f"bad lines: {load_stats.get('bad_lines', 0) + load_stats.get('bad_ssl_records', 0)})")
    print(f"connections     : {meta.get('connections', 0)} "
          f"(skipped: {len(meta.get('skipped_connections') or [])})")
    print(f"flows           : total {stats['total']} | h2 {stats['h2']} | h1 {stats['h1']}")
    print(f"methods         : {stats['methods']}")
    print(f"statuses        : {stats['statuses']}")
    print("-" * 78)
    print("hosts:")
    if not stats["hosts"]:
        print("  (empty)")
    for host, count in stats["hosts"].items():
        print(f"  {count:5d}  {host}")
    print("-" * 78)
    print(f"registration candidates ({len(candidates)}):")
    for flow in candidates[:40]:
        matches = ",".join(flow.get("_matches") or [])
        print(f"  [{matches}] {flow.get('method')} {flow.get('authority')}{flow.get('path')}")
    if len(candidates) > 40:
        print(f"  ... {len(candidates) - 40} more")
    print("-" * 78)
    if verbose:
        print("flows:")
        for flow in flows:
            status = flow.get("status")
            status_text = "----" if status is None else str(status)
            authority = str(flow.get("authority") or "")[:40]
            path = str(flow.get("path") or "")[:110]
            proto = flow.get("proto") or "?"
            print(f"  {status_text:>4} {proto:<2} {str(flow.get('method')):<6} {authority}{path}")
    notes = meta.get("notes") or []
    if notes:
        print("-" * 78)
        print(f"parser notes ({len(notes)}):")
        for note in notes[:30]:
            print(f"  ! {note}")
        if len(notes) > 30:
            print(f"  ... {len(notes) - 30} more")
    for skipped in meta.get("skipped_connections") or []:
        print(f"  ! skipped {skipped.get('ssl')}: {skipped.get('reason')}")
    print("-" * 78)
    if flows_path:
        print(f"saved flows       : {flows_path}")
    if candidates_path:
        print(f"saved candidates  : {candidates_path}")
    print("=" * 78)


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #

def _parse_keywords(value: str | None) -> list[str]:
    if not value:
        return list(DEFAULT_KEYWORDS)
    keywords = [part.strip() for part in value.split(",") if part.strip()]
    return keywords or list(DEFAULT_KEYWORDS)


def main(argv: list[str] | None = None) -> int:
    _utf8_stdio()
    parser = argparse.ArgumentParser(
        description="PDD SSL 明文抓包 JSONL -> HTTP flows 还原器",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "jsonl", nargs="?",
        help=f"抓包 JSONL 路径; 缺省取 capture/ 下最新 {CAPTURE_GLOB}",
    )
    parser.add_argument("-o", "--art-dir", default=ARTIFACT_DIR, help="产物输出目录")
    parser.add_argument("--tag", default=None, help="产物时间戳标签 (默认当前时间 YYYYmmdd_HHMMSS)")
    parser.add_argument(
        "--keywords", default=None,
        help="逗号分隔的注册相关关键字 (覆盖默认集合)",
    )
    parser.add_argument("-q", "--quiet", action="store_true", help="不逐条打印 flows")
    args = parser.parse_args(argv)

    if HPACKDecoder is None:
        print("[warn] hpack module unavailable: h2 connections will be skipped "
              "(h1 still parsed). Install hpack in .venv to enable h2.", file=sys.stderr)

    source = args.jsonl or latest_capture()
    if not source:
        print(f"[error] no capture file: {os.path.join(CAPTURE_DIR, CAPTURE_GLOB)}", file=sys.stderr)
        return 2
    if not os.path.isfile(source):
        print(f"[error] capture file not found: {source}", file=sys.stderr)
        return 2

    conns, load_stats = load_capture(source)
    flows, meta = build_flows(conns)
    stats = build_stats(flows)
    candidates = find_registration_candidates(flows, _parse_keywords(args.keywords))
    tag, flows_path, candidates_path = write_outputs(flows, candidates, args.art_dir, args.tag)

    print_report(
        source=source,
        load_stats=load_stats,
        stats=stats,
        meta=meta,
        candidates=candidates,
        flows=flows,
        flows_path=flows_path,
        candidates_path=candidates_path,
        verbose=not args.quiet,
    )
    print(f"tag: {tag}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
