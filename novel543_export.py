#!/usr/bin/env python3
"""Export an authorized Novel543 chapter range as a simplified Chinese TXT."""

import argparse
import json
import re
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup
from opencc import OpenCC

BOOK_URL = "https://www.novel543.com/1227102491/"
CHAPTER_RE = re.compile(r"/8096_(\d+)(?:_(\d+))?\.html$")
HEADING_RE = re.compile(r"^\s*(?:第\s*)?([0-9０-９]+)\s*(?:[章節节回]|[.．、])")
BLOCKED_RE = re.compile(r"Just a moment|cf-mitigated|cf-chl|challenge-platform", re.I)


@dataclass(frozen=True)
class Chapter:
    number: int
    title: str
    url: str


def chapter_parts(url):
    match = CHAPTER_RE.search(urlparse(url).path)
    if not match:
        return None
    return int(match.group(1)), int(match.group(2) or 1)


def same_book_url(url):
    parsed = urlparse(url)
    return parsed.scheme == "https" and parsed.netloc == "www.novel543.com" and parsed.path.startswith("/1227102491/")


def fetch(session, url, delay):
    if not same_book_url(url):
        raise ValueError(f"拒绝访问书籍范围以外的地址：{url}")
    for attempt in range(4):
        if delay:
            time.sleep(delay)
        response = session.get(url, timeout=25)
        if response.status_code != 429:
            break
        if attempt == 3:
            raise RuntimeError(f"站点持续返回 HTTP 429；请暂停抓取：{url}")
        retry_after = response.headers.get("Retry-After", "")
        wait = max(60 * (attempt + 1), int(retry_after) if retry_after.isdigit() else 0)
        print(f"HTTP 429，暂停 {wait} 秒后重试：{url}", file=sys.stderr)
        time.sleep(wait)
    if response.status_code == 403 or BLOCKED_RE.search(response.text[:4000]):
        raise RuntimeError(f"站点拒绝访问或要求浏览器验证（HTTP {response.status_code}）：{url}")
    response.raise_for_status()
    if not same_book_url(response.url):
        raise RuntimeError(f"页面跳转到了书籍范围以外：{response.url}")
    return response.text


def read_saved_html(html_dir, url):
    """Read browser-saved source HTML without fetching or executing scripts."""
    if not same_book_url(url):
        raise ValueError(f"拒绝读取书籍范围以外的地址：{url}")
    filename = "dir.html" if urlparse(url).path.rstrip("/").endswith("/dir") else Path(urlparse(url).path).name
    path = html_dir / filename
    if not path.is_file():
        raise FileNotFoundError(f"缺少 HTML 文件：{path}")
    return path.read_text(encoding="utf-8-sig")


def parse_catalog(html, catalog_url, start, end):
    soup = BeautifulSoup(html, "html.parser")
    links = soup.select("div.chaplist ul.all li a[href]")
    if not links:
        raise ValueError("目录页未找到章节链接；页面结构可能已变化")
    chapters = {}
    for link in links:
        url = urljoin(catalog_url, link["href"])
        parts = chapter_parts(url)
        if not parts or not same_book_url(url) or parts[1] != 1:
            continue
        title = link.get_text(" ", strip=True)
        heading = HEADING_RE.search(title)
        if not heading:
            continue
        number = int(heading.group(1).translate(str.maketrans("０１２３４５６７８９", "0123456789")))
        if not start <= number <= end:
            continue
        if number in chapters:
            raise ValueError(f"目录中第 {number} 章重复")
        chapters[number] = Chapter(number, title, url)
    missing = sorted(set(range(start, end + 1)) - chapters.keys())
    if missing:
        raise ValueError(f"目录缺少 {len(missing)} 章，例如：{missing[:10]}")
    return [chapters[number] for number in range(start, end + 1)]


def parse_page(html, url):
    soup = BeautifulSoup(html, "html.parser")
    content = soup.select_one("div.chapter-content div.content")
    if content is None:
        raise ValueError(f"正文容器不存在：{url}")
    for unwanted in content.select('script, style, div.gadBlock, div.adBlock, .adsbygoogle, .advertisement, div[style*="text-align: center"] > div[id*="tam-ad"]'):
        unwanted.decompose()
    for child in content.find_all("div", recursive=False):
        if "溫馨提示" in child.get_text(" ", strip=True) or "温馨提示" in child.get_text(" ", strip=True):
            child.decompose()
    for br in content.find_all("br"):
        br.replace_with("\n")
    paragraphs = []
    if content.find("p"):
        for element in content.find_all("p"):
            for line in element.get_text("\n", strip=True).splitlines():
                if line.strip():
                    paragraphs.append(line.strip())
    else:
        paragraphs = [line.strip() for line in content.get_text("\n", strip=True).splitlines() if line.strip()]
    if not paragraphs:
        raise ValueError(f"正文为空：{url}")
    return paragraphs


def next_page_url(html, current_url, chapter_number):
    soup = BeautifulSoup(html, "html.parser")
    current = chapter_parts(current_url)
    expected = (chapter_number, current[1] + 1)
    candidates = []
    for link in soup.select("a[href]"):
        url = urljoin(current_url, link["href"])
        if same_book_url(url) and chapter_parts(url) == expected:
            candidates.append(url)
    return candidates[0] if candidates else None


