"""Multi-social ops: radar, distro queue, desk pack, cuan sequencer, proof drafts.

Stdlib + SQLite only. Draft-first: never posts, comments, DMs, or emails.
Stay quiet when radar signals miss the bar. Missing metrics stay {{angka}}.
"""
import argparse
import hashlib
import json
import os
import sqlite3
import sys
import time
import uuid
from contextlib import closing
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from core.db import connect_db, ensure_schema
from core.taint_guard import TaintGuard
from tools.social_agent import (
    ALIASES,
    PLATFORMS,
    beats,
    caption_lint,
    detect,
    hookscore_one,
    humanize,
    parse_rows,
)

ALL_PLATFORMS: Tuple[str, ...] = (
    "instagram", "tiktok", "youtube", "x", "threads", "linkedin", "facebook",
    "seleverse",
)
# Projects without saved targets keep the pre-SeleVerse behaviour (7 lama).
DEFAULT_PLATFORMS: Tuple[str, ...] = (
    "instagram", "tiktok", "youtube", "x", "threads", "linkedin", "facebook",
)
PLATFORM_FORMATS: Dict[str, Dict[str, str]] = {
    "instagram": {"format": "reels_carousel", "aspect": "9:16", "alt_aspect": "1:1"},
    "tiktok": {"format": "short_video", "aspect": "9:16", "alt_aspect": "1:1"},
    "youtube": {"format": "shorts", "aspect": "9:16", "alt_aspect": "16:9"},
    "x": {"format": "post_thread", "aspect": "16:9", "alt_aspect": "1:1"},
    "threads": {"format": "conversation", "aspect": "1:1", "alt_aspect": "9:16"},
    "linkedin": {"format": "professional_post", "aspect": "1:1", "alt_aspect": "16:9"},
    "facebook": {"format": "reels_page", "aspect": "9:16", "alt_aspect": "1:1"},
    "seleverse": {"format": "griot_voice", "aspect": "9:16", "alt_aspect": "1:1"},
}
ENGAGE_ANGLES: Dict[str, Tuple[str, ...]] = {
    "instagram": ("comment", "remix"),
    "tiktok": ("duet", "stitch"),
    "youtube": ("reply", "short"),
    "x": ("reply", "quote"),
    "threads": ("reply", "quote"),
    "linkedin": ("comment", "repost_note"),
    "facebook": ("comment", "share_note"),
    "seleverse": ("comment", "conversation"),
}
DESK_ASPECTS: Dict[str, Dict[str, Any]] = {
    "9:16": {"width": 1080, "height": 1920, "safe": "tengah 80% vertikal"},
    "1:1": {"width": 1080, "height": 1080, "safe": "tengah kotak, teks jauh dari tepi"},
    "16:9": {"width": 1920, "height": 1080, "safe": "judul kiri, thumbnail kanan"},
}
CUAN_CHANNELS: Tuple[str, ...] = ("email", "x", "instagram", "linkedin", "threads")
CADENCE_DAYS: Tuple[int, ...] = (0, 3, 7)
RADAR_BAR = 55.0
A5_NOTE = "Draft saja. Posting/komentar/DM/email hanya setelah persetujuan eksplisit (A5)."
MAX_ROWS = 500
SOCIAL_TABLES_SQL = """
CREATE TABLE IF NOT EXISTS social_queue (
    item_id TEXT PRIMARY KEY,
    idea TEXT NOT NULL,
    platform TEXT NOT NULL,
    format TEXT NOT NULL DEFAULT '',
    draft TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'draft',
    due_at REAL,
    media_path TEXT NOT NULL DEFAULT '',
    account TEXT NOT NULL DEFAULT '',
    approval_hash TEXT NOT NULL DEFAULT '',
    approved_at REAL,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS social_leads (
    lead_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    channel TEXT NOT NULL,
    intent TEXT NOT NULL DEFAULT 'unknown',
    status TEXT NOT NULL DEFAULT 'open',
    notes TEXT NOT NULL DEFAULT '',
    last_touch_at REAL,
    next_due_at REAL,
    cadence_step INTEGER NOT NULL DEFAULT 0,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS social_touches (
    touch_id TEXT PRIMARY KEY,
    lead_id TEXT NOT NULL,
    day_offset INTEGER NOT NULL,
    channel TEXT NOT NULL,
    draft TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'draft',
    created_at REAL NOT NULL,
    FOREIGN KEY (lead_id) REFERENCES social_leads(lead_id)
);
CREATE TABLE IF NOT EXISTS posts_log (
    post_id TEXT PRIMARY KEY,
    platform TEXT NOT NULL,
    url TEXT NOT NULL DEFAULT '',
    format TEXT NOT NULL DEFAULT '',
    hook TEXT NOT NULL DEFAULT '',
    impressions INTEGER,
    likes INTEGER,
    comments_replies INTEGER,
    saves_bookmarks INTEGER,
    profile_visits INTEGER,
    new_followers INTEGER,
    published_at REAL,
    created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS daily_growth (
    row_id TEXT PRIMARY KEY,
    day TEXT NOT NULL,
    platform TEXT NOT NULL,
    followers INTEGER NOT NULL DEFAULT 0,
    net_delta INTEGER NOT NULL DEFAULT 0,
    manual_replies INTEGER NOT NULL DEFAULT 0,
    rest_day INTEGER NOT NULL DEFAULT 0,
    created_at REAL NOT NULL,
    UNIQUE(day, platform)
);
CREATE TABLE IF NOT EXISTS peer_benchmarks (
    bench_id TEXT PRIMARY KEY,
    platform TEXT NOT NULL,
    account TEXT NOT NULL,
    url TEXT NOT NULL DEFAULT '',
    hook TEXT NOT NULL DEFAULT '',
    impressions INTEGER,
    comments_replies INTEGER,
    comment_ratio REAL NOT NULL DEFAULT 0,
    notes TEXT NOT NULL DEFAULT '',
    recorded_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS sele_radar_imports (
    day TEXT NOT NULL,
    query TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    fetched_at REAL NOT NULL,
    PRIMARY KEY(day, query)
);
CREATE TABLE IF NOT EXISTS draft_bank (
    draft_id TEXT PRIMARY KEY,
    platform TEXT NOT NULL,
    format TEXT NOT NULL DEFAULT '',
    hook TEXT NOT NULL DEFAULT '',
    body TEXT NOT NULL DEFAULT '',
    priority INTEGER NOT NULL DEFAULT 50,
    status TEXT NOT NULL DEFAULT 'draft',
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
"""
QUEUE_STATUSES = ("draft", "approved", "scheduled", "posted_manual", "skipped")
LEAD_STATUSES = ("open", "waiting", "won", "lost", "closed")
_GUARD = TaintGuard()


