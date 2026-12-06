
#!/usr/bin/env python3
# ============================================================
# IPTV MASTER PLAYLIST DISCOVERY ULTRA v3.0
# Target: s7.merlive.am
#
# Goal:
# Find unified IPTV M3U catalogs, NOT individual TV channels.
#
# Output only when a valid multi-entry IPTV catalog is found.
# ============================================================

import os
import re
import json
import time
import hashlib
import logging
import urllib.request
import urllib.error
import xml.etree.ElementTree as ET

from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse
from datetime import datetime, timezone

# ------------------------------------------------------------
# CONFIGURATION
# ------------------------------------------------------------

BASE = "http://s7.merlive.am"
HOST = urlparse(BASE).netloc.lower()

TIMEOUT = 12
RETRIES = 2
DELAY = 0.25

MAX_REQUESTS = 100
MAX_RESPONSE_SIZE = 4 * 1024 * 1024
MIN_CHANNELS = 2

OUTPUT_M3U = "master_playlist.m3u"
OUTPUT_JSON = "node_discovery.json"
OUTPUT_TXT = "node_discovery.txt"

USER_AGENT = "IPTV-Master-Discovery-Ultra/3.0"

HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept": "application/vnd.apple.mpegurl, "
              "audio/x-mpegurl, application/x-mpegURL, "
              "text/plain, text/html, */*"
}

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)

request_count = 0
last_request = 0

found_catalogs = {}
visited_pages = set()


# ------------------------------------------------------------
# URL VALIDATION
# ------------------------------------------------------------

def valid_url(url):

    try:
        parsed = urlparse(url)

        return (
            parsed.scheme in ("http", "https")
            and parsed.netloc.lower() == HOST
            and not parsed.username
            and not parsed.password
        )

    except Exception:
        return False


# ------------------------------------------------------------
# SAME-HOST REDIRECT PROTECTION
# ------------------------------------------------------------

class SameHostRedirect(urllib.request.HTTPRedirectHandler):

    def redirect_request(self, req, fp, code, msg, headers, newurl):

        target = urljoin(req.full_url, newurl)

        if not valid_url(target):
            raise urllib.error.HTTPError(
                target,
                code,
                "Redirect outside configured node blocked",
                headers,
                fp
            )

        return super().redirect_request(
            req, fp, code, msg, headers, target
        )


OPENER = urllib.request.build_opener(SameHostRedirect())


# ------------------------------------------------------------
# HTTP REQUEST
# ------------------------------------------------------------

def fetch(url):

    global request_count, last_request

    if not valid_url(url):
        return None

    for attempt in range(RETRIES + 1):

        if request_count >= MAX_REQUESTS:
            return None

        wait = DELAY - (time.time() - last_request)

        if wait > 0:
            time.sleep(wait)

        request_count += 1
        last_request = time.time()

        try:

            request = urllib.request.Request(
                url,
                headers=HEADERS
            )

            with OPENER.open(request, timeout=TIMEOUT) as response:

                final_url = response.geturl()

                if not valid_url(final_url):
                    return None

                data = response.read(MAX_RESPONSE_SIZE + 1)

                if len(data) > MAX_RESPONSE_SIZE:
                    logging.warning("Response too large: %s", url)
                    return None

                return {
                    "url": final_url,
                    "status": response.status,
                    "content_type": response.headers.get(
                        "Content-Type", ""
                    ),
                    "data": data
                }

        except urllib.error.HTTPError as error:

            if error.code in (429, 500, 502, 503, 504):
                if attempt < RETRIES:
                    time.sleep(2 ** attempt)
                    continue

            logging.debug("HTTP %s: %s", error.code, url)
            return None

        except Exception as error:

            if attempt < RETRIES:
                time.sleep(2 ** attempt)
                continue

            logging.debug("Request failed: %s (%s)", url, error)

    return None


# ------------------------------------------------------------
# HTML LINK EXTRACTION
# ------------------------------------------------------------

class PageParser(HTMLParser):

    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):

        attrs = dict(attrs)

        for key in ("href", "src", "data-src"):

            value = attrs.get(key)

            if value:
                self.links.append(value)


