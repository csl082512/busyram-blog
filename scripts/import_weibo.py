"""Merge a local Weibo backup into Astro's regular post collection (offline)."""

import argparse
import hashlib
import html
import json
import os
import re
import shutil
import tempfile
from collections import Counter
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qs, urljoin, urlsplit
from zoneinfo import ZoneInfo

from weibo_topics import topic_for

ROOT = Path(__file__).resolve().parents[1]
ZONE = ZoneInfo('Asia/Shanghai')
IMAGE_NAME = re.compile(r'图片/([0-9a-f]{64}\.(?:jpg|jpeg|png|gif|webp))')
PLAIN_URL = re.compile(r'https?://[^\s\u200b<>，。！？【】（）「」“”]+')


def json_value(value):
    # JSON flow values are valid YAML. Escape line separators in backup text.
    return json.dumps(value, ensure_ascii=False, separators=(',', ':')).replace('\u0085', '\\u0085').replace('\u2028', '\\u2028').replace('\u2029', '\\u2029')


def clock(value):
    return datetime.strptime(value, '%Y-%m-%d %H:%M:%S').replace(tzinfo=ZONE)


def clean_text(text):
    return ' '.join(text.replace('\u200b', '').replace('\ufeff', '').split())


def clip(text, length):
    return text if len(text) <= length else text[:length-1].rstrip() + '…'


def safe_link(raw):
    url = raw.strip()
    if url.startswith(('/', '?')):
        url = urljoin('https://weibo.com/', url)
    try:
        p = urlsplit(url)
        if p.scheme in ('http', 'https') and p.hostname and '.' in p.hostname and not p.username and not p.password:
            if not any(ord(c) < 32 for c in url):
                return url
    except ValueError:
        pass
    return ''


def link(href, text, *, title=''):
    address = safe_link(href)
    label = html.escape(text)
    if not address:
        return label
    hint = ' title="' + html.escape(title, quote=True) + '"' if title else ''
    return f'<a href="{html.escape(address, quote=True)}"{hint}>{label}</a>'


class Anchors(HTMLParser):
    """Extract link destinations from the mobile HTML; retain the author's plain text."""

    def __init__(self, fragment):
        super().__init__(convert_charrefs=True)
        self.items = []
        self.current = None
        self.pic_urls = {}
        self.feed(fragment)
        self.close()

    def handle_starttag(self, tag, pairs):
        a = dict(pairs)
        if tag == 'a':
            raw = a.get('href') or ''
            url = safe_link(raw)
            parts = urlsplit(url)
            if parts.hostname == 'weibo.cn' and parts.path == '/sinaurl':
                dest = parse_qs(parts.query).get('u', [''])[0]
                url = safe_link(dest) or url
            self.current = {'url': url, 'raw': raw, 'visible': '', 'aliases': []}
            self.items.append(self.current)
            if a.get('data-pid') and url:
                self.pic_urls['http://mapi/' + a['data-pid']] = url
        elif tag == 'img' and self.current is not None:
            if a.get('title'):
                self.current['aliases'].append(a['title'])
            if a.get('alt'):
                self.current['visible'] += a['alt']
        elif tag == 'br' and self.current is not None:
            self.current['visible'] += '\n'

    def handle_endtag(self, tag):
        if tag == 'a':
            self.current = None

    def handle_data(self, text):
        if self.current is not None:
            self.current['visible'] += text


def plain_html(text):
    fragments = []
    cursor = 0
    for found in PLAIN_URL.finditer(text):
        fragments += [html.escape(text[cursor:found.start()]), link(found[0], found[0])]
        cursor = found.end()
    fragments.append(html.escape(text[cursor:]))
    return ''.join(fragments)


def body_html(record, parsed):
    text = record['正文']
    parts = []
    cursor = 0
    for a in parsed.items:
        if not a['url']:
            continue
        matches = []
        for alias in (*a['aliases'], a['visible'], a['raw']):
            if alias and (i := text.find(alias, cursor)) >= 0:
                matches.append((i, -len(alias), alias))
        if not matches:
            continue
        i, _, alias = min(matches)
        # A client-only mapi placeholder has a proper photo href in the HTML.
        display = (a['visible'] or '查看图片') if alias in parsed.pic_urls else alias
        parts.extend([plain_html(text[cursor:i]), link(a['url'], display, title=a['visible'] if display != a['visible'] else '')])
        cursor = i + len(alias)
    parts.append(plain_html(text[cursor:]))
    content = ''.join(parts).replace('\r\n', '\n').replace('\r', '\n').replace('\n', '<br>')
    return '<div class="wb-text">' + content + '</div>'


def gallery(record):
    if not record['图片']:
        return ''
    figures = []
    for i, item in enumerate(record['图片'], 1):
        if not item.get('file'):
            continue
        match = IMAGE_NAME.fullmatch(item['file'])
        if not match:
            raise ValueError('图片路径异常：' + record['编号'])
        src = '../../media/weibo/' + match[1]
        desc = html.escape(f'{item["类型"]} {i}', quote=True)
        figures.append(f'<figure><a href="{src}" aria-label="查看原图：{desc}"><img src="{src}" alt="{desc}" loading="lazy" decoding="async"></a></figure>')
    return '<div class="wb-gallery">' + ''.join(figures) + '</div>' if figures else ''