def canonical_platform(name: str) -> str:
    key = ALIASES.get(name.lower().strip(), name.lower().strip())
    if key not in PLATFORMS:
        raise ValueError("unknown platform: %s" % name)
    return key


def load_targets(project_dir: Optional[Any] = None) -> List[str]:
    """Read saved social targets from <project_dir>/STATE.json.

    Missing dir/file/key or an empty list returns DEFAULT_PLATFORMS (7 lama),
    so old projects keep working unchanged. Unknown names are an error,
    never silently dropped.
    """
    if not project_dir:
        return list(DEFAULT_PLATFORMS)
    state = Path(project_dir) / "STATE.json"
    if not state.is_file():
        return list(DEFAULT_PLATFORMS)
    try:
        data = json.loads(state.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError("STATE.json tidak bisa dibaca: %s" % exc) from exc
    raw = data.get("targets") if isinstance(data, dict) else None
    if not raw:
        return list(DEFAULT_PLATFORMS)
    if not isinstance(raw, list):
        raise ValueError("targets di STATE.json harus berupa list")
    chosen: List[str] = []
    for item in raw:
        plat = canonical_platform(str(item))
        if plat not in chosen:
            chosen.append(plat)
    return chosen or list(DEFAULT_PLATFORMS)


def resolve_db_path(db_path: Optional[Path] = None) -> Path:
    if db_path is not None:
        return Path(db_path)
    data = Path(os.environ.get("MUSE7_DATA_DIR", str(Path.home() / ".muse7")))
    return data / "muse7.db"


def ensure_social_tables(db_path: Optional[Path] = None) -> Path:
    path = resolve_db_path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    ensure_schema(path)
    with closing(connect_db(path)) as conn:
        conn.executescript(SOCIAL_TABLES_SQL)
        # Migration for DBs created before approval-bound queue (PR4).
        cols = {row[1] for row in conn.execute("PRAGMA table_info(social_queue)")}
        for col, ddl in (
            ("media_path", "ALTER TABLE social_queue ADD COLUMN media_path TEXT NOT NULL DEFAULT ''"),
            ("account", "ALTER TABLE social_queue ADD COLUMN account TEXT NOT NULL DEFAULT ''"),
            ("approval_hash", "ALTER TABLE social_queue ADD COLUMN approval_hash TEXT NOT NULL DEFAULT ''"),
            ("approved_at", "ALTER TABLE social_queue ADD COLUMN approved_at REAL"),
        ):
            if col not in cols:
                conn.execute(ddl)
        # Migration: posts_log metrics become nullable (missing != 0, PR6).
        row = conn.execute(
            "SELECT sql FROM sqlite_master WHERE type='table'"
            " AND name='posts_log'").fetchone()
        if row and "impressions INTEGER NOT NULL" in (row[0] or ""):
            conn.executescript("""
                ALTER TABLE posts_log RENAME TO posts_log_old;
                CREATE TABLE posts_log (
                    post_id TEXT PRIMARY KEY, platform TEXT NOT NULL,
                    url TEXT NOT NULL DEFAULT '', format TEXT NOT NULL DEFAULT '',
                    hook TEXT NOT NULL DEFAULT '', impressions INTEGER,
                    likes INTEGER, comments_replies INTEGER,
                    saves_bookmarks INTEGER, profile_visits INTEGER,
                    new_followers INTEGER, published_at REAL,
                    created_at REAL NOT NULL);
                INSERT INTO posts_log SELECT * FROM posts_log_old;
                DROP TABLE posts_log_old;
            """)
        conn.commit()
    return path


def _scrub(text: str) -> str:
    cleaned, _hits = _GUARD.scrub_untrusted_text(text or "")
    return cleaned.strip()


def _now() -> float:
    return time.time()


def _new_id(prefix: str) -> str:
    return "%s_%s" % (prefix, uuid.uuid4().hex[:12])


def _as_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(str(value).replace(",", "").strip() or default)
    except (TypeError, ValueError):
        return default


def parse_signal_rows(raw: str) -> List[Dict[str, Any]]:
    text = raw.strip()
    if not text:
        return []
    if text[0] in "[{":
        data = json.loads(text)
        if isinstance(data, dict):
            data = data.get("signals") or data.get("rows") or [data]
        if not isinstance(data, list):
            raise ValueError("JSON radar input must be a list")
        rows = [r for r in data if isinstance(r, dict)]
    else:
        rows = parse_rows(text)
    if len(rows) > MAX_ROWS:
        raise ValueError("radar input exceeds %d rows" % MAX_ROWS)
    return rows


def radar(rows: Sequence[Dict[str, Any]], bar: float = RADAR_BAR,
          keywords: Optional[Sequence[str]] = None) -> Dict[str, Any]:
    keys = [k.lower() for k in (keywords or []) if str(k).strip()]
    scored: List[Dict[str, Any]] = []
    for row in rows:
        platform_raw = str(row.get("platform") or "x").strip() or "x"
        try:
            platform = canonical_platform(platform_raw)
        except ValueError:
            continue
        body = _scrub(str(row.get("text") or row.get("hook") or row.get("title") or ""))
        if not body:
            continue
        mentions = _as_float(row.get("mentions"), 0.0)
        engagement = _as_float(row.get("engagement") or row.get("views"), 0.0)
        age_hours = _as_float(row.get("age_hours"), 24.0)
        recency = 100.0 if age_hours <= 24 else 70.0 if age_hours <= 72 else 40.0 if age_hours <= 168 else 15.0
        heat = min(100.0, mentions * 8.0 + min(engagement, 5000.0) / 50.0)
        hook = hookscore_one(body[:180])
        key_hit = 20.0 if keys and any(k in body.lower() for k in keys) else 0.0
        score = round(min(100.0, 0.35 * recency + 0.30 * heat + 0.25 * hook["score"] + key_hit), 1)
        angles = ENGAGE_ANGLES[platform]
        scored.append({
            "platform": platform,
            "source": _scrub(str(row.get("source") or row.get("account") or "")),
            "text": body[:400],
            "score": score,
            "hook_verdict": hook["verdict"],
            "angles": list(angles),
            "age_hours": age_hours,
        })
    scored.sort(key=lambda r: r["score"], reverse=True)
    cleared = [r for r in scored if r["score"] >= bar]
    if not cleared:
        return {
            "status": "QUIET",
            "bar": bar,
            "scanned": len(scored),
            "cleared": 0,
            "briefs": [],
            "note": "Tidak ada sinyal yang lolos ambang. Tetap diam.",
            "a5": A5_NOTE,
        }
    briefs: List[Dict[str, Any]] = []
    for item in cleared[:8]:
        angle = item["angles"][0]
        draft = humanize(
            "Soal: %s. Sudut %s di %s. Satu klaim, satu tanya."
            % (item["text"][:140], angle, PLATFORMS[item["platform"]]["label"])
        )["text"]
        briefs.append({
            "platform": item["platform"],
            "angle": angle,
            "alt_angle": item["angles"][1] if len(item["angles"]) > 1 else angle,
            "source": item["source"],
            "score": item["score"],
            "draft": draft,
            "why": "Skor %.1f >= %.1f; hook %s" % (item["score"], bar, item["hook_verdict"]),
        })
    return {
        "status": "ACTION",
        "bar": bar,
        "scanned": len(scored),
        "cleared": len(cleared),
        "briefs": briefs,
        "a5": A5_NOTE,
        "note": "Brief engagement draft. Bukan perintah posting.",
    }


SELE_MCP_URL = "https://seleid.dev/mcp"


def _default_mcp_fetcher(url: str, payload: Dict[str, Any],
                         headers: Dict[str, str]) -> Any:
    """POST one JSON-RPC message; returns (status, headers, body_text)."""
    import urllib.error
    import urllib.request
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode("utf-8"),
        headers={**headers,
                 "User-Agent": "SSRAM7A/1.0 (+https://github.com/fahmi0812/SSRAM7A)"},
        method="POST")
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return resp.status, dict(resp.headers), resp.read().decode(
                "utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return exc.code, dict(exc.headers or {}), exc.read().decode(
            "utf-8", "replace")


