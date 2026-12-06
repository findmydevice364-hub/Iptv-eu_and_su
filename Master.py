
#!/usr/bin/env python3
# ============================================================
# M3U8 NODE MASTER DISCOVERY ULTRA v2.0
# Bounded deep discovery | HLS analysis | No empty reports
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
from collections import deque
from datetime import datetime, timezone

BASE = "http://s7.merlive.am"
HOST = urlparse(BASE).netloc

MAX_REQUESTS = 250
MAX_PLAYLISTS = 150
MAX_PAGES = 60
MAX_DEPTH = 2
MAX_BYTES = 2_000_000
TIMEOUT = 12
DELAY = 0.2
RETRIES = 2

OUTPUT_JSON = "node_discovery.json"
OUTPUT_TXT = "node_discovery.txt"

HEADERS = {
    "User-Agent": "M3U8-Node-Discovery-Ultra/2.0",
    "Accept": "*/*",
    "Connection": "close"
}

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)

# ------------------------------------------------------------
# Clean old reports to prevent stale or empty results
# ------------------------------------------------------------

for filename in (OUTPUT_JSON, OUTPUT_TXT):
    if os.path.exists(filename):
        os.remove(filename)

# ------------------------------------------------------------
# Request protection
# ------------------------------------------------------------

request_count = 0
last_request = 0


class SameHostRedirect(urllib.request.HTTPRedirectHandler):

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        target = urljoin(req.full_url, newurl)

        if not valid_url(target):
            raise urllib.error.HTTPError(
                target, code, "Cross-host redirect blocked",
                headers, fp
            )

        return super().redirect_request(
            req, fp, code, msg, headers, target
        )


opener = urllib.request.build_opener(SameHostRedirect())


def valid_url(url):
    try:
        parsed = urlparse(url)

        return (
            parsed.scheme in ("http", "https")
            and parsed.netloc.lower() == HOST.lower()
            and not parsed.username
            and not parsed.password
        )
    except Exception:
        return False


def fetch(url):

    global request_count, last_request

    if not valid_url(url):
        return None

    if request_count >= MAX_REQUESTS:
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
            req = urllib.request.Request(
                url,
                headers=HEADERS
            )

            with opener.open(req, timeout=TIMEOUT) as response:

                final_url = response.geturl()

                if not valid_url(final_url):
                    return None

                data = response.read(MAX_BYTES + 1)

                if len(data) > MAX_BYTES:
                    logging.warning("Response too large: %s", url)
                    return None

                return {
                    "url": final_url,
                    "status": response.status,
                    "type": response.headers.get("Content-Type", ""),
                    "data": data
                }

        except urllib.error.HTTPError as error:

            if error.code == 429 or error.code >= 500:
                if attempt < RETRIES:
                    time.sleep(2 ** attempt)
                    continue

            return None

        except Exception as error:

            if attempt < RETRIES:
                time.sleep(2 ** attempt)
                continue

            logging.debug("%s: %s", url, error)

    return None


# ------------------------------------------------------------
# HTML link extraction
# ------------------------------------------------------------

class LinkParser(HTMLParser):

    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):

        attrs = dict(attrs)

        for key in ("href", "src", "data-src"):

            value = attrs.get(key)

            if value:
                self.links.append(value)


def extract_links(text, base_url):

    results = set()

    parser = LinkParser()

    try:
        parser.feed(text)

        for item in parser.links:
            url = urljoin(base_url, item)

            if valid_url(url):
                results.add(url)

    except Exception:
        pass

    patterns = [
        r'''["']([^"'<> ]+\.m3u8(?:\?[^"'<> ]*)?)["']''',
        r'''["']([^"'<> ]+\.m3u(?:\?[^"'<> ]*)?)["']''',
        r'''["']([^"'<> ]+\.json(?:\?[^"'<> ]*)?)["']''',
        r'''["']([^"'<> ]+\.js(?:\?[^"'<> ]*)?)["']'''
    ]

    for pattern in patterns:

        for match in re.findall(pattern, text, re.I):

            url = urljoin(base_url, match)

            if valid_url(url):
                results.add(url)

    return results


# ------------------------------------------------------------
# Sitemap and robots discovery
# ------------------------------------------------------------

