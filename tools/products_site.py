#!/usr/bin/env python3
"""Parse product ideas from engineering-blog drops, keep an append-only
store, and render a standalone static site. Samarth writes the code;
these pages are specs."""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Calcutta")
ROOT = Path(__file__).resolve().parents[1]
STORE = ROOT / "sources" / "products.json"
DEFAULT_ISSUES = Path("/workspace/learning/issues")

# Forbidden destinations: this site must not link to the other reading sites.
FORBIDDEN_HOSTS = (
    "samarthsrao.github.io/eng-reading",
    "samarthsrao.github.io/x-bookmarks",
    "samarthsrao.github.io/databases",
    "samarthsrao.github.io/distributed-systems",
    "samarthsrao.github.io/infra",
)

CSS = """body{font-family:Georgia,serif;max-width:42em;margin:auto;padding:0 .7em 2.5em;line-height:1.55;color:#111}
a{color:#000}h1{font-size:1.65em;margin:.8em 0 .25em}h2{font-size:1.2em;border-bottom:1px solid #999;margin:1.4em 0 .5em;padding-bottom:.15em}
h3{font-size:1.05em;margin:1.1em 0 .3em}nav{margin:.15em 0 .7em}small,.note{color:#555}
.card{padding:.7em 0;border-bottom:1px solid #ddd}.card .t{font-weight:700}
.meta{color:#555;font-size:.95em;margin:.15em 0 .25em}.pitch{margin:.2em 0}
.tag{display:inline-block;border:1px solid #888;padding:0 .4em;margin:0 .25em .2em 0;font-size:.85em;white-space:nowrap}
.bar ok,.bar .ok{}.miss{color:#555}ul.bar{padding-left:1.2em}li{margin:.28em 0}
.pager{margin:1em 0;line-height:1.9}code{font-family:ui-monospace,Menlo,Consolas,monospace;font-size:.9em}
.footer{margin-top:2em;color:#555;font-size:.95em}""".replace("\n", "")

# Field aliases on the drop pages, in preference order.
FIELD_MAP = {
    "who": ["Who it's for", "Users and pain"],
    "problem": [
        "The problem",
        "Users and pain",
        "What it replaces",
        "What it replaces or improves",
        "Gap",
    ],
    "why_now": ["Why people want this", "Demand", "Gap"],
    "technical_core": ["Technical core", "Mentor-style core", "How it's built"],
    "measured_by": ["Measured by"],
    "mvp": [
        "MVP",
        "1-week MVP",
        "MVP (1 week)",
        "MVP (1–2 weeks)",
        "MVP (2 weeks)",
        "MVP (2–3 weeks)",
    ],
    "demo": ["Demo", "Demo (30 s)", "Demo video", "What you see", "What you see/do"],
    "pricing": ["Pricing idea", "Pricing", "Money / growth", "Money"],
    "launch": [
        "First 100 users come from",
        "First 100 users",
        "Launch plan",
        "Day-by-day to first users",
    ],
    "ship": ["Ship"],
    "platform": ["Platform"],
    "replaces": ["What it replaces", "What it replaces or improves"],
    "what_you_see": ["What you see", "What you see/do"],
    "mentor_core": ["Mentor-style core"],
    "source": ["Source"],
    "competitors": ["Competitors"],
    "perf_trust": ["Perf or trust budget"],
    "landing": ["Landing page", "Landing-page pitch", "Landing pitch", "Landing page pitch"],
    "type_line": ["Type"],
    "domain_line": ["Domain"],
    "inspired_by": ["Inspired by"],
}

PRODUCT_HEAD = re.compile(
    r"^\*\*([^*]+)\*\*(?P<ann>.*?)\s+[—–-]\s+(?P<rest>.*)$"
)
FIELD_HEAD = re.compile(r"^- \*\*([^*]+):\*\*\s*(.*)$")
MD_LINK = re.compile(r"\[([^\]]+)\]\((https?://[^)\s]+)\)")
BARE_URL = re.compile(r"(https?://[^\s)<>\]\"']+)")
DOMAIN_SPLIT = re.compile(
    r"^(?P<domain>[^—–-]+?)\s*[—–-]\s*(?:grows from:\s*)?(?P<rest>.*)$",
    re.I,
)


def now_ist_label() -> str:
    return datetime.now(IST).strftime("%d %b %Y %I:%M %p IST").replace(" 0", " ")


def today_iso() -> str:
    return datetime.now(IST).strftime("%Y-%m-%d")