def extract_catalog_links(text, base_url):

    results = set()

    parser = PageParser()

    try:

        parser.feed(text)

        for item in parser.links:

            url = urljoin(base_url, item)

            if valid_url(url):
                results.add(url)

    except Exception:
        pass

    patterns = [
        r'''["']([^"'<> ]+\.m3u8?(?:\?[^"'<> ]*)?)["']''',
        r'''["']([^"'<> ]+\.m3?(?:\?[^"'<> ]*)?)["']''',
    ]

    for pattern in patterns:

        for match in re.findall(pattern, text, re.I):

            url = urljoin(base_url, match)

            if valid_url(url):
                results.add(url)

    return results


# ------------------------------------------------------------
# PUBLIC METADATA DISCOVERY
# ------------------------------------------------------------

def discover_sitemaps():

    result = set()

    robots = fetch(BASE + "/robots.txt")

    if robots:

        text = robots["data"].decode(
            "utf-8", errors="replace"
        )

        for line in text.splitlines():

            if line.lower().startswith("sitemap:"):

                sitemap = line.split(":", 1)[1].strip()
                sitemap = urljoin(BASE, sitemap)

                if valid_url(sitemap):
                    result.add(sitemap)

    for path in (
        "/sitemap.xml",
        "/sitemap_index.xml",
        "/sitemap-index.xml"
    ):
        result.add(BASE + path)

    return result


def read_sitemap(url):

    result = fetch(url)

    if not result:
        return set()

    urls = set()

    try:

        root = ET.fromstring(result["data"])

        for element in root.iter():

            if element.tag.endswith("loc") and element.text:

                item = element.text.strip()

                if valid_url(item):
                    urls.add(item)

    except Exception:
        pass

    return urls


# ------------------------------------------------------------
# M3U IPTV CATALOG CLASSIFICATION
# ------------------------------------------------------------

def parse_iptv_catalog(data):

    text = data.decode(
        "utf-8-sig",
        errors="replace"
    )

    lines = text.splitlines()

    if not lines:
        return None

    if not lines[0].strip().startswith("#EXTM3U"):
        return None

    entries = []
    pending_info = None

    for line in lines:

        line = line.strip()

        if not line:
            continue

        if line.startswith("#EXTINF:"):

            pending_info = line
            continue

        if line.startswith("#"):
            continue

        if pending_info:

            entries.append({
                "metadata": pending_info,
                "url": line
            })

            pending_info = None

    # An IPTV catalog must contain multiple channel records.
    if len(entries) < MIN_CHANNELS:
        return None

    # Distinguish a catalog from a conventional HLS playlist.
    hls_markers = (
        "#EXT-X-STREAM-INF:",
        "#EXT-X-TARGETDURATION:",
        "#EXT-X-MEDIA-SEQUENCE:",
        "#EXT-X-PART:"
    )

    if any(marker in text for marker in hls_markers):
        return None

    # Validate that entries actually contain stream URLs.
    valid_entries = []

    for entry in entries:

        parsed = urlparse(entry["url"])

        if parsed.scheme not in ("http", "https"):
            continue

        valid_entries.append(entry)

    if len(valid_entries) < MIN_CHANNELS:
        return None

    return {
        "entries": valid_entries,
        "raw": data,
        "sha256": hashlib.sha256(data).hexdigest()
    }


# ------------------------------------------------------------
# CATALOG INSPECTION
# ------------------------------------------------------------

def inspect_catalog(url):

    if url in found_catalogs:
        return

    if len(found_catalogs) >= 20:
        return

    result = fetch(url)

    if not result:
        return

    parsed = parse_iptv_catalog(result["data"])

    if not parsed:
        return

    found_catalogs[url] = {
        "url": result["url"],
        "count": len(parsed["entries"]),
        "entries": parsed["entries"],
        "sha256": parsed["sha256"],
        "content_type": result["content_type"],
        "raw": parsed["raw"]
    }

    logging.info(
        "[IPTV CATALOG FOUND] %s | %s entries",
        result["url"],
        len(parsed["entries"])
    )


# ------------------------------------------------------------
# KNOWN PUBLIC ENTRY POINTS
# ------------------------------------------------------------