def sitemap_links(url):

    result = fetch(url)

    if not result:
        return []

    try:
        root = ET.fromstring(result["data"])

        return [
            element.text.strip()
            for element in root.iter()
            if element.tag.endswith("loc")
            and element.text
            and valid_url(element.text.strip())
        ]

    except Exception:
        return []


def discover_metadata():

    discovered = set()

    robots = fetch(BASE + "/robots.txt")

    if robots:

        text = robots["data"].decode(
            "utf-8", errors="replace"
        )

        for line in text.splitlines():

            if line.lower().startswith("sitemap:"):

                url = line.split(":", 1)[1].strip()
                url = urljoin(BASE, url)

                if valid_url(url):
                    discovered.add(url)

    sitemap_seeds = [
        BASE + "/sitemap.xml",
        BASE + "/sitemap_index.xml",
        BASE + "/sitemap-index.xml"
    ]

    for url in sitemap_seeds:
        discovered.add(url)

    for sitemap in list(discovered):

        for item in sitemap_links(sitemap):

            if item.lower().endswith(".xml"):
                for nested in sitemap_links(item):
                    discovered.add(nested)

            else:
                discovered.add(item)

    return discovered


# ------------------------------------------------------------
# Known public HLS entry points
# ------------------------------------------------------------

KNOWN_PATHS = [
    "/master.m3u8",
    "/index.m3u8",
    "/playlist.m3u8",
    "/live.m3u8",
    "/main.m3u8",
    "/master.m3u",
    "/playlist.m3u",
    "/hls/master.m3u8",
    "/hls/index.m3u8",
    "/live/master.m3u8",
    "/live/index.m3u8",
    "/iptv/index.m3u8",
    "/streams/index.m3u8",
    "/channels/index.m3u8",
    "/starsinema/index.m3u8",
    "/Amedia1/index.m3u8",
    "/Amedia2/index.m3u8",
    "/Sci-Fi/index.m3u8",
    "/Ani/index.m3u8",
    "/animalplanet/index.m3u8",
    "/avto24/index.m3u8",
    "/Che/index.m3u8",
    "/sinema/index.m3u8",
    "/kvntv/index.m3u8",
    "/Mir24/index.m3u8",
    "/NTVMir/index.m3u8",
    "/NTVSerial/index.m3u8",
    "/ntvstil/index.m3u8",
    "/ntvxit/index.m3u8",
    "/RBK/index.m3u8",
    "/RENTV/index.m3u8"
]

# ------------------------------------------------------------
# Playlist analyzer
# ------------------------------------------------------------

found = {}
visited = set()
playlist_queue = deque()


def analyze_playlist(url):

    if url in visited:
        return

    if len(found) >= MAX_PLAYLISTS:
        return

    visited.add(url)

    result = fetch(url)

    if not result:
        return

    content = result["data"].decode(
        "utf-8-sig",
        errors="replace"
    )

    if not content.lstrip().startswith("#EXTM3U"):
        return

    lines = content.splitlines()

    is_master = (
        "#EXT-X-STREAM-INF" in content
        or "#EXT-X-MEDIA:" in content
    )

    variants = []
    channels = []
    nested = []

    pending_variant = None
    pending_title = None

    for line in lines:

        line = line.strip()

        if not line:
            continue

        if line.startswith("#EXT-X-STREAM-INF:"):
            pending_variant = line.split(":", 1)[1]
            continue

        if line.startswith("#EXTINF:"):

            pending_title = line.split(",", 1)[-1].strip()
            continue

        if line.startswith("#"):
            continue

        child = urljoin(url, line)

        if not valid_url(child):
            continue

        if ".m3u8" in child.lower() or ".m3u" in child.lower():

            if pending_variant:

                variants.append({
                    "attributes": pending_variant,
                    "url": child
                })

                pending_variant = None

            else:
                nested.append(child)

            if pending_title:

                channels.append({
                    "name": pending_title,
                    "url": child
                })

                pending_title = None

    title = urlparse(url).path.rstrip("/").split("/")[-2:-1]

    entry = {
        "url": url,
        "type": "MASTER" if is_master else "MEDIA",
        "title": title[0] if title else "Unknown",
        "variants": variants,
        "channels": channels,
        "nested_playlists": sorted(set(nested)),
        "sha256": hashlib.sha256(
            result["data"]
        ).hexdigest(),
        "content_type": result["type"]
    }

    found[url] = entry

    logging.info(
        "[FOUND %s] %s",
        entry["type"],
        url
    )

    for item in variants + [
        {"url": child} for child in nested
    ]:

        child_url = item["url"]

        if child_url not in visited:
            playlist_queue.append(child_url)