def slugify(name: str) -> str:
    s = name.lower().strip()
    s = re.sub(r"[^a-z0-9]+", "-", s)
    return s.strip("-") or "product"


def drop_id_from_path(path: Path) -> str:
    return path.stem  # 2026-10-13 or 2026-10-13-2042


def date_from_drop(drop: str) -> str:
    m = re.match(r"(\d{4}-\d{2}-\d{2})", drop or "")
    return m.group(1) if m else ""


def first_field(raw: dict, keys: list[str]) -> str:
    for k in keys:
        v = (raw.get(k) or "").strip()
        if v:
            return v
    return ""


def infer_type_from_text(line: str) -> str:
    if not line:
        return ""
    m = re.search(r"\bType\s*[: ]\s*([AB])\b", line, re.I)
    if m:
        return m.group(1).upper()
    # Lone "A" or "B" at the start of a Type field (never ignore-case:
    # a pitch like "a CI check..." must not become Type A).
    m = re.match(r"^\s*([AB])\b", line.strip())
    if m:
        return m.group(1)
    low = line.lower()
    if "dev tool" in low or "developer tool" in low:
        return "A"
    if "consumer" in low or "photsy" in low:
        return "B"
    return ""


def parse_type(name_rest: str, raw: dict, annotation: str = "") -> str:
    for line in (first_field(raw, FIELD_MAP["type_line"]), name_rest, annotation):
        got = infer_type_from_text(line)
        if got:
            return got
    return ""


_CANON_DOMAINS = {
    "slms": "SLMs",
    "rl": "Reinforcement Learning",
    "reinforcement learning": "Reinforcement Learning",
    "napkin math": "Napkin Math",
    "distributed systems": "Distributed Systems",
    "operating systems": "Operating Systems",
    "data structures": "Data Structures",
    "doom emacs": "Doom Emacs",
    "postgresql": "PostgreSQL",
    "mysql": "MySQL",
    "javascript": "JavaScript",
}


def split_domain_line(line: str) -> tuple[str, str]:
    """Pull 'Domain' and an optional 'grows from' rest out of a Domain field."""
    line = (line or "").strip()
    if not line:
        return "", ""
    m = DOMAIN_SPLIT.match(line)
    if m:
        return m.group("domain").strip(), m.group("rest").strip()
    m = re.match(
        r"^(?P<domain>.+?)\s*[\(—–-]\s*(?:grows from:?\s*)?(?P<rest>.*)$",
        line,
        re.I,
    )
    if m:
        domain = m.group("domain").strip()
        rest = m.group("rest").strip().rstrip(")")
        # If this ate a short qualifier like "(accessibility)", keep it on the domain
        # when it is not a grows-from clause.
        if re.search(r"grows from|today's|article|paper|productises", line, re.I):
            return domain, rest
    return line, ""


def canonical_domain(domain: str) -> str:
    """Display/group name. Does not rewrite the store."""
    if not domain:
        return "Unspecified"
    domain, _ = split_domain_line(domain)
    domain = re.sub(r"\s+", " ", domain).strip()
    key = domain.lower()
    if key in _CANON_DOMAINS:
        return _CANON_DOMAINS[key]
    # Title-case ordinary single-word domains (frontend, go, ...)
    if domain.islower() or domain.istitle():
        return domain[:1].upper() + domain[1:]
    return domain


def parse_domain(raw: dict) -> tuple[str, str]:
    line = first_field(raw, FIELD_MAP["domain_line"])
    if not line:
        return "", ""
    domain, rest = split_domain_line(line)
    return canonical_domain(domain) if domain else "", rest


def parse_drop(path: Path) -> list[dict]:
    text = path.read_text(encoding="utf-8", errors="replace")
    m = re.search(r"^## Product ideas\s*$", text, re.M)
    if not m:
        return []
    nxt = re.search(r"^## [^#].*$", text[m.end() :], re.M)
    end = m.end() + nxt.start() if nxt else len(text)
    sec = text[m.start() : end]
    drop = drop_id_from_path(path)
    date = date_from_drop(drop)
    products: list[dict] = []
    current: dict | None = None
    field_key: str | None = None
    buf: list[str] = []

    def flush_field():
        nonlocal field_key, buf, current
        if current is not None and field_key is not None:
            val = "\n".join(buf).strip()
            if val:
                # Keep first write of a repeated key; append if both have content.
                prev = current["raw"].get(field_key)
                current["raw"][field_key] = (prev + "\n" + val).strip() if prev else val
        field_key, buf = None, []

    def flush_product():
        nonlocal current
        flush_field()
        if current is not None and current.get("name"):
            products.append(normalize(current, drop, date))
        current = None

    for line in sec.splitlines():
        if line.startswith("## "):
            continue
        hm = PRODUCT_HEAD.match(line)
        if hm:
            flush_product()
            current = {
                "name": hm.group(1).strip(),
                "rest": (hm.group("rest") or "").strip(),
                "annotation": (hm.group("ann") or "").strip(),
                "raw": {},
            }
            field_key, buf = None, []
            continue
        if current is None:
            continue
        fm = FIELD_HEAD.match(line)
        if fm:
            flush_field()
            field_key = fm.group(1).strip()
            buf = [fm.group(2)]
            continue
        if field_key is not None:
            buf.append(line)
    flush_product()
    return products


