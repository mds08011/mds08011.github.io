#!/usr/bin/env python3
"""Build /feed.xml, an Atom feed of the posts listed on /blog/index.html.

The blog index is the source of truth: a post is in the feed when it is linked from a
<ul class="post-list"> there, and commented-out entries are skipped. Each entry carries the
post's full article HTML, with root-relative links made absolute so they work in a reader.

Dates come from the index's <time datetime>, never from git or the clock, so running this
twice gives the same file and an edit to an old post doesn't push it back to the top of
anyone's reader.

Python 3 standard library only. Run from anywhere:

  python3 scripts/build-feed.py           write feed.xml
  python3 scripts/build-feed.py --check   exit 1 if feed.xml is out of date
"""

import argparse
import html
import pathlib
import re
import sys
import urllib.parse
from xml.sax.saxutils import escape, quoteattr

SITE = 'https://mds08011.github.io'
TITLE = 'MDS'
SUBTITLE = 'Technical notes, open-source tools and side projects.'
AUTHOR = 'Malcolm Smith'
FEED_PATH = '/feed.xml'

ROOT = pathlib.Path(__file__).resolve().parent.parent
COMMENT = re.compile(r'<!--.*?-->', re.S)
POST_LIST = re.compile(r'<ul class="post-list">(.*?)</ul>', re.S)
ITEM = re.compile(r'<li>\s*<time datetime="(\d{4}-\d{2}-\d{2})">[^<]*</time>\s*'
                  r'<a href="(/blog/[^"]+)">(.*?)</a>\s*</li>', re.S)
TAG = re.compile(r'<[a-zA-Z][^>]*>')
URL_ATTR = re.compile(r'(\s(?:href|src|poster)\s*=\s*)(["\'])(.*?)\2', re.I)


def absolute_urls(body, base):
    """Resolve every link and image in real tags against the post's URL. Text inside code
    samples is escaped (&lt;img src=...), so it never matches TAG and is left alone."""
    def attr(m):
        return m.group(1) + m.group(2) + urllib.parse.urljoin(base, m.group(3)) + m.group(2)
    return TAG.sub(lambda t: URL_ATTR.sub(attr, t.group(0)), body)


def article_body(page, path):
    """The post's content without the site chrome or the repeated title and date."""
    page = COMMENT.sub('', page)
    m = re.search(r'<article\b[^>]*>(.*?)</article>', page, re.S)
    if m:
        body = re.sub(r'^\s*<header>.*?</header>', '', m.group(1), count=1, flags=re.S)
        return body.strip()
    # Pre-2026 posts have no <article>: the body runs from after the <h1> (and the <h5> date
    # line under it) to the footer.
    m = re.search(r'</h1>\s*(?:<h5>[^<]*</h5>)?(.*?)(?:<footer\b|</body>)', page, re.S)
    if not m:
        sys.exit(f'build-feed: no <article> or <h1> in {path}')
    return m.group(1).strip()


def build():
    index = COMMENT.sub('', (ROOT / 'blog/index.html').read_text(encoding='utf-8'))
    posts = []
    for block in POST_LIST.findall(index):
        for date, href, title in ITEM.findall(block):
            path = ROOT / href.lstrip('/')
            if not path.is_file():
                sys.exit(f'build-feed: {href} is on the blog index but not in the repo')
            body = article_body(path.read_text(encoding='utf-8'), href)
            body = absolute_urls(body, SITE + href)
            title = html.unescape(re.sub(r'<[^>]+>', '', title)).strip()
            posts.append((date, SITE + href, title, body))
    if not posts:
        sys.exit('build-feed: found no posts on blog/index.html')
    posts.sort(key=lambda p: (p[0], p[1]), reverse=True)

    out = [
        '<?xml version="1.0" encoding="utf-8"?>',
        '<feed xmlns="http://www.w3.org/2005/Atom" xml:lang="en">',
        f'  <title>{escape(TITLE)}</title>',
        f'  <subtitle>{escape(SUBTITLE)}</subtitle>',
        f'  <id>{SITE}/blog/</id>',
        f'  <link rel="self" type="application/atom+xml" href="{SITE}{FEED_PATH}"/>',
        f'  <link rel="alternate" type="text/html" href="{SITE}/blog/"/>',
        f'  <updated>{posts[0][0]}T00:00:00Z</updated>',
        f'  <author><name>{escape(AUTHOR)}</name><uri>{SITE}/</uri></author>',
        f'  <icon>{SITE}/favicon-32x32.png</icon>',
    ]
    for date, url, title, body in posts:
        out += [
            '  <entry>',
            f'    <title>{escape(title)}</title>',
            f'    <link rel="alternate" type="text/html" href={quoteattr(url)}/>',
            f'    <id>{escape(url)}</id>',
            f'    <published>{date}T00:00:00Z</published>',
            f'    <updated>{date}T00:00:00Z</updated>',
            f'    <content type="html">{escape(body)}</content>',
            '  </entry>',
        ]
    out.append('</feed>')
    return '\n'.join(out) + '\n', len(posts)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--check', action='store_true', help='exit 1 if feed.xml is out of date')
    args = ap.parse_args()
    feed, count = build()
    target = ROOT / FEED_PATH.lstrip('/')
    current = target.read_text(encoding='utf-8') if target.exists() else ''
    if args.check:
        if current != feed:
            print('build-feed: feed.xml is out of date, run python3 scripts/build-feed.py')
            return 1
        print(f'build-feed: feed.xml is current ({count} posts)')
        return 0
    if current == feed:
        print(f'build-feed: feed.xml unchanged ({count} posts)')
    else:
        target.write_text(feed, encoding='utf-8')
        print(f'build-feed: wrote feed.xml ({count} posts, {len(feed) // 1024} KB)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