# ------------------------------------------------------------
# Discovery engine
# ------------------------------------------------------------

def discover():

    logging.info("Starting discovery: %s", BASE)

    queue = deque()

    # Root page
    queue.append((BASE + "/", 0))

    # Public metadata
    for url in discover_metadata():

        if url.lower().endswith((".m3u8", ".m3u")):
            playlist_queue.append(url)
        else:
            queue.append((url, 0))

    # Known public playlist locations
    for path in KNOWN_PATHS:
        playlist_queue.append(BASE + path)

    # Explore discovered public pages and scripts
    while queue and request_count < MAX_REQUESTS:

        url, depth = queue.popleft()

        if url in visited:
            continue

        visited.add(url)

        result = fetch(url)

        if not result:
            continue

        text = result["data"].decode(
            "utf-8",
            errors="replace"
        )

        links = extract_links(text, result["url"])

        for link in links:

            lower = link.lower()

            if lower.endswith((".m3u8", ".m3u")):
                playlist_queue.append(link)

            elif lower.endswith((".js", ".json", ".xml")):
                queue.append((link, depth + 1))

            elif depth < MAX_DEPTH:
                if any(word in lower for word in (
                    "iptv", "channel", "stream",
                    "live", "playlist", "hls"
                )):
                    queue.append((link, depth + 1))

        if len(visited) >= MAX_PAGES:
            break

    # Process playlists and recursively discovered children
    while playlist_queue and request_count < MAX_REQUESTS:

        url = playlist_queue.popleft()

        if url in visited:
            continue

        analyze_playlist(url)

    logging.info("Discovery finished.")


# ------------------------------------------------------------
# Non-empty report generation
# ------------------------------------------------------------

def save_reports():

    if not found:

        logging.warning(
            "No valid M3U8 playlists found. No reports created."
        )

        return False

    report = {
        "node": BASE,
        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "requests": request_count,
        "playlist_count": len(found),
        "master_count": sum(
            1 for item in found.values()
            if item["type"] == "MASTER"
        ),
        "media_count": sum(
            1 for item in found.values()
            if item["type"] == "MEDIA"
        ),
        "playlists": list(found.values())
    }

    json_data = json.dumps(
        report,
        ensure_ascii=False,
        indent=2
    )

    if not json_data.strip():
        return False

    with open(OUTPUT_JSON, "w", encoding="utf-8") as file:
        file.write(json_data + "\n")

    lines = [
        "M3U8 NODE MASTER DISCOVERY ULTRA",
        "=" * 55,
        f"Node: {BASE}",
        f"Requests: {request_count}",
        f"Playlists: {len(found)}",
        f"Masters: {report['master_count']}",
        f"Media: {report['media_count']}",
        ""
    ]

    for item in found.values():

        lines.append(
            f"[{item['type']}] {item['url']}"
        )

        for variant in item["variants"]:

            lines.append(
                f"  VARIANT: {variant['url']}"
            )

            lines.append(
                f"  INFO: {variant['attributes']}"
            )

        for channel in item["channels"]:

            lines.append(
                f"  CHANNEL: {channel['name']} | "
                f"{channel['url']}"
            )

        for child in item["nested_playlists"]:
            lines.append(f"  NESTED: {child}")

        lines.append("")

    txt_data = "\n".join(lines).strip()

    if not txt_data:
        os.remove(OUTPUT_JSON)
        return False

    with open(OUTPUT_TXT, "w", encoding="utf-8") as file:
        file.write(txt_data + "\n")

    logging.info("Reports successfully generated.")

    return True


# ------------------------------------------------------------
# Main
# ------------------------------------------------------------

if __name__ == "__main__":

    try:
        discover()
        save_reports()

    except KeyboardInterrupt:
        logging.warning("Discovery interrupted.")

    except Exception:
        logging.exception("Discovery failed.")
        raise