def normalize(parsed: dict, drop: str, date: str) -> dict:
    raw = parsed["raw"]
    rest = parsed.get("rest") or ""
    typ = parse_type(rest, raw, parsed.get("annotation") or "")
    pitch = rest
    if typ and re.match(r"^Type\s*[AB]\b", rest, re.I):
        pitch = first_field(raw, FIELD_MAP["landing"]) or ""
    elif rest.lower().startswith("type "):
        pitch = first_field(raw, FIELD_MAP["landing"]) or rest
    domain, grows_from = parse_domain(raw)
    rec = {
        "slug": slugify(parsed["name"]),
        "name": parsed["name"],
        "pitch": pitch.strip(),
        "date": date,
        "drop": drop,
        "domain": domain,
        "type": typ,
        "status": "idea",
        "who": first_field(raw, FIELD_MAP["who"]),
        "problem": first_field(raw, FIELD_MAP["problem"]),
        "why_now": first_field(raw, FIELD_MAP["why_now"]),
        "technical_core": first_field(raw, FIELD_MAP["technical_core"]),
        "measured_by": first_field(raw, FIELD_MAP["measured_by"]),
        "mvp": first_field(raw, FIELD_MAP["mvp"]),
        "demo": first_field(raw, FIELD_MAP["demo"]),
        "pricing": first_field(raw, FIELD_MAP["pricing"]),
        "launch": first_field(raw, FIELD_MAP["launch"]),
        "ship": first_field(raw, FIELD_MAP["ship"]),
        "platform": first_field(raw, FIELD_MAP["platform"]),
        "replaces": first_field(raw, FIELD_MAP["replaces"]),
        "what_you_see": first_field(raw, FIELD_MAP["what_you_see"]),
        "mentor_core": first_field(raw, FIELD_MAP["mentor_core"]),
        "source": first_field(raw, FIELD_MAP["source"]),
        "grows_from": grows_from,
        "competitors": first_field(raw, FIELD_MAP["competitors"]),
        "perf_trust": first_field(raw, FIELD_MAP["perf_trust"]),
        "landing": first_field(raw, FIELD_MAP["landing"]),
        "inspired_by": first_field(raw, FIELD_MAP["inspired_by"]),
        "raw": raw,
    }
    if not rec["pitch"]:
        rec["pitch"] = (
            rec["landing"]
            or rec["what_you_see"]
            or rec["technical_core"]
            or rec["problem"]
            or rec["who"]
        )
    return rec


def load_store() -> dict:
    if STORE.exists():
        return json.loads(STORE.read_text(encoding="utf-8"))
    return {"schema": 1, "updated": "", "products": []}