def fragment(record):
    anchors = Anchors(record['平台正文HTML'])
    return body_html(record, anchors) + gallery(record)


def quote_html(q):
    author = html.escape(q['发布者'] or '')
    credit = f'<cite class="wb-credit">{author}</cite>' if author else ''
    return '<blockquote class="wb-quote">' + credit + fragment(q) + '</blockquote>'


def article(r):
    text = r['正文']
    first = next((clean_text(line) for line in text.splitlines() if clean_text(line)), '')
    first = re.split(r'(?<=[。！？!?])', first, maxsplit=1)[0]
    title = clip(first, 42) or r['发布时间'] + ' 微博'
    summary = clean_text(text)
    q = r.get('转发原文')
    if q and q['可见原文'] and (len(summary) < 24 or summary == '转发微博'):
        summary += ' · ' + clean_text(q['正文'])
    meta = {
        'title': title, 'description': clip(summary, 106) or title,
        'date': clock(r['发布时间']).isoformat(), 'tags': [topic_for(r)],
        # Preserve a lossless snapshot of all selected and nested fields in source,
        # including the unmodified long text, mobile HTML, original URLs and image ledger.
        'weibo': r,
    }
    content = '<div class="wb-post"><section class="wb-own">' + fragment(r) + '</section>'
    if q and q['可见原文']:
        content += quote_html(q)
    content += '</div>'
    header = '\n'.join(k + ': ' + json_value(v) for k, v in meta.items())
    return ('---\n' + header + '\n---\n\n' + content + '\n').encode()


def import_backup(folder, project):
    rows = json.loads((folder / '微博数据.json').read_text())['微博']
    ledger = json.loads((folder / '图片清单.json').read_text())
    selected = [r for r in rows if r['可见性代码'] == 0]
    excluded = {r['编号'] for r in rows if r['可见性代码'] != 0}
    posts, media = {}, {}
    for r in selected:
        ident = r['编号']
        if not re.fullmatch(r'[0-9]+', ident) or ident in posts or ident in excluded:
            raise ValueError('微博编号冲突或无效。')
        q = r.get('转发原文')
        if q and (q['可见性代码'] != 0 or q['编号'] in excluded):
            raise ValueError('公开候选中有受限引用，请先审阅：' + ident)
        for part in [r] + ([q] if q else []):
            for im in part['图片']:
                item = ledger[im['来源']]
                if item.get('file') != im.get('file') or item.get('size') != im.get('size'):
                    raise ValueError('备份和图片清单不一致：' + ident)
                if im.get('file'):
                    m = IMAGE_NAME.fullmatch(im['file'])
                    if not m:
                        raise ValueError('无法识别的图片路径。')
                    media[m[1]] = (folder / im['file'], im['size'])
        posts[ident] = article(r)

    dest_posts, dest_media = project/'src/content/posts', project/'public/media/weibo'
    if not dest_posts.is_dir():
        raise ValueError('找不到目标博客的文章目录。')
    # Preflight before changing the project. An edited post must never be overwritten.
    for ident, body in posts.items():
        f = dest_posts / ('weibo-' + ident + '.md')
        if f.exists() and f.read_bytes() != body:
            raise ValueError(f'文章内容已变化，请先核对：{f.name}')
    for name, (source, size) in media.items():
        for f in [source] + ([dest_media/name] if (dest_media/name).exists() else []):
            if not f.is_file() or f.stat().st_size != size or hashlib.sha256(f.read_bytes()).hexdigest() != f.stem:
                raise ValueError('图片内容校验失败：' + name)
    dest_media.mkdir(parents=True, exist_ok=True)
    for name, (source, _) in media.items():
        if not (dest_media / name).exists():
            atomic_file(dest_media / name, source=source)
    for ident, body in posts.items():
        dest = dest_posts / ('weibo-' + ident + '.md')
        if not dest.exists():
            atomic_file(dest, content=body)
    return {'imported':len(posts), 'excluded':len(excluded), 'media':len(media),
            'media_bytes':sum(size for _, size in media.values()), 'types':dict(Counter(r['类型'] for r in selected))}


def atomic_file(dest, *, source=None, content=None):
    with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as tmp:
        path = Path(tmp.name)
        try:
            if source is None:
                tmp.write(content)
            else:
                with source.open('rb') as src:
                    shutil.copyfileobj(src, tmp)
            tmp.flush()
            # A concurrent importer may have won since preflight.
            try:
                os.link(path, dest)
            except FileExistsError:
                if dest.read_bytes() != path.read_bytes():
                    raise ValueError('目标文件发生并发变化：' + dest.name)
        finally:
            path.unlink(missing_ok=True)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('backup', type=Path)
    cli.add_argument('--project', type=Path, default=ROOT)
    args = cli.parse_args()
    print(json.dumps(import_backup(args.backup.resolve(), args.project.resolve()), ensure_ascii=False))
