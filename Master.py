#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Bounded public-source audit for http://s7.merlive.am.

Collects same-host URLs published in public IPTV catalogues, checks HEAD and
small ranged GET, optionally runs ffprobe, and looks for publicly advertised
multi-channel IPTV M3U catalogues. No hidden-path brute force or auth bypass.
"""
import csv
import json
import logging
import re
import shutil
import subprocess
import time
import xml.etree.ElementTree as ET
from collections import deque
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlparse, urldefrag
from urllib.request import Request, urlopen

BASE = "http://s7.merlive.am"
HOST = urlparse(BASE).hostname
TIMEOUT = 10
FFPROBE_TIMEOUT = 18
MAX_PUBLIC_PAGES = 30
MAX_STREAMS = 300
MAX_BODY = 256 * 1024
DELAY = 0.35
UA = "M3U-Node-Audit/4.0"

PUBLIC_CATALOGS = [
    "https://raw.githubusercontent.com/iptv-org/iptv/master/streams/ru.m3u",
    "https://iptv.b2og.com/list/o_all.list",
]
COMMON_PUBLIC_PLAYLIST_PATHS = [
    "/master.m3u", "/master.m3u8", "/index.m3u", "/index.m3u8",
    "/playlist.m3u", "/playlist.m3u8", "/all.m3u", "/all.m3u8",
    "/channels.m3u", "/channels.m3u8", "/iptv.m3u", "/iptv.m3u8",
    "/tv.m3u", "/tv.m3u8", "/live.m3u", "/live.m3u8",
]
OUT = Path(".")
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("merlive-audit")


def request(url, method="GET", headers=None, limit=MAX_BODY):
    h = {"User-Agent": UA, "Accept": "*/*"}
    if headers:
        h.update(headers)
    try:
        req = Request(url, headers=h, method=method)
        with urlopen(req, timeout=TIMEOUT) as r:
            body = r.read(limit) if method != "HEAD" else b""
            return {"status": r.status, "headers": dict(r.headers.items()),
                    "url": r.geturl(), "body": body, "error": None}
    except HTTPError as e:
        try:
            body = e.read(limit) if method != "HEAD" else b""
        except Exception:
            body = b""
        return {"status": e.code, "headers": dict(e.headers.items()),
                "url": e.geturl(), "body": body, "error": str(e)}
    except Exception as e:
        return {"status": None, "headers": {}, "url": url, "body": b"",
                "error": str(e)}


def same_node(url):
    try:
        p = urlparse(url)
        return p.scheme in ("http", "https") and (p.hostname or "").lower() == HOST.lower()
    except Exception:
        return False


def clean_url(url):
    return urldefrag(url.strip())[0]


def extract_node_urls(text):
    found = set()
    # Absolute and protocol-relative URLs explicitly published in source text.
    for raw in re.findall(r'''(?i)(?:https?:)?//[^\s"'<>]+''', text):
        raw = raw.rstrip("),;]")
        if raw.startswith("//"):
            raw = "http:" + raw
        if same_node(raw):
            found.add(clean_url(raw))
    # Quoted relative playlist references.
    for match in re.finditer(r'''["']([^"'<>]{1,240}\.m3u8?(?:\?[^"'<>]*)?)["']''', text, re.I):
        candidate = urljoin(BASE + "/", match.group(1))
        if same_node(candidate):
            found.add(clean_url(candidate))
    return found


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.values = set()

    def handle_starttag(self, tag, attrs):
        for key, value in attrs:
            if key.lower() in ("href", "src") and value:
                self.values.add(value.strip())


def collect_urls():
    stream_urls, advertised, sources = set(), set(), []
    for source in PUBLIC_CATALOGS:
        r = request(source)
        sources.append({"source": source, "status": r["status"],
                        "final_url": r["url"], "error": r["error"]})
        if r["body"]:
            stream_urls.update(extract_node_urls(r["body"].decode("utf-8", "replace")))

    queue = deque([(BASE + "/", 0)])
    for path in ("/robots.txt", "/sitemap.xml", "/sitemap_index.xml"):
        queue.append((urljoin(BASE, path), 0))
    for path in COMMON_PUBLIC_PLAYLIST_PATHS:
        advertised.add(urljoin(BASE, path))

    visited = set()
    while queue and len(visited) < MAX_PUBLIC_PAGES:
        url, depth = queue.popleft()
        url = clean_url(url)
        if url in visited or not same_node(url):
            continue
        visited.add(url)
        r = request(url)
        if not r["body"]:
            continue
        body = r["body"]
        text = body.decode("utf-8", "replace")
        ctype = r["headers"].get("Content-Type", "").lower()

        for link in extract_node_urls(text):
            path = urlparse(link).path.lower()
            if path.endswith((".m3u", ".m3u8")):
                advertised.add(link)

        if "html" in ctype or "<html" in text[:1200].lower():
            parser = Links()
            try:
                parser.feed(text)
            except Exception:
                pass
            for href in parser.values:
                target = clean_url(urljoin(r["url"], href))
                if not same_node(target):
                    continue
                path = urlparse(target).path.lower()
                if path.endswith((".m3u", ".m3u8")):
                    advertised.add(target)
                elif depth < 2 and len(visited) + len(queue) < MAX_PUBLIC_PAGES:
                    queue.append((target, depth + 1))

        if "xml" in ctype or "sitemap" in url.lower():
            try:
                root = ET.fromstring(body)
                for el in root.iter():
                    if el.tag.lower().endswith("loc") and el.text:
                        target = clean_url(el.text.strip())
                        if same_node(target):
                            path = urlparse(target).path.lower()
                            if path.endswith((".m3u", ".m3u8")):
                                advertised.add(target)
                            elif depth < 1:
                                queue.append((target, depth + 1))
            except Exception:
                pass

    stream_urls.update(u for u in advertised
                       if urlparse(u).path.lower().endswith((".m3u", ".m3u8")))
    return sorted(stream_urls)[:MAX_STREAMS], sorted(advertised), sources, sorted(visited)


def classify_m3u(body):
    text = body.decode("utf-8", "replace")
    if not text.lstrip("\ufeff \r\n").startswith("#EXTM3U"):
        return "NOT_M3U", 0
    extinf = len(re.findall(r"(?im)^\s*#EXTINF\s*:", text))
    if re.search(r"(?im)^\s*#EXT-X-", text):
        return "HLS_PLAYLIST_NOT_IPTV_CATALOG", extinf
    urls = len(re.findall(r"(?im)^\s*https?://\S+", text))
    if extinf >= 2 and urls >= 2:
        return "IPTV_MULTI_CHANNEL_CATALOG", extinf
    if extinf == 1:
        return "SINGLE_CHANNEL_M3U", extinf
    return "M3U_NO_CHANNEL_ENTRIES", extinf


def inspect_url(url, ffprobe):
    row = {
        "url": url, "head_status": None, "head_content_type": None,
        "get_status": None, "get_content_type": None, "get_bytes": 0,
        "ffprobe_ok": None, "ffprobe_streams": [], "ffprobe_error": None,
        "classification": "UNKNOWN", "error": None,
    }
    h = request(url, method="HEAD", limit=0)
    row["head_status"] = h["status"]
    row["head_content_type"] = h["headers"].get("Content-Type")

    # HEAD is frequently disabled; GET reads at most 32 KiB.
    g = request(url, headers={"Range": "bytes=0-32767"}, limit=32768)
    row["get_status"] = g["status"]
    row["get_content_type"] = g["headers"].get("Content-Type")
    row["get_bytes"] = len(g["body"])
    row["error"] = g["error"] or h["error"]

    if g["body"]:
        kind, count = classify_m3u(g["body"])
        row["classification"] = kind
        if kind == "IPTV_MULTI_CHANNEL_CATALOG":
            row["catalog_entries"] = count
        elif g["body"].lstrip().lower().startswith((b"<!doctype html", b"<html")):
            row["classification"] = "HTML_OR_PROTECTION_PAGE"
        elif kind == "NOT_M3U" and g["status"] and 200 <= g["status"] < 300:
            row["classification"] = "HTTP_OK_BODY_UNCLASSIFIED"
    elif g["status"] in (401, 403):
        row["classification"] = "ACCESS_DENIED_OR_PROTECTED"
    elif g["status"] == 404:
        row["classification"] = "NOT_FOUND"
    elif g["status"] is None:
        row["classification"] = "NETWORK_ERROR"
    elif 200 <= g["status"] < 300:
        row["classification"] = "HTTP_OK_EMPTY_OR_BINARY"
    else:
        row["classification"] = "HTTP_ERROR"

    if ffprobe and g["status"] and 200 <= g["status"] < 300:
        cmd = [
            ffprobe, "-v", "error", "-rw_timeout", "8000000",
            "-analyzeduration", "3000000", "-probesize", "3000000",
            "-show_entries", "stream=codec_type,codec_name,width,height,bit_rate",
            "-of", "json", url,
        ]
        try:
            p = subprocess.run(cmd, capture_output=True, text=True,
                               timeout=18, check=False)
            if p.returncode == 0:
                data = json.loads(p.stdout or "{}")
                row["ffprobe_streams"] = data.get("streams", [])
                row["ffprobe_ok"] = bool(row["ffprobe_streams"])
            else:
                row["ffprobe_ok"] = False
                row["ffprobe_error"] = (p.stderr or "")[-1000:]
        except subprocess.TimeoutExpired:
            row["ffprobe_ok"] = False
            row["ffprobe_error"] = "ffprobe timed out after 18 seconds"
        except Exception as e:
            row["ffprobe_ok"] = False
            row["ffprobe_error"] = str(e)
    time.sleep(DELAY)
    return row


def inspect_catalog_candidate(url):
    r = request(url, limit=MAX_BODY)
    kind, count = classify_m3u(r["body"]) if r["body"] else ("NO_BODY", 0)
    info = {"url": url, "status": r["status"],
            "content_type": r["headers"].get("Content-Type"),
            "classification": kind, "entries": count, "error": r["error"]}
    hit = {"url": r["url"], "body": r["body"], "entries": count} if kind == "IPTV_MULTI_CHANNEL_CATALOG" else None
    return info, hit


def main():
    start = datetime.now(timezone.utc).isoformat()
    ffprobe = shutil.which("ffprobe")
    log.info("Node: %s", BASE)
    log.info("ffprobe: %s", ffprobe or "not installed")
    streams, master_candidates, source_status, visited = collect_urls()
    log.info("Found %d publicly listed same-node URLs", len(streams))

    checks = []
    for n, url in enumerate(streams, 1):
        log.info("Stream %d/%d: %s", n, len(streams), url)
        checks.append(inspect_url(url, ffprobe))

    master_checks, master_hits = [], []
    candidates = sorted(set(master_candidates) | set(streams))
    for url in candidates:
        if not same_node(url):
            continue
        info, hit = inspect_catalog_candidate(url)
        master_checks.append(info)
        if hit:
            master_hits.append(hit)

    # Deduplicate catalogues by final URL and save original bytes unchanged.
    unique_hits = {}
    for hit in master_hits:
        unique_hits[hit["url"]] = hit
    master_hits = list(unique_hits.values())

    report = {
        "started_utc": start,
        "finished_utc": datetime.now(timezone.utc).isoformat(),
        "node": BASE,
        "ffprobe_available": bool(ffprobe),
        "public_sources": source_status,
        "pages_visited": visited,
        "stream_urls_found": len(streams),
        "stream_checks": checks,
        "master_candidate_checks": master_checks,
        "iptv_master_catalogs_found": [
            {"url": x["url"], "entries": x["entries"]} for x in master_hits
        ],
        "limitations": [
            "Checks only URLs published in the named public catalogues or exposed by public pages on this host.",
            "HEAD failure alone does not mean a stream is dead; GET and ffprobe are reported separately.",
            "No hidden-path brute force, authentication bypass, or other-host scanning.",
        ],
    }
    Path("audit_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    fields = ["url", "head_status", "head_content_type", "get_status",
              "get_content_type", "get_bytes", "ffprobe_ok", "classification",
              "error", "ffprobe_error"]
    with open("stream_checks.csv", "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(checks)

    with open("discovered_streams.m3u", "w", encoding="utf-8") as f:
        f.write("#EXTM3U\n")
        for u in streams:
            label = urlparse(u).path.rstrip("/").split("/")[-2:-1]
            name = label[0] if label else urlparse(u).netloc
            f.write(f"#EXTINF:-1,{name}\n{u}\n")

    for i, hit in enumerate(master_hits, 1):
        filename = "master_playlist.m3u" if i == 1 else f"master_playlist_{i}.m3u"
        Path(filename).write_bytes(hit["body"])

    log.info("Done: %d stream URLs checked; %d IPTV catalogues found",
             len(checks), len(master_hits))


if __name__ == "__main__":
    main()
