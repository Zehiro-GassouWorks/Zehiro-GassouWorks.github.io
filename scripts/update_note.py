#!/usr/bin/env python3
"""Fetch Zehiro's note RSS and refresh the NOTE section in index.html."""
import html
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import timezone, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path

RSS_URL = "https://note.com/zehiro/rss"
MAX_ITEMS = 5
JST = timezone(timedelta(hours=9))
ROOT = Path(__file__).resolve().parent.parent
INDEX = ROOT / "index.html"
START = "<!-- NOTE_FEED_START -->"
END = "<!-- NOTE_FEED_END -->"


def fetch_items():
    req = urllib.request.Request(
        RSS_URL, headers={"User-Agent": "Mozilla/5.0 (compatible; GassouWorksSite/1.0)"}
    )
    with urllib.request.urlopen(req, timeout=30) as res:
        data = res.read()
    root = ET.fromstring(data)
    items = []
    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        if not title or not link.startswith("https://note.com/"):
            continue
        date_str = ""
        pub = item.findtext("pubDate")
        if pub:
            try:
                dt = parsedate_to_datetime(pub).astimezone(JST)
                date_str = dt.strftime("%Y.%m.%d")
            except Exception:
                pass
        thumb = ""
        for el in item.iter():
            url = el.attrib.get("url", "")
            if url and ("thumbnail" in el.tag or "enclosure" in el.tag or "content" in el.tag):
                thumb = url
                break
        if not thumb:
            desc = item.findtext("description") or ""
            m = re.search(r'<img[^>]+src="([^"]+)"', desc)
            if m:
                thumb = html.unescape(m.group(1))
        items.append({"title": title, "link": link, "date": date_str, "thumb": thumb})
        if len(items) >= MAX_ITEMS:
            break
    return items


def render(items):
    cards = []
    for it in items:
        thumb_html = ""
        if it["thumb"].startswith("https://"):
            thumb_html = (
                f'<img class="note-thumb" src="{html.escape(it["thumb"], quote=True)}" '
                f'alt="" loading="lazy">'
            )
        date_html = (
            f'<span class="note-date">{html.escape(it["date"])}</span>' if it["date"] else ""
        )
        cards.append(
            f'<a class="note-card" target="_blank" rel="noopener" '
            f'href="{html.escape(it["link"], quote=True)}">{thumb_html}'
            f'<span class="note-body">{date_html}'
            f'<span class="note-title">{html.escape(it["title"])}</span></span></a>'
        )
    return "\n".join(cards)


def main():
    items = fetch_items()
    if not items:
        print("No items in RSS; leaving index.html unchanged.", file=sys.stderr)
        return 1
    text = INDEX.read_text(encoding="utf-8")
    if START not in text or END not in text:
        print("NOTE feed markers not found in index.html.", file=sys.stderr)
        return 1
    new_block = f"{START}\n{render(items)}\n{END}"
    new_text = re.sub(
        re.escape(START) + r".*?" + re.escape(END), new_block, text, count=1, flags=re.S
    )
    if new_text != text:
        INDEX.write_text(new_text, encoding="utf-8")
        print(f"Updated NOTE feed with {len(items)} articles.")
    else:
        print("NOTE feed already up to date.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
