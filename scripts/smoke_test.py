#!/usr/bin/env python3
"""Live smoke test for a built source package.

Runs the compiled WASM through the local koma-source-dev runner against the
real site: listings, settings, search, pagination, detail, chapters, pages and
image resolution. Usage:

    python scripts/smoke_test.py [--wasm path/to/source.wasm] [--query 海贼王]
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUNNER = ROOT / "target" / "release" / ("koma-source-dev.exe" if sys.platform == "win32" else "koma-source-dev")
DEFAULT_WASM = ROOT / "target" / "wasm32-unknown-unknown" / "release" / "koma_copymanga_source.wasm"
SOURCE_ID = "com.kurasen.copymanga.koma"
FEATURES = [
    "source_http_copymanga_api_v1",
    "source_public_cover_client_headers_v1",
    "source_manga_list_info_v1",
    "source_comments_v1",
    "source_http_batch_v1",
    "source_detail_chapter_context_v1",
]
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36")


def call(wasm: Path, op: str, args: dict, settings: dict | None = None,
         features: list[str] | None = None) -> dict:
    request = {
        "type": "request", "version": 1, "sourceId": SOURCE_ID, "operation": op,
        "args": args, "settings": settings or {},
        "hostFeatures": FEATURES if features is None else features,
    }
    proc = subprocess.run([str(RUNNER), "run", "--op", op, "--request", json.dumps(request, ensure_ascii=False),
                           str(wasm)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        raise SystemExit(f"{op}: runner exited {proc.returncode}\n{proc.stderr[-800:]}")
    payload = json.loads(proc.stdout)
    if not payload.get("ok"):
        raise SystemExit(f"{op}: {json.dumps(payload, ensure_ascii=False)[:600]}")
    return payload["data"]


def check(label: str, condition: bool, detail: str = "") -> None:
    print(f"{'PASS' if condition else 'FAIL'}  {label}{(' — ' + detail) if detail else ''}")
    if not condition:
        raise SystemExit(1)


def fetch_head(url: str, headers: dict) -> tuple[int, str]:
    request = urllib.request.Request(url, method="GET", headers={**headers, "User-Agent": UA})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.status, response.headers.get("Content-Type", "")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--wasm", type=Path, default=DEFAULT_WASM)
    parser.add_argument("--query", default="王")
    args = parser.parse_args()
    wasm = args.wasm

    listings = call(wasm, "get_listings", {})["listings"]
    check("get_listings", len(listings) >= 2, f"{len(listings)} listings: {[l['id'] for l in listings]}")

    settings = call(wasm, "get_settings", {})["settings"]
    check("get_settings", any(s["id"] == "domain" for s in settings), f"{len(settings)} settings")
    check("no image_width setting", all(s["id"] != "image_width" for s in settings),
          "画质选项已移除（1200 档原站 CDN 大量 404）")

    filters = call(wasm, "get_filters", {})
    check("get_filters", isinstance(filters.get("filters"), list), json.dumps(filters, ensure_ascii=False)[:120])

    search = call(wasm, "search", {"query": args.query, "page": {"cursor": None, "limit": 21}, "filters": {}})
    items = search["items"]
    check("search", len(items) > 0, f"{len(items)} items, first: {items[0]['title']} / {items[0]['id']}")
    page = search["page"]
    check("search page cursor", page.get("hasMore") is True and page.get("nextCursor") == "2", json.dumps(page))
    search2 = call(wasm, "search", {"query": args.query, "page": {"cursor": page["nextCursor"], "limit": 21}, "filters": {}})
    check("search page 2", len(search2["items"]) > 0 and search2["items"][0]["id"] != items[0]["id"],
          f"first: {search2['items'][0]['title']}")

    slug = items[0]["id"].split(":", 1)[1]
    manga_id = items[0]["id"]
    detail = call(wasm, "get_manga", {"mangaId": manga_id})
    manga = detail["manga"]
    check("get_manga", manga["id"] == manga_id and bool(manga["title"]),
          f"{manga['title']} / status={manga.get('status')} / tags={manga.get('tags')}")
    chapter_context = detail.get("chapterContext")
    check("get_manga chapterContext", isinstance(chapter_context, dict) and chapter_context.get("v") == 1
          and chapter_context.get("slug") == slug and len(chapter_context.get("l", [])) > 0,
          f"{len(chapter_context.get('l', [])) if isinstance(chapter_context, dict) else 0} rows, "
          f"groups={chapter_context.get('g') if isinstance(chapter_context, dict) else None}")
    legacy_detail = call(wasm, "get_manga", {"mangaId": manga_id},
                         features=[f for f in FEATURES if f != "source_detail_chapter_context_v1"])
    check("get_manga without context feature", "chapterContext" not in legacy_detail,
          "旧宿主不返回 chapterContext")

    chapters_args = {"mangaId": manga_id, "page": {"cursor": None, "limit": 100}}
    chapters = call(wasm, "get_chapters", chapters_args)
    chapter_list = chapters.get("chapters") or chapters.get("items") or []
    check("get_chapters", len(chapter_list) > 0, f"{len(chapter_list)} chapters, first: {chapter_list[0].get('title')}")
    cached = call(wasm, "get_chapters", {**chapters_args, "chapterContext": chapter_context})
    check("get_chapters with chapterContext", cached == chapters,
          f"{len(cached.get('chapters', []))} chapters, identical to uncached result")
    fallback = call(wasm, "get_chapters", {**chapters_args, "chapterContext": {"v": 1, "slug": "other"}})
    check("get_chapters invalid context falls back", fallback == chapters, "忽略不匹配的 chapterContext")
    chapter_id = chapter_list[0]["id"]

    pages = call(wasm, "get_pages", {"mangaId": manga_id, "chapterId": chapter_id})["pages"]
    check("get_pages", len(pages) > 0, f"{len(pages)} pages, first url: {pages[0]['image']['url'][:100]}")
    pages_stale = call(wasm, "get_pages", {"mangaId": manga_id, "chapterId": chapter_id},
                       {"image_width": "1200"})["pages"]
    check("get_pages pins 1500", all(("1500x." in p["image"]["url"] or "c1500x." in p["image"]["url"])
                                     for p in pages_stale),
          "旧 image_width=1200 设置被忽略，统一返回 1500 宽")

    image = call(wasm, "get_image_request", {"pageId": pages[0]["id"], "mangaId": items[0]["id"],
                                             "chapterId": chapter_id, "url": pages[0]["image"]["url"]})
    status, content_type = fetch_head(image["url"], image.get("headers", {}))
    check("get_image_request", status == 200 and "image" in content_type,
          f"status={status} type={content_type} headers={list(image.get('headers', {}))}")

    cover = call(wasm, "get_image_request", {"pageId": items[0]["id"], "url": manga["cover"]["url"]})
    status, content_type = fetch_head(cover["url"], cover.get("headers", {}))
    check("cover fetch", status == 200 and "image" in content_type, f"status={status} type={content_type}")

    for listing in ("latest", "popular", "rank:day", "region:0", "status:1"):
        result = call(wasm, "get_manga_list", {"listingId": listing, "page": {"cursor": None, "limit": 21}, "filters": {}})
        check(f"get_manga_list {listing}", len(result["items"]) > 0,
              f"{len(result['items'])} items, first: {result['items'][0]['title']}")

    # Latest-listing filter matrix: theme/status=1 must use the JSON API,
    # region=1/2 and status=2 use the website listing (with mirror fallback).
    latest_args = {"listingId": "latest", "page": {"cursor": None, "limit": 21}, "filters": {}}
    filter_cases = [
        ({"latest_theme": "aiqing"}, "题材（API）"),
        ({"latest_status": "1"}, "已完结（API top=finish）"),
        ({"latest_status": "2"}, "短篇（网页列表）"),
        ({"latest_region": "1"}, "韩漫（网页列表）"),
        ({"latest_region": "2"}, "美漫（网页列表）"),
        ({"latest_region": "0"}, "日漫（等同全部）"),
        ({"latest_status": "0"}, "连载中（等同全部）"),
        ({"latest_theme": "aiqing", "latest_status": "1"}, "题材+已完结（API）"),
        ({"latest_theme": "aiqing", "latest_region": "1"}, "题材+韩漫（网页列表）"),
        ({"latest_status": "2", "latest_sort_ui": "popular_descending"}, "短篇+热门排序（网页列表）"),
    ]
    for settings, label in filter_cases:
        result = call(wasm, "get_manga_list", latest_args, settings)
        check(f"latest filter {label}", len(result["items"]) > 0 and result["page"].get("hasMore") is True,
              f"{len(result['items'])} items, first: {result['items'][0]['title']}")
    result = call(wasm, "get_manga_list", {**latest_args, "page": {"cursor": "2", "limit": 21}}, {"latest_theme": "aiqing"})
    check("latest filter 题材 page 2", len(result["items"]) > 0, f"first: {result['items'][0]['title']}")

    comments = call(wasm, "get_comments", {"mangaId": items[0]["id"], "scope": "manga"})
    check("get_comments", isinstance(comments.get("items"), list), f"{len(comments.get('items', []))} comments")

    print("\nAll smoke checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