def save_store(store: dict) -> None:
    store["schema"] = 1
    store["updated"] = now_ist_label()
    STORE.parent.mkdir(parents=True, exist_ok=True)
    tmp = STORE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(store, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(STORE)


def existing_slugs(store: dict) -> dict[str, dict]:
    return {p["slug"]: p for p in store.get("products", [])}


def unique_slug(name: str, used: set[str]) -> str:
    base = slugify(name)
    slug = base
    n = 2
    while slug in used:
        slug = f"{base}-{n}"
        n += 1
    return slug


def ingest_products(store: dict, recs: list[dict]) -> tuple[int, int]:
    """Append new products. Dedupe on slug (same name / same slug is skipped).
    Never rewrite an existing entry."""
    used = {p["slug"] for p in store.get("products", [])}
    by_name = {p["name"].strip().lower(): p for p in store.get("products", [])}
    added = 0
    skipped = 0
    for rec in recs:
        key = rec["name"].strip().lower()
        if key in by_name or rec["slug"] in used:
            skipped += 1
            continue
        rec = dict(rec)
        rec["slug"] = unique_slug(rec["name"], used)
        used.add(rec["slug"])
        by_name[key] = rec
        store.setdefault("products", []).append(rec)
        added += 1
    return added, skipped


def ingest_file(store: dict, path: Path) -> tuple[int, int, int]:
    recs = parse_drop(path)
    added, skipped = ingest_products(store, recs)
    return len(recs), added, skipped


def iter_issue_files(issues_dir: Path) -> list[Path]:
    files = []
    for p in sorted(issues_dir.glob("*.md")):
        if p.name.endswith(".chat.md") or p.name.endswith(".sample.md") or "sample" in p.stem:
            continue
        files.append(p)
    return files


# ----- rendering -----

def forbidden_url(url: str) -> bool:
    u = url.lower()
    return any(h in u for h in FORBIDDEN_HOSTS)


def extract_urls(text: str) -> list[tuple[str, str]]:
    if not text:
        return []
    seen = set()
    out = []
    for label, url in MD_LINK.findall(text):
        if forbidden_url(url) or url in seen:
            continue
        seen.add(url)
        out.append((label.strip() or url, url))
    for url in BARE_URL.findall(text):
        url = url.rstrip(").,;]")
        if forbidden_url(url) or url in seen:
            continue
        seen.add(url)
        out.append((url, url))
    return out


def rich(text: str) -> str:
    """Escape text, then turn markdown links and bare URLs into anchors."""
    if not text:
        return ""
    parts = []
    last = 0
    for m in MD_LINK.finditer(text):
        parts.append(html.escape(text[last:m.start()]))
        label, url = m.group(1), m.group(2)
        if forbidden_url(url):
            parts.append(html.escape(m.group(0)))
        else:
            parts.append(
                f'<a href="{html.escape(url, quote=True)}">{html.escape(label)}</a>'
            )
        last = m.end()
    tail = text[last:]
    # bare URLs in the remainder
    last2 = 0
    acc = []
    for m in BARE_URL.finditer(tail):
        acc.append(html.escape(tail[last2:m.start()]))
        url = m.group(1).rstrip(").,;]")
        extra = m.group(1)[len(url):]
        if forbidden_url(url):
            acc.append(html.escape(m.group(1)))
        else:
            acc.append(f'<a href="{html.escape(url, quote=True)}">{html.escape(url)}</a>')
            acc.append(html.escape(extra))
        last2 = m.end()
    acc.append(html.escape(tail[last2:]))
    parts.append("".join(acc))
    return "".join(parts).replace("\n", "<br>\n")


def page(title: str, body: str, updated: str) -> str:
    nav = (
        '<nav><a href="index.html">Products</a> · '
        '<a href="catalogue.html">Catalogue</a> · '
        '<a href="bar.html">The bar</a> · '
        '<a href="domains.html">Domains</a> · '
        '<a href="type-a.html">Type A</a> · '
        '<a href="type-b.html">Type B</a></nav>'
    )
    return (
        "<!DOCTYPE html><html lang=\"en\"><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
        f"<title>{html.escape(title)}</title><style>{CSS}</style></head><body>"
        f"{nav}<h1>{html.escape(title)}</h1>"
        f"<p class=\"note\">Updated {html.escape(updated)}</p>"
        f"{body}"
        "<p class=\"footer\">A persistent catalogue of product ideas. "
        "Each one is a spec to build, not a shipped app, until its status says otherwise. "
        "Nothing here is a copy of someone else's product.</p>"
        "</body></html>\n"
    )


def type_label(t: str) -> str:
    if t == "A":
        return "Type A · dev tool"
    if t == "B":
        return "Type B · consumer web app"
    return "Unspecified type"


def status_label(s: str) -> str:
    return {"idea": "Idea", "building": "Building", "shipped": "Shipped"}.get(s, s or "Idea")


def tags(p: dict) -> str:
    bits = [
        f'<span class="tag">{html.escape(status_label(p.get("status") or "idea"))}</span>'
    ]
    if p.get("type"):
        bits.append(f'<span class="tag">{html.escape(type_label(p["type"]))}</span>')
    domain = canonical_domain(p.get("domain") or "") if p.get("domain") else ""
    if domain and domain != "Unspecified":
        bits.append(
            f'<span class="tag"><a href="domain-{html.escape(slugify(domain))}.html">'
            f'{html.escape(domain)}</a></span>'
        )
    if p.get("date"):
        bits.append(f'<span class="tag">{html.escape(p["date"])}</span>')
    return "".join(bits)


def card(p: dict) -> str:
    pitch = html.escape((p.get("pitch") or "")[:280])
    return (
        f'<div class="card"><a class="t" href="p-{html.escape(p["slug"])}.html">'
        f'{html.escape(p["name"])}</a>'
        f'<div class="meta">{tags(p)}</div>'
        f'<p class="pitch">{pitch}</p></div>'
    )


def pager(prefix: str, page_i: int, pages: int) -> str:
    if pages <= 1:
        return ""
    links = []
    for i in range(1, pages + 1):
        href = f"{prefix}.html" if i == 1 else f"{prefix}-{i}.html"
        if i == page_i:
            links.append(f"<b>{i}</b>")
        else:
            links.append(f'<a href="{href}">{i}</a>')
    nav = []
    if page_i > 1:
        prev = f"{prefix}.html" if page_i == 2 else f"{prefix}-{page_i - 1}.html"
        nav.append(f'<a href="{prev}">← Previous</a>')
    if page_i < pages:
        nxt = f"{prefix}-{page_i + 1}.html"
        nav.append(f'<a href="{nxt}">Next →</a>')
    extra = " · ".join(nav)
    return f'<p class="pager">Pages: {" · ".join(links)}' + (f" &nbsp; {extra}" if extra else "") + "</p>"


def chunk(items: list, n: int) -> list[list]:
    return [items[i : i + n] for i in range(0, len(items), n)] or [[]]


def bar_check(p: dict) -> list[tuple[bool, str, str]]:
    """Checklist against the Jellykit / Fanout bar. Render-time only."""
    pitch = (p.get("pitch") or p.get("landing") or "").strip()
    problem = (p.get("problem") or p.get("who") or "").strip()
    demo = (p.get("demo") or p.get("what_you_see") or p.get("ship") or "").strip()
    pricing = (p.get("pricing") or "").strip()
    tech = (p.get("technical_core") or p.get("mentor_core") or "").strip()
    measured = (p.get("measured_by") or "").strip()
    launch = (p.get("launch") or p.get("ship") or "").strip()
    trust = (p.get("perf_trust") or "").strip()
    checks = []
    checks.append((
        bool(pitch and problem),
        "Sharp single problem",
        "Has a one-line pitch and a who/problem line." if (pitch and problem)
        else "Needs a clearer one-sentence problem and who it is for.",
    ))
    checks.append((
        bool(pitch),
        "Landing pitch",
        "There is a headline a landing page could use." if pitch
        else "Add a plain-language headline.",
    ))
    checks.append((
        bool(demo),
        "Demo or install",
        "There is a demo, a 'what you see' moment, or a ship path." if demo
        else "Add a 30–45s demo or a first-run install, like dropping a file or a single command.",
    ))
    checks.append((
        bool(pricing),
        "Pricing on the page",
        "A pricing idea is written down." if pricing
        else "Say whether it is free, open source, one-time, or a subscription, and name a number.",
    ))
    checks.append((
        bool(tech and measured),
        "Technical depth with a number",
        "Has a mechanism and a number someone can check." if (tech and measured)
        else "Add the core mechanism and a measurable verification (latency, size, accuracy, lost-work).",
    ))
    checks.append((
        bool(launch),
        "Specific launch path",
        "Names a channel or a ship step." if launch
        else "Name a concrete channel (Show HN, a subreddit, a demo post), not 'social media'.",
    ))
    # Trust is a plus, not required for a passing bar, but shown.
    checks.append((
        bool(trust or (tech and measured)),
        "Trust, limits, or a budget (bonus)",
        "Has a perf/trust budget or a checkable number." if (trust or measured)
        else "Say what happens to the user's data, and what the tool will not do.",
    ))
    return checks


def related_reading(p: dict) -> list[tuple[str, str]]:
    blobs = [
        p.get("grows_from") or "",
        p.get("source") or "",
        p.get("why_now") or "",
        p.get("competitors") or "",
        p.get("inspired_by") or "",
    ]
    # also raw demand etc
    raw = p.get("raw") or {}
    for k in ("Demand", "Why people want this", "Competitors", "Source", "Inspired by"):
        blobs.append(raw.get(k) or "")
    seen = set()
    out = []
    for b in blobs:
        for label, url in extract_urls(b):
            if url in seen:
                continue
            seen.add(url)
            out.append((label, url))
    return out


def render_product(p: dict, updated: str) -> str:
    checks = bar_check(p)
    passed = sum(1 for ok, _, _ in checks if ok)
    bar_l = "<ul class=\"bar\">"
    for ok, title, note in checks:
        mark = "yes" if ok else "not yet"
        bar_l += (
            f"<li><b>{html.escape(title)}</b> — {mark}. {rich(note)}</li>"
        )
    bar_l += "</ul>"
    reading = related_reading(p)
    read_h = ""
    if reading:
        read_h = "<ul>" + "".join(
            f'<li><a href="{html.escape(u, quote=True)}">{html.escape(lab)}</a></li>'
            for lab, u in reading
        ) + "</ul>"
    else:
        read_h = "<p class=\"note\">No source link was recorded for this idea.</p>"

    def sec(title: str, val: str) -> str:
        if not (val or "").strip():
            return f"<h2>{html.escape(title)}</h2><p class=\"note\">Not recorded in the original drop.</p>"
        return f"<h2>{html.escape(title)}</h2><p>{rich(val)}</p>"

    body = (
        f'<p class="meta">{tags(p)}'
        f' · from drop {html.escape(p.get("drop") or p.get("date") or "")}</p>'
        f'<p class="pitch"><b>{rich(p.get("pitch") or "")}</b></p>'
        + sec("The problem", p.get("problem") or "")
        + sec("Who it's for", p.get("who") or "")
        + sec("Why now", p.get("why_now") or "")
        + sec("Core technical challenge", p.get("technical_core") or p.get("mentor_core") or "")
        + (sec("Mentor-style core", p.get("mentor_core") or "") if p.get("mentor_core") and p.get("technical_core") and p.get("mentor_core") != p.get("technical_core") else "")
        + sec("MVP scope", p.get("mvp") or "")
        + sec("Demo", p.get("demo") or p.get("what_you_see") or "")
        + sec("Pricing idea", p.get("pricing") or "")
        + sec("Launch plan", " ".join(x for x in (p.get("launch"), p.get("ship")) if x) or "")
        + sec("Benchmark or verification", p.get("measured_by") or "")
        + (sec("Perf or trust budget", p.get("perf_trust") or "") if p.get("perf_trust") else "")
        + (sec("What it replaces", p.get("replaces") or "") if p.get("replaces") else "")
        + (sec("Platform", p.get("platform") or "") if p.get("platform") else "")
        + f"<h2>Bar check</h2><p>Meets <b>{passed} of {len(checks)}</b> lines of the "
        f'<a href="bar.html">Jellykit / Fanout bar</a>. This is a rubric on the written spec, '
        f"not a review of a shipped product.</p>{bar_l}"
        + "<h2>Related reading</h2>" + read_h
    )
    return page(p["name"], body, updated)


def write(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8")
    if "<script" in text.lower() or re.search(r"<img\b", text, re.I):
        raise SystemExit(f"refusing to write {path}: contains <script or <img")
    if path.stat().st_size > 250_000:
        raise SystemExit(f"refusing to write {path}: {path.stat().st_size} bytes > 250 KB")


def newest_first(products: list[dict]) -> list[dict]:
    return sorted(
        products,
        key=lambda p: (p.get("date") or "", p.get("drop") or "", p.get("slug") or ""),
        reverse=True,
    )


def render_list_pages(
    out: Path,
    prefix: str,
    title: str,
    intro: str,
    items: list[dict],
    updated: str,
    per: int = 40,
) -> int:
    items = newest_first(items)
    groups = chunk(items, per)
    pages = len(groups)
    for i, group in enumerate(groups, 1):
        name = f"{prefix}.html" if i == 1 else f"{prefix}-{i}.html"
        body = f"<p>{intro}</p>" if i == 1 else f"<p class=\"note\">Continued. {intro}</p>"
        body += f"<p class=\"note\">{len(items)} product{'s' if len(items) != 1 else ''} in this list.</p>"
        body += pager(prefix, i, pages)
        body += "".join(card(p) for p in group)
        body += pager(prefix, i, pages)
        write(out / name, page(title if i == 1 else f"{title} · page {i}", body, updated))
    return pages


def render_site(store: dict, out: Path) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    # Clear previous generated html in out (not sources/, not tools/, not .git)
    for p in out.glob("*.html"):
        p.unlink()
    (out / ".nojekyll").write_text("", encoding="utf-8")
    products = list(store.get("products") or [])
    updated = store.get("updated") or now_ist_label()
    n = len(products)
    by_status = {}
    by_type = {}
    by_domain = {}
    for p in products:
        by_status.setdefault(p.get("status") or "idea", []).append(p)
        t = p.get("type") or "unspecified"
        by_type.setdefault(t, []).append(p)
        d = canonical_domain(p.get("domain") or "")
        by_domain.setdefault(d, []).append(p)

    # index
    intro = (
        f"A persistent, append-only catalogue of <b>{n}</b> product ideas to build. "
        f"Each idea is a spec: the problem, who it is for, the technical core, an MVP, "
        f"a demo, a pricing idea, a launch plan, and a number you can verify. "
        f"The quality bar is the finish of "
        f'<a href="https://jellykit.site/">Jellykit</a> and '
        f'<a href="https://fanout.sh/">Fanout</a> — a sharp single problem, a polished '
        f"landing pitch, an immediate demo or install, pricing on the page, and real technical depth. "
        f'Read <a href="bar.html">the bar</a> before starting one. '
        f"Status starts as idea; it changes to building or shipped when the work does."
    )
    counts = (
        f'<p class="note">{n} products'
        f' · {len(by_status.get("idea") or [])} ideas'
        f' · {len(by_status.get("building") or [])} building'
        f' · {len(by_status.get("shipped") or [])} shipped'
        f' · {len(by_type.get("A") or [])} Type A'
        f' · {len(by_type.get("B") or [])} Type B'
        f' · {len(by_domain)} domains.</p>'
    )
    items = newest_first(products)
    groups = chunk(items, 40)
    pages = len(groups)
    for i, group in enumerate(groups, 1):
        title = "Products" if i == 1 else f"Products · page {i}"
        body = (f"<p>{intro}</p>{counts}" if i == 1 else f"<p class=\"note\">Continued from page 1. {n} products in all.</p>")
        body += pager("index", i, pages)
        body += "".join(card(p) for p in group)
        body += pager("index", i, pages)
        write(out / ("index.html" if i == 1 else f"index-{i}.html"), page(title, body, updated))

    # catalogue: compact, all names
    cat = [
        "<p>Every product ever recorded, newest first. This list is append-only; nothing is deleted.</p>",
        "<ul>",
    ]
    for p in items:
        typ = f' · Type {html.escape(p["type"])}' if p.get("type") else ""
        dname = canonical_domain(p.get("domain") or "") if p.get("domain") else ""
        dom = f' · {html.escape(dname)}' if dname and dname != "Unspecified" else ""
        cat.append(
            f'<li><a href="p-{html.escape(p["slug"])}.html">{html.escape(p["name"])}</a>'
            f'<small> · {html.escape(p.get("date") or "")}{dom}{typ} · {html.escape(status_label(p.get("status") or "idea"))}</small></li>'
        )
    cat.append("</ul>")
    write(out / "catalogue.html", page("Catalogue", "".join(cat), updated))

    # bar page: render markdown lightly (headings, lists, links, paragraphs)
    bar_md = (ROOT / "sources" / "product-bar.md").read_text(encoding="utf-8")
    write(out / "bar.html", page("The product bar", render_simple_md(bar_md), updated))

    # domains index + pages
    ditems = sorted(by_domain.items(), key=lambda kv: (-len(kv[1]), kv[0].lower()))
    dbody = "<p>Products grouped by the domain they grew from.</p><ul>"
    for name, plist in ditems:
        slug = slugify(name)
        dbody += (
            f'<li><a href="domain-{html.escape(slug)}.html">{html.escape(name)}</a>'
            f" — {len(plist)}</li>"
        )
        render_list_pages(
            out,
            f"domain-{slug}",
            name,
            f"Product ideas in {html.escape(name)}.",
            plist,
            updated,
        )
    dbody += "</ul>"
    write(out / "domains.html", page("Domains", dbody, updated))

    render_list_pages(
        out, "type-a", "Type A · dev tools",
        "Dev-tool ideas in the sense of a sharp CLI, library, sidecar or engine an engineer would install or read the code of.",
        by_type.get("A") or [], updated,
    )
    render_list_pages(
        out, "type-b", "Type B · consumer web apps",
        "Consumer-facing web app ideas: one everyday problem, a landing pitch, a demo, a pricing idea.",
        by_type.get("B") or [], updated,
    )
    for st, label, intro in (
        ("idea", "Ideas", "Specs that have not been started yet."),
        ("building", "Building", "Products currently being built."),
        ("shipped", "Shipped", "Products that have shipped."),
    ):
        render_list_pages(out, f"status-{st}", label, intro, by_status.get(st) or [], updated)

    for p in products:
        write(out / f"p-{p['slug']}.html", render_product(p, updated))

    # README for the published repo (short, no links to the other sites)
    readme = (
        "# Products\n\n"
        "A persistent catalogue of product ideas to build, published at "
        "https://samarthsrao.github.io/products/\n\n"
        "The store is append-only in `sources/products.json`. "
        "Rebuild with `python3 tools/products_site.py build`. "
        "Ingest a drop with `bash tools/publish_products.sh path/to/drop.md`.\n"
    )
    (out / "README.md").write_text(readme, encoding="utf-8") if out == ROOT else None
    if out == ROOT:
        (out / "README.md").write_text(readme, encoding="utf-8")

    return {
        "products": n,
        "html_pages": len(list(out.glob("*.html"))),
        "domains": len(by_domain),
        "type_a": len(by_type.get("A") or []),
        "type_b": len(by_type.get("B") or []),
        "ideas": len(by_status.get("idea") or []),
        "building": len(by_status.get("building") or []),
        "shipped": len(by_status.get("shipped") or []),
        "index_pages": pages,
    }


def render_simple_md(md: str) -> str:
    """Small markdown subset to HTML. No raw HTML passthrough."""
    lines = md.splitlines()
    out = []
    in_list = False
    para: list[str] = []

    def flush_para():
        nonlocal para
        if para:
            out.append("<p>" + rich(" ".join(para)) + "</p>")
            para = []

    def flush_list():
        nonlocal in_list
        if in_list:
            out.append("</ul>")
            in_list = False

    for line in lines:
        if not line.strip():
            flush_para()
            flush_list()
            continue
        if line.startswith("# "):
            flush_para(); flush_list()
            # page() already prints h1 from the title, skip the md h1 or show as p
            continue
        if line.startswith("## "):
            flush_para(); flush_list()
            out.append(f"<h2>{html.escape(line[3:].strip())}</h2>")
            continue
        if line.startswith("### "):
            flush_para(); flush_list()
            out.append(f"<h3>{html.escape(line[4:].strip())}</h3>")
            continue
        if re.match(r"^\d+\.\s+", line) or line.startswith("- "):
            flush_para()
            if not in_list:
                out.append("<ul>")
                in_list = True
            item = re.sub(r"^(\d+\.\s+|- )", "", line)
            out.append(f"<li>{rich(item)}</li>")
            continue
        flush_list()
        para.append(line)
    flush_para()
    flush_list()
    return "\n".join(out)


def cmd_backfill(args) -> int:
    issues = Path(args.issues or DEFAULT_ISSUES)
    store = load_store()
    total = added = skipped = files = 0
    for path in iter_issue_files(issues):
        t, a, s = ingest_file(store, path)
        if t:
            files += 1
            total += t
            added += a
            skipped += s
    if added:
        save_store(store)
    print(f"backfill files={files} parsed={total} added={added} skipped={skipped} store={len(store['products'])}")
    return 0


def cmd_ingest(args) -> int:
    path = Path(args.drop)
    if not path.exists():
        alt = DEFAULT_ISSUES / path.name
        if alt.exists():
            path = alt
        else:
            raise SystemExit(f"drop not found: {args.drop}")
    store = load_store()
    total, added, skipped = ingest_file(store, path)
    if added:
        save_store(store)
    print(f"ingest {path} parsed={total} added={added} skipped={skipped} store={len(store['products'])}")
    return 0


def cmd_build(args) -> int:
    store = load_store()
    out = Path(args.out) if args.out else ROOT
    stats = render_site(store, out)
    print("built", stats)
    return 0


def cmd_stats(args) -> int:
    store = load_store()
    ps = store.get("products") or []
    print(json.dumps({
        "store": str(STORE),
        "updated": store.get("updated"),
        "count": len(ps),
        "unique_slugs": len({p["slug"] for p in ps}),
        "unique_names": len({p["name"] for p in ps}),
        "with_domain": sum(1 for p in ps if p.get("domain")),
        "type_a": sum(1 for p in ps if p.get("type") == "A"),
        "type_b": sum(1 for p in ps if p.get("type") == "B"),
        "with_measured": sum(1 for p in ps if p.get("measured_by")),
        "first": ps[0]["name"] if ps else None,
        "last": ps[-1]["name"] if ps else None,
    }, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Product catalogue store and site")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("backfill", help="ingest every drop under issues/")
    p.add_argument("--issues", default=str(DEFAULT_ISSUES))
    p.set_defaults(func=cmd_backfill)
    p = sub.add_parser("ingest", help="ingest one drop file, idempotent")
    p.add_argument("drop")
    p.set_defaults(func=cmd_ingest)
    p = sub.add_parser("build", help="render the static site")
    p.add_argument("--out", default="")
    p.set_defaults(func=cmd_build)
    p = sub.add_parser("stats", help="print store counts")
    p.set_defaults(func=cmd_stats)
    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