CANDIDATES = [
    "/",
    "/index.m3u",
    "/index.m3u8",
    "/playlist.m3u",
    "/playlist.m3u8",
    "/master.m3u",
    "/master.m3u8",
    "/all.m3u",
    "/all.m3u8",
    "/channels.m3u",
    "/channels.m3u8",
    "/iptv.m3u",
    "/iptv.m3u8",
    "/tv.m3u",
    "/tv.m3u8",
    "/live.m3u",
    "/live.m3u8",
    "/list.m3u",
    "/list.m3u8",
    "/all_channels.m3u",
    "/all_channels.m3u8",
    "/iptv/index.m3u",
    "/iptv/index.m3u8",
    "/playlist/index.m3u",
    "/playlist/index.m3u8"
]


# ------------------------------------------------------------
# DISCOVERY ENGINE
# ------------------------------------------------------------

def discover():

    logging.info("=" * 60)
    logging.info("IPTV MASTER PLAYLIST DISCOVERY ULTRA")
    logging.info("Node: %s", BASE)
    logging.info("=" * 60)

    candidates = set(
        BASE + path for path in CANDIDATES
    )

    # Read public sitemap references.
    sitemaps = discover_sitemaps()

    for sitemap in sitemaps:

        for item in read_sitemap(sitemap):

            if re.search(r"\.m3u8?(?:\?|$)", item, re.I):
                candidates.add(item)

    # Read the public root page.
    root = fetch(BASE + "/")

    if root:

        content = root["data"].decode(
            "utf-8", errors="replace"
        )

        candidates.update(
            extract_catalog_links(content, root["url"])
        )

    # Inspect only discovered catalog candidates.
    for url in sorted(candidates):

        if request_count >= MAX_REQUESTS:
            break

        if re.search(r"\.m3u8?(?:\?|$)", url, re.I):
            inspect_catalog(url)

    logging.info(
        "Requests performed: %s",
        request_count
    )

    logging.info(
        "IPTV catalogs found: %s",
        len(found_catalogs)
    )


# ------------------------------------------------------------
# REPORT GENERATION
# ------------------------------------------------------------

def save_reports():

    if not found_catalogs:

        logging.warning(
            "No IPTV master catalog found. "
            "No output files will be created."
        )

        return False

    # Select the largest valid IPTV catalog.
    best_url, best = max(
        found_catalogs.items(),
        key=lambda item: item[1]["count"]
    )

    # Preserve the original playlist bytes.
    raw = best["raw"]

    if not raw or not raw.strip():
        return False

    with open(OUTPUT_M3U, "wb") as file:
        file.write(raw)

    report = {
        "node": BASE,
        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "requests": request_count,
        "catalogs_found": len(found_catalogs),
        "selected_master": best_url,
        "channel_count": best["count"],
        "sha256": best["sha256"],
        "catalogs": [
            {
                "url": item["url"],
                "channel_count": item["count"],
                "sha256": item["sha256"],
                "content_type": item["content_type"]
            }
            for item in found_catalogs.values()
        ],
        "channels": best["entries"]
    }

    with open(OUTPUT_JSON, "w", encoding="utf-8") as file:

        json.dump(
            report,
            file,
            ensure_ascii=False,
            indent=2
        )

        file.write("\n")

    lines = [
        "IPTV MASTER PLAYLIST DISCOVERY ULTRA",
        "=" * 60,
        f"Node: {BASE}",
        f"Selected catalog: {best_url}",
        f"Channels: {best['count']}",
        f"Catalogs found: {len(found_catalogs)}",
        f"Requests: {request_count}",
        ""
    ]

    for entry in best["entries"]:

        name = entry["metadata"].split(",", 1)[-1]

        lines.append(name)
        lines.append(entry["url"])
        lines.append("")

    with open(OUTPUT_TXT, "w", encoding="utf-8") as file:
        file.write("\n".join(lines).strip() + "\n")

    logging.info("Reports generated successfully.")

    return True


# ------------------------------------------------------------
# MAIN
# ------------------------------------------------------------

if __name__ == "__main__":

    try:

        discover()

        if not save_reports():
            logging.info("Nothing to publish.")

    except Exception:

        logging.exception("Discovery failed.")
        raise
