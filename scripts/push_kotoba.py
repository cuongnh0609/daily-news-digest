#!/usr/bin/env python3
"""Gửi link bài tiếng Nhật của bản tin mới nhất sang Kotoba (/news).

Lấy các link "原文を読む" trong hai mục japan-news và japan-tech của tệp
news/*.html mới nhất (hoặc tệp truyền vào), rồi gọi
POST https://kotoba.cuongnh.site/api/readings/import-batch với khoá Bearer
đọc từ ~/.config/kotoba/news-import-token. Kotoba tự lấy toàn văn từ link gốc,
bỏ qua link đã có, nên chạy lại không đăng trùng.

Dùng: python3 -I scripts/push_kotoba.py [news/YYYY-MM-DD_HHMM.html]
"""
import glob
import json
import os
import re
import sys
import urllib.error
import urllib.request

ENDPOINT = os.environ.get(
    "KOTOBA_IMPORT_URL", "https://kotoba.cuongnh.site/api/readings/import-batch"
)
TOKEN_FILE = os.path.expanduser("~/.config/kotoba/news-import-token")
LABEL = "Tin tự động"
SECTIONS = ("japan-news", "japan-tech")


def newest_digest(repo):
    files = sorted(glob.glob(os.path.join(repo, "news", "*.html")))
    if not files:
        sys.exit("no digest file in news/")
    return files[-1]


def japanese_links(html):
    links = []
    for sec in SECTIONS:
        m = re.search(
            r'<section id="%s"[^>]*>(.*?)</section>' % re.escape(sec), html, re.S
        )
        if not m:
            continue
        for href in re.findall(
            r'<a href="(https?://[^"]+)"[^>]*>\s*原文を読む', m.group(1)
        ):
            if href not in links:
                links.append(href)
    return links


def main():
    repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    path = sys.argv[1] if len(sys.argv) > 1 else newest_digest(repo)
    with open(path, encoding="utf-8") as f:
        links = japanese_links(f.read())
    print(f"kotoba: {os.path.basename(path)} -> {len(links)} link")
    if not links:
        return 0
    with open(TOKEN_FILE, encoding="utf-8") as f:
        token = f.read().strip()
    body = json.dumps(
        {"items": [{"url": u, "label": LABEL} for u in links[:20]]}
    ).encode("utf-8")
    req = urllib.request.Request(
        ENDPOINT,
        data=body,
        method="POST",
        headers={
            "Authorization": "Bearer " + token,
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=150) as resp:
            data = json.load(resp)
    except urllib.error.HTTPError as e:
        print(f"kotoba: HTTP {e.code}")
        return 1
    except Exception as e:  # mạng lỗi, hết giờ
        print(f"kotoba: error {type(e).__name__}")
        return 1
    print(
        "kotoba: created=%s duplicate=%s skipped=%s"
        % (data.get("created"), data.get("duplicate"), data.get("skipped"))
    )
    for r in data.get("results", []):
        if r.get("status") == "skipped":
            print(f"  skipped {r.get('url')} ({r.get('reason')})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
