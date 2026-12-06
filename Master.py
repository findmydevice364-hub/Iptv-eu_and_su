
#!/usr/bin/env python3
# M3U8 Node Master Discovery v1.0

import re
import json
import urllib.request
import urllib.error
from urllib.parse import urljoin, urlparse
from concurrent.futures import ThreadPoolExecutor, as_completed

BASE = "http://s7.merlive.am"
TIMEOUT = 10

HEADERS = {
    "User-Agent": "M3U8-Node-Discovery/1.0",
    "Accept": "*/*"
}

# Известные стандартные расположения HLS-плейлистов
CANDIDATES = [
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
]

found = {}
checked = set()


def fetch(url):
    try:
        req = urllib.request.Request(url, headers=HEADERS)

        with urllib.request.urlopen(req, timeout=TIMEOUT) as response:
            data = response.read(2_000_000)
            return response.status, response.headers, data

    except urllib.error.HTTPError as e:
        return e.code, e.headers, b""
    except Exception:
        return 0, {}, b""


def valid_host(url):
    return urlparse(url).netloc == urlparse(BASE).netloc


def inspect_playlist(url):
    if url in checked or not valid_host(url):
        return

    checked.add(url)
    status, headers, data = fetch(url)

    if status != 200 or not data:
        return

    content = data.decode("utf-8-sig", errors="replace")

    if not content.lstrip().startswith("#EXTM3U"):
        return

    is_master = "#EXT-X-STREAM-INF" in content

    variants = re.findall(
        r'#EXT-X-STREAM-INF:([^\r\n]+)\s*\r?\n([^\r\n#]+)',
        content
    )

    media_segments = re.findall(
        r'(?m)^(?!#)(.+\.m3u8(?:\?.*)?)\s*$',
        content
    )

    found[url] = {
        "type": "MASTER" if is_master else "MEDIA",
        "status": status,
        "content_type": headers.get("Content-Type", ""),
        "variants": [
            {
                "attributes": attrs.strip(),
                "url": urljoin(url, path.strip())
            }
            for attrs, path in variants
        ],
        "nested_playlists": [
            urljoin(url, path.strip())
            for path in media_segments
        ]
    }

    print(
        f"[FOUND] {'MASTER' if is_master else 'MEDIA'}: {url}"
    )


def discover_from_metadata():
    for path in ("/robots.txt", "/sitemap.xml"):
        status, _, data = fetch(BASE + path)

        if status != 200:
            continue

        text = data.decode("utf-8", errors="replace")

        urls = re.findall(
            r'https?://[^\s<>"\']+|/[^\s<>"\']+\.m3u8(?:\?[^\s<>"\']*)?',
            text,
            re.I
        )

        for item in urls:
            url = urljoin(BASE, item)

            if valid_host(url) and ".m3u8" in url.lower():
                inspect_playlist(url)


def inspect_root():
    status, _, data = fetch(BASE + "/")

    print(f"[NODE] {BASE}")
    print(f"[HTTP] {status}")

    if status != 200:
        return

    html = data.decode("utf-8", errors="replace")

    urls = re.findall(
        r'''["']([^"'<> ]+\.m3u8(?:\?[^"'<> ]*)?)["']''',
        html,
        re.I
    )

    for item in urls:
        url = urljoin(BASE, item)

        if valid_host(url):
            inspect_playlist(url)


def main():
    print("=" * 60)
    print("M3U8 NODE MASTER DISCOVERY")
    print("=" * 60)

    inspect_root()
    discover_from_metadata()

    urls = [BASE + path for path in CANDIDATES]

    with ThreadPoolExecutor(max_workers=4) as executor:
        futures = [
            executor.submit(inspect_playlist, url)
            for url in urls
        ]

        for future in as_completed(futures):
            future.result()

    masters = [
        url for url, info in found.items()
        if info["type"] == "MASTER"
    ]

    print("\n" + "=" * 60)
    print("DISCOVERY RESULTS")
    print("=" * 60)

    print(f"Found playlists: {len(found)}")
    print(f"Master playlists: {len(masters)}")

    for url in masters:
        print(f"\n[MASTER] {url}")

        for variant in found[url]["variants"]:
            print("  ->", variant["url"])
            print("     ", variant["attributes"])

    with open("node_discovery.json", "w", encoding="utf-8") as f:
        json.dump(found, f, ensure_ascii=False, indent=2)

    with open("node_discovery.txt", "w", encoding="utf-8") as f:
        for url, info in found.items():
            f.write(f'{info["type"]}: {url}\n')

            for variant in info["variants"]:
                f.write(f'  -> {variant["url"]}\n')

    print("\nReports saved:")
    print("node_discovery.json")
    print("node_discovery.txt")


if __name__ == "__main__":
    main()