def _parse_mcp_body(body: str) -> Dict[str, Any]:
    """Parse a JSON-RPC response given as JSON or SSE (data: lines)."""
    text = (body or "").strip()
    if not text:
        return {}
    try:
        parsed = json.loads(text)
        return parsed if isinstance(parsed, dict) else {"result": parsed}
    except json.JSONDecodeError:
        pass
    last: Dict[str, Any] = {}
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("data:"):
            chunk = line[5:].strip()
            if chunk and chunk != "[DONE]":
                try:
                    parsed = json.loads(chunk)
                except json.JSONDecodeError:
                    continue
                if isinstance(parsed, dict):
                    last = parsed
    if not last:
        raise ValueError("respons MCP Sele tidak bisa diparse (bukan JSON/SSE)")
    return last


def _mcp_call(fetcher: Any, payload: Dict[str, Any],
              session: Optional[str] = None) -> Any:
    headers = {"Content-Type": "application/json",
               "Accept": "application/json, text/event-stream"}
    if session:
        headers["Mcp-Session-Id"] = session
    try:
        status, resp_headers, body = fetcher(SELE_MCP_URL, payload, headers)
    except Exception as exc:  # network down etc: clear error, no fake data
        raise ValueError("impor MCP Sele gagal (network): %s" % exc) from exc
    if status == 429:
        raise ValueError("impor MCP Sele kena rate limit (429); "
                         "hormati Retry-After, jangan bypass")
    if status >= 400:
        raise ValueError("impor MCP Sele gagal: HTTP %s" % status)
    new_session = None
    for key, value in (resp_headers or {}).items():
        if key.lower() == "mcp-session-id":
            new_session = value
    return _parse_mcp_body(body), new_session or session


def _sele_signals(result: Any) -> List[Dict[str, Any]]:
    """Extract title/url signals; missing metrics stay 'belum ada'."""
    items: List[Any] = []
    def collect(node: Any) -> None:
        if isinstance(node, list):
            items.extend(x for x in node if isinstance(x, dict))
        elif isinstance(node, dict):
            for key in ("items", "results", "data", "catalogue", "posts"):
                if isinstance(node.get(key), list):
                    collect(node[key])
                    return
            if isinstance(node.get("structuredContent"), (dict, list)):
                collect(node["structuredContent"])
                return
            content = node.get("content")
            if isinstance(content, list):
                for part in content:
                    if isinstance(part, dict) and part.get("type") == "text":
                        try:
                            collect(json.loads(part.get("text") or ""))
                        except (json.JSONDecodeError, TypeError):
                            pass
                return
            if node.get("title") or node.get("url") or node.get("link"):
                items.append(node)
    collect(result)
    signals = []
    for item in items[:20]:
        signals.append({
            "title": _scrub(str(item.get("title") or item.get("name") or "")),
            "url": str(item.get("url") or item.get("link")
                       or item.get("canonical_url") or ""),
            "platform": "seleverse",
            "views": item.get("views", item.get("qualified_views", "belum ada")),
            "likes": item.get("likes", "belum ada"),
        })
    return signals