def download_chapter(load_html, chapter, max_pages=20):
    url = chapter.url
    url_chapter = chapter_parts(url)[0]
    pages = []
    seen = set()
    for _ in range(max_pages):
        if url in seen:
            raise ValueError(f"分页链接循环：{url}")
        seen.add(url)
        html = load_html(url)
        page_heading = BeautifulSoup(html, "html.parser").select_one("div.chapter-content h1")
        if page_heading:
            match = HEADING_RE.search(page_heading.get_text(" ", strip=True))
            if match and int(match.group(1)) != chapter.number:
                raise ValueError(f"第 {chapter.number} 章的页面标题章号不一致：{url}")
        pages.extend(parse_page(html, url))
        url = next_page_url(html, url, url_chapter)
        if not url:
            return pages
    raise ValueError(f"第 {chapter.number} 章超过 {max_pages} 页，请检查分页结构")


def make_txt(title, author, chapters):
    cc = OpenCC("t2s")
    lines = [cc.convert(title.strip())] if title else []
    if author:
        lines += ([""] if lines else []) + ["作者：" + cc.convert(author.strip())]
    for chapter, paragraphs in chapters:
        heading = cc.convert(chapter.title.strip())
        if not HEADING_RE.search(heading):
            heading = f"第{chapter.number}章 {heading}"
        lines += ([""] if lines else []) + ["　" * 8 + heading, ""]
        for paragraph in paragraphs:
            content = cc.convert(paragraph.strip())
            lines += ["　　" + content[:33]]
            lines += [content[i:i + 35] for i in range(33, len(content), 35)]
            lines += [""]
    return "\n".join(lines).rstrip() + "\n"


def cookie_header_from_file(path):
    raw = path.read_text(encoding="utf-8-sig").strip()
    if not raw:
        raise ValueError(f"Cookie 文件为空：{path}")
    if "\t" in raw:
        pairs = []
        for line in raw.splitlines():
            fields = line.split("\t")
            if len(fields) >= 2 and fields[0] and fields[1]:
                pairs.append(f"{fields[0]}={fields[1]}")
        if not pairs:
            raise ValueError(f"Cookie 文件没有可用的名称和值：{path}")
        return "; ".join(pairs)
    return raw


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--title", default="", help="书名，可省略")
    parser.add_argument("--author", default="", help="作者，可省略")
    parser.add_argument("--start", type=int, default=200)
    parser.add_argument("--end", type=int, default=500)
    parser.add_argument("--output", type=Path, required=True, help="输出 TXT；不会覆盖已有文件")
    parser.add_argument("--delay", type=float, default=3.0, help="两次请求间隔秒数，默认 3 秒")
    parser.add_argument("--html-dir", type=Path, help="从本地 HTML 读取：dir.html 与 8096_章号[_页号].html")
    parser.add_argument("--cookie-file", type=Path, help="本地 Cookie 请求头文件；仅用于你有权访问的页面")
    parser.add_argument("--cache-dir", type=Path, default=Path(".novel543-cache"), help="逐章缓存目录，失败后可续跑")
    args = parser.parse_args()
    if args.start < 1 or args.end < args.start or args.delay < 0:
        parser.error("章节范围或请求间隔无效")
    if args.output.exists():
        parser.error(f"输出文件已存在：{args.output}")
    try:
        session = requests.Session()
        session.headers["User-Agent"] = "AuthorizedNovelExporter/1.0 (+manual-use)"
        if args.cookie_file:
            session.headers["Cookie"] = cookie_header_from_file(args.cookie_file)
        load_html = (lambda url: read_saved_html(args.html_dir, url)) if args.html_dir else (lambda url: fetch(session, url, args.delay))
        catalog_url = urljoin(BOOK_URL, "dir")
        catalog = parse_catalog(load_html(catalog_url), catalog_url, args.start, args.end)
        downloaded = []
        args.cache_dir.mkdir(parents=True, exist_ok=True)
        for chapter in catalog:
            cache_file = args.cache_dir / f"{chapter.number}.json"
            if cache_file.exists():
                cached = json.loads(cache_file.read_text(encoding="utf-8"))
                if cached["url"] != chapter.url or cached["title"] != chapter.title:
                    raise ValueError(f"第 {chapter.number} 章缓存与目录不一致：{cache_file}")
                paragraphs = cached["paragraphs"]
                if not paragraphs:
                    raise ValueError(f"第 {chapter.number} 章缓存为空：{cache_file}")
            else:
                paragraphs = download_chapter(load_html, chapter)
                temporary = cache_file.with_suffix(".json.tmp")
                temporary.write_text(json.dumps({"url": chapter.url, "title": chapter.title, "paragraphs": paragraphs}, ensure_ascii=False), encoding="utf-8")
                temporary.replace(cache_file)
            downloaded.append((chapter, paragraphs))
            print(f"第 {chapter.number} 章：{len(paragraphs)} 段", file=sys.stderr)
        result = make_txt(args.title, args.author, downloaded)
        args.output.write_text(result, encoding="utf-8", newline="\n")
        print(f"完成：{args.output}；{len(downloaded)} 章；UTF-8 简体中文")
    except (OSError, requests.RequestException, ValueError, RuntimeError, KeyError, json.JSONDecodeError) as exc:
        parser.exit(1, f"失败：{exc}\n")


if __name__ == "__main__":
    main()