def radar_sele(query: str, db_path: Optional[Path] = None,
               fetcher: Any = None, force: bool = False,
               project_dir: Optional[Any] = None,
               day: Optional[str] = None) -> Dict[str, Any]:
    """Import public Sele catalogue signals via read-only MCP, cached daily.

    Never posts. Network/HTTP failure is a clear error with no fake data.
    """
    q = (query or "").strip()[:80]
    if not q:
        raise ValueError("keywords wajib untuk radar --source sele")
    if project_dir and "seleverse" not in load_targets(project_dir):
        raise ValueError(
            "seleverse tidak ada di targets project; tambahkan dulu via "
            "ssram setup --targets ...,seleverse")
    from datetime import date
    day_key = day or date.today().isoformat()
    path = ensure_social_tables(db_path)
    if not force:
        with closing(connect_db(path)) as conn:
            row = conn.execute(
                "SELECT payload_json, fetched_at FROM sele_radar_imports"
                " WHERE day=? AND query=?", (day_key, q)).fetchone()
        if row:
            cached = json.loads(row[0])
            cached["cached"] = True
            cached["fetched_at"] = row[1]
            return cached
    fetch = fetcher or _default_mcp_fetcher
    init, session = _mcp_call(fetch, {
        "jsonrpc": "2.0", "id": 1, "method": "initialize",
        "params": {"protocolVersion": "2025-03-26", "capabilities": {},
                   "clientInfo": {"name": "ssram7a", "version": "1.0"}}})
    if init.get("error"):
        raise ValueError("MCP Sele initialize error: %s" % init["error"])
    _mcp_call(fetch, {"jsonrpc": "2.0",
                      "method": "notifications/initialized"}, session)
    listed, session = _mcp_call(fetch, {
        "jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}, session)
    tools = ((listed.get("result") or {}).get("tools") or [])
    tool = next((x for x in tools
                 if isinstance(x, dict) and x.get("name") == "verse_catalogue_search"),
                None)
    if tools and tool is None:
        raise ValueError("tool verse_catalogue_search tidak tersedia di MCP Sele")
    props = {}
    if tool:
        props = ((tool.get("inputSchema") or {}).get("properties") or {})
    arguments: Dict[str, Any] = {}
    for key in ("query", "q", "keyword", "keywords", "search"):
        if not props or key in props:
            arguments[key] = q
            break
    for key in ("limit", "max_results", "count"):
        if key in props:
            arguments[key] = 20
            break
    called, _ = _mcp_call(fetch, {
        "jsonrpc": "2.0", "id": 3, "method": "tools/call",
        "params": {"name": "verse_catalogue_search",
                   "arguments": arguments}}, session)
    if called.get("error"):
        raise ValueError("MCP Sele tools/call error: %s" % called["error"])
    signals = _sele_signals(called.get("result"))
    out = {"mode": "radar", "source": "sele", "query": q, "day": day_key,
           "signals": signals, "count": len(signals), "cached": False,
           "a5": A5_NOTE,
           "note": "Impor katalog publik read-only; metrik kosong = belum ada. "
                   "Bukan perintah posting."}
    now = _now()
    with closing(connect_db(path)) as conn:
        conn.execute(
            "INSERT OR REPLACE INTO sele_radar_imports"
            "(day, query, payload_json, fetched_at) VALUES (?,?,?,?)",
            (day_key, q, json.dumps(out, ensure_ascii=False), now))
        conn.commit()
    out["fetched_at"] = now
    return out


def distro(idea: str, platforms: Optional[Sequence[str]] = None) -> Dict[str, Any]:
    core = _scrub(idea)
    if not core:
        raise ValueError("idea is empty")
    chosen = [canonical_platform(p) for p in (platforms or DEFAULT_PLATFORMS)]
    drafts: List[Dict[str, Any]] = []
    for platform in chosen:
        meta = PLATFORM_FORMATS[platform]
        label = PLATFORMS[platform]["label"]
        if platform == "x":
            body = "%s. Satu klaim." % core[:240]
        elif platform == "linkedin":
            body = "Catatan kerja: %s. Konteks, bukti, satu ajakan diskusi." % core
        elif platform == "threads":
            body = "%s — menurutmu bagian mana yang paling kepakai?" % core
        elif platform == "youtube":
            body = "%s. Tonton sampai payoff, lalu cek deskripsi." % core
        elif platform == "tiktok":
            body = "%s. Hook 3 detik, teks layar, satu ajakan." % core
        elif platform == "instagram":
            body = "%s. Simpan jika langkahnya kepakai." % core
        elif platform == "seleverse":
            body = "%s. Griot/voice pendek, ajak ngobrol di komentar." % core
        else:
            body = "%s. Konteks komunitas, caption lebih panjang." % core
        cleaned = humanize(body)["text"]
        lint = caption_lint(cleaned, platform=platform)
        drafts.append({
            "platform": platform,
            "label": label,
            "format": meta["format"],
            "aspect": meta["aspect"],
            "alt_aspect": meta["alt_aspect"],
            "draft": cleaned,
            "lint": lint,
            "status": "draft",
        })
    return {
        "idea": core,
        "platforms": chosen,
        "drafts": drafts,
        "count": len(drafts),
        "a5": A5_NOTE,
        "note": "Tulis ulang per platform; jangan tempel identik.",
    }


def _approval_hash(row: Dict[str, Any]) -> str:
    payload = json.dumps([
        row.get("draft") or "", row.get("media_path") or "",
        row.get("account") or "", row.get("platform") or "",
        row.get("due_at"),
    ], ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def parse_due(value: Any) -> Optional[float]:
    """Parse ISO8601 (or epoch seconds) into epoch float; empty -> None."""
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        return float(value)
    from datetime import datetime
    raw = str(value).strip()
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("due harus ISO8601, mis. 2026-12-31T19:00:00+07:00") from exc
    return dt.timestamp()


def _queue_row(conn: Any, item_id: str) -> Dict[str, Any]:
    row = conn.execute(
        "SELECT * FROM social_queue WHERE item_id = ?", (item_id,)).fetchone()
    if row is None:
        raise ValueError("queue item not found: %s" % item_id)
    return dict(row)


def queue_add(idea: str, platform: str, draft: str = "",
              due_at: Optional[float] = None,
              media_path: str = "", account: str = "",
              db_path: Optional[Path] = None) -> Dict[str, Any]:
    path = ensure_social_tables(db_path)
    plat = canonical_platform(platform)
    now = _now()
    item_id = _new_id("q")
    body = _scrub(draft or idea)
    with closing(connect_db(path)) as conn:
        conn.execute(
            "INSERT INTO social_queue(item_id, idea, platform, format, draft, status,"
            " due_at, media_path, account, approval_hash, approved_at,"
            " created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (item_id, _scrub(idea), plat, PLATFORM_FORMATS[plat]["format"], body,
             "draft", due_at, media_path or "", account or "", "", None, now, now),
        )
        conn.commit()
    return {"item_id": item_id, "platform": plat, "status": "draft",
            "due_at": due_at, "media_path": media_path or "",
            "account": account or "", "a5": A5_NOTE}


def queue_approve(item_id: str, db_path: Optional[Path] = None) -> Dict[str, Any]:
    """Approve exact content: hash binds draft+media+account+platform+due."""
    path = ensure_social_tables(db_path)
    now = _now()
    with closing(connect_db(path)) as conn:
        row = _queue_row(conn, item_id)
        digest = _approval_hash(row)
        conn.execute(
            "UPDATE social_queue SET status='approved', approval_hash=?,"
            " approved_at=?, updated_at=? WHERE item_id=?",
            (digest, now, now, item_id))
        conn.commit()
    return {"item_id": item_id, "status": "approved",
            "approval_hash": digest, "approved_at": now, "a5": A5_NOTE}


def queue_edit(item_id: str, draft: Optional[str] = None,
               media_path: Optional[str] = None,
               account: Optional[str] = None,
               due_at: Any = ...,
               db_path: Optional[Path] = None) -> Dict[str, Any]:
    """Edit content; any edit voids approval (must approve again)."""
    path = ensure_social_tables(db_path)
    with closing(connect_db(path)) as conn:
        row = _queue_row(conn, item_id)
        if draft is not None:
            row["draft"] = _scrub(draft)
        if media_path is not None:
            row["media_path"] = media_path
        if account is not None:
            row["account"] = account
        if due_at is not ...:
            row["due_at"] = parse_due(due_at)
        conn.execute(
            "UPDATE social_queue SET draft=?, media_path=?, account=?, due_at=?,"
            " status='draft', approval_hash='', approved_at=NULL, updated_at=?"
            " WHERE item_id=?",
            (row["draft"], row["media_path"], row["account"], row["due_at"],
             _now(), item_id))
        conn.commit()
        updated = _queue_row(conn, item_id)
    return {"item_id": item_id, "status": "draft",
            "approval_hash": "", "item": updated, "a5": A5_NOTE,
            "note": "Isi berubah: persetujuan lama batal, wajib approve ulang."}


def queue_list(status: Optional[str] = None, due_only: bool = False,
               db_path: Optional[Path] = None) -> Dict[str, Any]:
    path = ensure_social_tables(db_path)
    now = _now()
    sql = "SELECT * FROM social_queue"
    args: List[Any] = []
    clauses: List[str] = []
    if status:
        if status not in QUEUE_STATUSES:
            raise ValueError("unknown queue status: %s" % status)
        clauses.append("status = ?")
        args.append(status)
    if due_only:
        clauses.append("due_at IS NOT NULL AND due_at <= ? AND status IN ('draft','approved','scheduled')")
        args.append(now)
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY COALESCE(due_at, created_at) ASC"
    with closing(connect_db(path)) as conn:
        rows = [dict(r) for r in conn.execute(sql, args).fetchall()]
    return {"items": rows, "count": len(rows), "a5": A5_NOTE}


def queue_set_status(item_id: str, status: str,
                     db_path: Optional[Path] = None) -> Dict[str, Any]:
    if status not in QUEUE_STATUSES:
        raise ValueError("unknown queue status: %s" % status)
    if status == "approved":
        return queue_approve(item_id, db_path=db_path)
    path = ensure_social_tables(db_path)
    with closing(connect_db(path)) as conn:
        row = _queue_row(conn, item_id)
        if status in ("scheduled", "posted_manual"):
            if row.get("status") not in ("approved", "scheduled") or \
                    not row.get("approval_hash") or \
                    row["approval_hash"] != _approval_hash(row):
                raise ValueError(
                    "status %s butuh approval terikat isi yang cocok; "
                    "jalankan queue approve dulu (isi berubah = approve ulang)"
                    % status)
        extra = ""
        if status == "draft":
            extra = ", approval_hash='', approved_at=NULL"
        conn.execute(
            "UPDATE social_queue SET status = ?, updated_at = ?%s WHERE item_id = ?" % extra,
            (status, _now(), item_id),
        )
        conn.commit()
    return {"item_id": item_id, "status": status, "a5": A5_NOTE}


def desk_pack(script: str, aspect: str = "9:16",
              caption: str = "", alt_text: str = "",
              title: str = "") -> Dict[str, Any]:
    if aspect not in DESK_ASPECTS:
        raise ValueError("aspect must be 9:16, 1:1, or 16:9")
    spec = DESK_ASPECTS[aspect]
    timed = beats(_scrub(script), wpm=150.0)
    cap = _scrub(caption or title or script.split(".")[0])
    alt = _scrub(alt_text or ("Cuplikan: %s" % (title or cap[:80])))
    stamps = [
        {"index": b["index"], "start": b["start"], "seconds": b["seconds"],
         "caption": b["text"][:80]}
        for b in timed["beats"][:12]
    ]
    return {
        "aspect": aspect,
        "width": spec["width"],
        "height": spec["height"],
        "safe_zone": spec["safe"],
        "title": _scrub(title),
        "caption": cap,
        "alt_text": alt,
        "timestamps": stamps,
        "total_seconds": timed["total_seconds"],
        "beat_flags": timed["flags"],
        "thumbnail": {
            "aspect": aspect,
            "text": (_scrub(title) or cap)[:42],
            "note": "Thumbnail teks pendek, kontras tinggi, tanpa klaim baru.",
        },
        "platforms": {
            p: {
                "primary": PLATFORM_FORMATS[p]["aspect"] == aspect,
                "format": PLATFORM_FORMATS[p]["format"],
            }
            for p in ALL_PLATFORMS
        },
        "a5": A5_NOTE,
        "note": "Paket stills/clips/thumbnail. Render tetap lewat studio clip/render.",
    }


def cuan_add(name: str, channel: str, intent: str = "unknown",
             notes: str = "", db_path: Optional[Path] = None) -> Dict[str, Any]:
    ch = channel.lower().strip()
    aliases = {"ig": "instagram", "li": "linkedin", "twitter": "x"}
    ch = aliases.get(ch, ch)
    if ch not in CUAN_CHANNELS:
        raise ValueError("channel must be email, x, instagram, linkedin, or threads")
    path = ensure_social_tables(db_path)
    now = _now()
    lead_id = _new_id("lead")
    next_due = now  # Day 0
    with closing(connect_db(path)) as conn:
        conn.execute(
            "INSERT INTO social_leads(lead_id, name, channel, intent, status, notes,"
            " last_touch_at, next_due_at, cadence_step, created_at, updated_at)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (lead_id, _scrub(name), ch, _scrub(intent) or "unknown", "open",
             _scrub(notes), None, next_due, 0, now, now),
        )
        conn.commit()
    draft = cuan_draft(lead_id, db_path=path)
    return {"lead_id": lead_id, "channel": ch, "status": "open",
            "next_due_at": next_due, "day0_draft": draft, "a5": A5_NOTE}


def _lead_row(conn: sqlite3.Connection, lead_id: str) -> Dict[str, Any]:
    row = conn.execute("SELECT * FROM social_leads WHERE lead_id = ?", (lead_id,)).fetchone()
    if row is None:
        raise ValueError("lead not found: %s" % lead_id)
    return dict(row)


def cuan_draft(lead_id: str, db_path: Optional[Path] = None) -> Dict[str, Any]:
    path = ensure_social_tables(db_path)
    with closing(connect_db(path)) as conn:
        lead = _lead_row(conn, lead_id)
        step = int(lead["cadence_step"] or 0)
        day = CADENCE_DAYS[min(step, len(CADENCE_DAYS) - 1)]
        name = lead["name"]
        channel = lead["channel"]
        intent = lead["intent"]
        if day == 0:
            body = "Halo %s, saya follow-up soal %s. Kalau masih relevan, kabari slot 10 menit." % (
                name, intent)
        elif day == 3:
            body = "Halo %s, follow-up hari ke-3. Masih terbuka untuk bahas %s?" % (name, intent)
        else:
            body = "Halo %s, penutup loop hari ke-7 soal %s. Jika tidak, saya tutup follow-up." % (
                name, intent)
        cleaned = humanize(body)["text"]
        touch_id = _new_id("touch")
        conn.execute(
            "INSERT INTO social_touches(touch_id, lead_id, day_offset, channel, draft, status, created_at)"
            " VALUES (?,?,?,?,?,?,?)",
            (touch_id, lead_id, day, channel, cleaned, "draft", _now()),
        )
        conn.commit()
    return {
        "touch_id": touch_id,
        "lead_id": lead_id,
        "channel": channel,
        "day_offset": day,
        "draft": cleaned,
        "status": "draft",
        "a5": A5_NOTE,
        "note": "Jangan kirim otomatis.",
    }


def cuan_advance(lead_id: str, db_path: Optional[Path] = None) -> Dict[str, Any]:
    path = ensure_social_tables(db_path)
    now = _now()
    with closing(connect_db(path)) as conn:
        lead = _lead_row(conn, lead_id)
        step = int(lead["cadence_step"] or 0) + 1
        if step >= len(CADENCE_DAYS):
            conn.execute(
                "UPDATE social_leads SET status = ?, cadence_step = ?, last_touch_at = ?,"
                " next_due_at = NULL, updated_at = ? WHERE lead_id = ?",
                ("waiting", step, now, now, lead_id),
            )
            conn.commit()
            return {"lead_id": lead_id, "status": "waiting", "cadence_step": step,
                    "note": "Cadence Day 0/3/7 selesai. Cek loop closer.", "a5": A5_NOTE}
        created = float(lead["created_at"])
        next_due = created + CADENCE_DAYS[step] * 86400.0
        conn.execute(
            "UPDATE social_leads SET cadence_step = ?, last_touch_at = ?, next_due_at = ?,"
            " status = ?, updated_at = ? WHERE lead_id = ?",
            (step, now, next_due, "open", now, lead_id),
        )
        conn.commit()
    return {"lead_id": lead_id, "cadence_step": step, "next_due_at": next_due,
            "status": "open", "a5": A5_NOTE}


def cuan_close(lead_id: str, status: str = "closed",
               db_path: Optional[Path] = None) -> Dict[str, Any]:
    if status not in LEAD_STATUSES:
        raise ValueError("unknown lead status: %s" % status)
    path = ensure_social_tables(db_path)
    with closing(connect_db(path)) as conn:
        _lead_row(conn, lead_id)
        conn.execute(
            "UPDATE social_leads SET status = ?, next_due_at = NULL, updated_at = ?"
            " WHERE lead_id = ?",
            (status, _now(), lead_id),
        )
        conn.commit()
    return {"lead_id": lead_id, "status": status, "a5": A5_NOTE}


def cuan_list(db_path: Optional[Path] = None) -> Dict[str, Any]:
    path = ensure_social_tables(db_path)
    with closing(connect_db(path)) as conn:
        rows = [dict(r) for r in conn.execute(
            "SELECT * FROM social_leads ORDER BY created_at DESC").fetchall()]
    return {"leads": rows, "count": len(rows), "a5": A5_NOTE}


def cuan_due(db_path: Optional[Path] = None) -> Dict[str, Any]:
    path = ensure_social_tables(db_path)
    now = _now()
    with closing(connect_db(path)) as conn:
        due = [dict(r) for r in conn.execute(
            "SELECT * FROM social_leads WHERE status IN ('open','waiting')"
            " AND next_due_at IS NOT NULL AND next_due_at <= ?"
            " ORDER BY next_due_at ASC",
            (now,),
        ).fetchall()]
        unclosed = [dict(r) for r in conn.execute(
            "SELECT * FROM social_leads WHERE status IN ('open','waiting')"
            " AND cadence_step >= 3 AND (next_due_at IS NULL OR next_due_at <= ?)",
            (now,),
        ).fetchall()]
    return {
        "due": due,
        "unclosed_loops": unclosed,
        "due_count": len(due),
        "unclosed_count": len(unclosed),
        "a5": A5_NOTE,
        "note": "Loop closer: follow-up jatuh tempo atau cadence habis tanpa status closed/won/lost.",
    }


def proof_draft(notes: str, metrics: Optional[Dict[str, Any]] = None,
                client: str = "") -> Dict[str, Any]:
    body = _scrub(notes)
    if not body:
        raise ValueError("notes are empty")
    metrics = metrics or {}
    verified: Dict[str, Any] = {}
    missing: List[str] = []
    for key in ("views", "follows", "leads", "clicks", "revenue"):
        if key in metrics and str(metrics[key]).strip() not in ("", "{{angka}}"):
            verified[key] = metrics[key]
        else:
            missing.append(key)
    metric_line = ", ".join(
        "%s=%s" % (k, verified[k]) for k in verified
    ) or "metrik terverifikasi belum ada"
    placeholders = ", ".join("%s={{angka}}" % k for k in missing)
    who = _scrub(client) or "{{klien}}"
    case = humanize(
        "Studi kasus %s. Fakta proyek: %s. Metrik: %s. %s"
        % (who, body[:500], metric_line, placeholders)
    )["text"]
    detect_row = detect(case)
    hooks = [
        {"hypothesis": "Hook bukti: sebut 1 angka terverifikasi di 3 detik pertama.",
         "label": "hipotesis"},
        {"hypothesis": "Hook proses: tunjukkan sebelum/sesudah dari catatan proyek.",
         "label": "hipotesis"},
        {"hypothesis": "Hook keberatan: jawab 1 keraguan yang tertulis di catatan.",
         "label": "hipotesis"},
    ]
    if verified:
        first_key = next(iter(verified))
        hooks[0]["hypothesis"] = (
            "Hook bukti: %s %s dari catatan terverifikasi." % (first_key, verified[first_key])
        )
        hooks[0]["label"] = "sebagian" if missing else "terverifikasi"
    return {
        "client": who,
        "case_study": case,
        "verified_metrics": verified,
        "missing_metrics": missing,
        "hook_hypotheses": hooks,
        "detect": {"score": detect_row["score"], "verdict": detect_row["verdict"]},
        "a5": A5_NOTE,
        "note": "Jangan isi {{angka}} tanpa sumber. Label: terverifikasi/sebagian/hipotesis.",
    }


def _resolve_platforms(platforms: Optional[Sequence[str]] = None,
                       project_dir: Optional[Any] = None) -> List[str]:
    if platforms:
        chosen: List[str] = []
        for item in platforms:
            plat = canonical_platform(str(item))
            if plat not in chosen:
                chosen.append(plat)
        return chosen
    if project_dir:
        return load_targets(project_dir)
    return list(DEFAULT_PLATFORMS)


def audit_profile(text: str, platforms: Optional[Sequence[str]] = None,
                  project_dir: Optional[Any] = None) -> Dict[str, Any]:
    """Offline compliance/profile checklist per target. Draft-first, no posting."""
    core = _scrub(text)
    if not core:
        raise ValueError("text is empty")
    chosen = _resolve_platforms(platforms, project_dir)
    rows = []
    for plat in chosen:
        lint = caption_lint(core, platform=plat)
        checks = [
            {"check": "caption_length", "status": next(
                c["status"] for c in lint["checks"] if c["check"] == "length"),
             "detail": "%s limit %s karakter (advisory)" % (
                 PLATFORMS[plat]["label"], PLATFORMS[plat]["limit"])},
            {"check": "no_fake_engagement", "status": "PASS",
             "detail": "Tidak ada bot like/follow/komen/view; interaksi manual manusia."},
            {"check": "approval_gate", "status": "PASS",
             "detail": "Posting/balasan hanya setelah kata post/kirim dari pemilik akun."},
            {"check": "ai_disclosure", "status": "WARN",
             "detail": "Cek label AI di platform sebelum terbit bila konten AI-generated."},
        ]
        if plat == "seleverse":
            checks.append({"check": "sele_manual_posting", "status": "WARN",
                           "detail": "Posting Sele manual sampai jalur resmi rilis; "
                                     "Brief maks 500 karakter."})
        rows.append({"platform": plat, "label": PLATFORMS[plat]["label"],
                     "format": PLATFORM_FORMATS[plat]["format"],
                     "checks": checks, "lint": lint})
    return {"mode": "audit", "targets": chosen, "platforms": rows,
            "a5": A5_NOTE, "note": "Checklist offline; bukan audit akun live."}


def content_plan(text: str, days: int = 30,
                 platforms: Optional[Sequence[str]] = None,
                 project_dir: Optional[Any] = None) -> Dict[str, Any]:
    """Deterministic 7/30-day draft plan rotating across targets."""
    core = _scrub(text)
    if not core:
        raise ValueError("text is empty")
    if days not in (7, 30):
        raise ValueError("days harus 7 atau 30")
    chosen = _resolve_platforms(platforms, project_dir)
    entries = []
    for day in range(1, days + 1):
        plat = chosen[(day - 1) % len(chosen)]
        entries.append({
            "day": day, "platform": plat,
            "format": PLATFORM_FORMATS[plat]["format"],
            "aspect": PLATFORM_FORMATS[plat]["aspect"],
            "tema": core,
            "angle": ENGAGE_ANGLES[plat][(day - 1) % len(ENGAGE_ANGLES[plat])],
            "status": "draft",
        })
    return {"mode": "plan", "days": days, "targets": chosen,
            "entries": entries, "a5": A5_NOTE,
            "note": "Rencana draf; tiap posting tetap butuh persetujuan isi."}


def short_video_brief(text: str, platforms: Optional[Sequence[str]] = None,
                      project_dir: Optional[Any] = None) -> Dict[str, Any]:
    """Short-video brief: hook, beats, caption lint per target."""
    core = _scrub(text)
    if not core:
        raise ValueError("text is empty")
    chosen = _resolve_platforms(platforms, project_dir)
    hook = core.splitlines()[0].strip()
    rows = []
    for plat in chosen:
        note = ""
        if plat == "seleverse":
            note = "Griot maks 3 menit; voice maks 7 menit/64MB; upload manual."
        rows.append({"platform": plat, "label": PLATFORMS[plat]["label"],
                     "format": PLATFORM_FORMATS[plat]["format"],
                     "aspect": PLATFORM_FORMATS[plat]["aspect"],
                     "caption_lint": caption_lint(core, platform=plat),
                     "note": note})
    return {"mode": "short-video", "hook": hook,
            "hookscore": hookscore_one(hook), "beats": beats(core),
            "shotlist": [
                {"t": "0-3s", "shot": "Hook visual + teks layar: %s" % hook[:80]},
                {"t": "3-15s", "shot": "Bukti/konflik utama, satu klaim per beat."},
                {"t": "15-20s", "shot": "Payoff/twist, lalu satu pertanyaan komentar."},
            ],
            "targets": chosen, "platforms": rows, "a5": A5_NOTE,
            "note": "Brief draf offline; render dan posting butuh persetujuan."}


def distro_enqueue(idea: str, db_path: Optional[Path] = None,
                   platforms: Optional[Sequence[str]] = None) -> Dict[str, Any]:
    packed = distro(idea, platforms=platforms)
    items = []
    for row in packed["drafts"]:
        items.append(queue_add(idea, row["platform"], draft=row["draft"], db_path=db_path))
    packed["queued"] = items
    return packed


def _read_cli_input(path: Optional[str], text: Optional[str]) -> str:
    if text is not None:
        return text
    if path and path != "-":
        raw = Path(path).read_bytes()
        if len(raw) > 1_000_000:
            raise ValueError("input exceeds 1 MiB")
        return raw.decode("utf-8", errors="replace")
    data = sys.stdin.read(1_000_001)
    if len(data) > 1_000_000:
        raise ValueError("input exceeds 1 MiB")
    return data


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog="social_ops")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("radar", "distro", "queue", "desk", "cuan", "proof",
                 "audit", "plan", "short-video"):
        p = sub.add_parser(name)
        p.add_argument("input", nargs="?", default="-")
        p.add_argument("--text")
        p.add_argument("--json", action="store_true")
        p.add_argument("--db")
        p.add_argument("--platform", default="")
        p.add_argument("--platforms", default="")
        p.add_argument("--project", default="")
        p.add_argument("--days", type=int, default=30)
        p.add_argument("--due", default="")
        p.add_argument("--media", default="")
        p.add_argument("--account", default="")
        p.add_argument("--source", default="")
        p.add_argument("--force", action="store_true")
        p.add_argument("--keywords", default="")
        p.add_argument("--bar", type=float, default=RADAR_BAR)
        p.add_argument("--aspect", default="9:16", choices=("9:16", "1:1", "16:9"))
        p.add_argument("--caption", default="")
        p.add_argument("--alt-text", default="")
        p.add_argument("--title", default="")
        p.add_argument("--enqueue", action="store_true")
        p.add_argument("--action", default="list")
        p.add_argument("--id", default="")
        p.add_argument("--status", default="")
        p.add_argument("--channel", default="email")
        p.add_argument("--intent", default="unknown")
        p.add_argument("--name", default="")
        p.add_argument("--client", default="")
        p.add_argument("--metrics", default="")
    args = ap.parse_args(argv)
    db = Path(args.db) if args.db else None
    try:
        raw = ""
        if args.cmd in ("radar", "distro", "desk", "proof", "audit", "plan",
                        "short-video") or (
                args.cmd == "queue" and args.action == "add") or (
                args.cmd == "cuan" and args.action == "add"):
            raw = _read_cli_input(args.input, args.text)
        if args.cmd == "radar":
            kws = [k.strip() for k in args.keywords.split(",") if k.strip()]
            result: Any = (radar_sele(" ".join(kws) or raw, db_path=db,
                                      force=args.force,
                                      project_dir=args.project or None)
                           if args.source == "sele"
                           else radar(parse_signal_rows(raw), bar=args.bar,
                                      keywords=kws))
        elif args.cmd == "distro":
            plats = [p.strip() for p in args.platforms.split(",") if p.strip()] or None
            if plats is None and args.project:
                plats = load_targets(args.project)
            result = (distro_enqueue(raw, db_path=db, platforms=plats) if args.enqueue
                      else distro(raw, platforms=plats))
        elif args.cmd == "queue":
            if args.action == "add":
                if not args.platform:
                    raise ValueError("--platform required for queue add")
                result = queue_add(raw, args.platform, due_at=parse_due(args.due),
                                   media_path=args.media, account=args.account,
                                   db_path=db)
            elif args.action == "due":
                result = queue_list(due_only=True, db_path=db)
            elif args.action == "approve":
                result = queue_approve(args.id, db_path=db)
            elif args.action == "edit":
                result = queue_edit(
                    args.id,
                    draft=raw if args.text is not None else None,
                    media_path=args.media or None,
                    account=args.account or None,
                    due_at=parse_due(args.due) if args.due else ...,
                    db_path=db)
            elif args.action == "set":
                result = queue_set_status(args.id, args.status, db_path=db)
            else:
                result = queue_list(status=args.status or None, db_path=db)
        elif args.cmd in ("audit", "plan", "short-video"):
            plats = [p.strip() for p in args.platforms.split(",") if p.strip()] or None
            if args.cmd == "audit":
                result = audit_profile(raw, platforms=plats,
                                       project_dir=args.project or None)
            elif args.cmd == "plan":
                result = content_plan(raw, days=args.days, platforms=plats,
                                      project_dir=args.project or None)
            else:
                result = short_video_brief(raw, platforms=plats,
                                           project_dir=args.project or None)
        elif args.cmd == "desk":
            result = desk_pack(raw, aspect=args.aspect, caption=args.caption,
                               alt_text=args.alt_text, title=args.title)
        elif args.cmd == "cuan":
            if args.action == "add":
                result = cuan_add(args.name or raw, args.channel, intent=args.intent,
                                  notes=raw, db_path=db)
            elif args.action == "draft":
                result = cuan_draft(args.id, db_path=db)
            elif args.action == "advance":
                result = cuan_advance(args.id, db_path=db)
            elif args.action == "close":
                result = cuan_close(args.id, status=args.status or "closed", db_path=db)
            elif args.action == "due":
                result = cuan_due(db_path=db)
            else:
                result = cuan_list(db_path=db)
        else:
            metrics = json.loads(args.metrics) if args.metrics else {}
            if metrics and not isinstance(metrics, dict):
                raise ValueError("--metrics must be a JSON object")
            result = proof_draft(raw, metrics=metrics, client=args.client)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
