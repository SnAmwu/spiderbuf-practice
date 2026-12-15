# -*- coding: utf-8 -*-
"""语雀 Lake XML → Markdown 转换器（对照答案阅读用）
====================================================
lake 格式：<!doctype lake> + <p> + <card type=inline|block name=... value="data:URL编码JSON">
- codeblock card: value JSON 含 mode/search/code
- image card: value JSON 含 src（cdn.nlark.com 直链）
- heading card: name=heading value 含 level
- textlink card: 含 href
用法：python lake2md.py <xxx.lake.xml> [out.md]
"""
import re, html, json, sys
from urllib.parse import unquote

def parse_card_value(v: str) -> dict:
    raw = unquote(html.unescape(v))
    if raw.startswith('data:'):
        raw = raw[5:]
    try:
        return json.loads(raw)
    except Exception:
        return {}

def convert(xml: str) -> str:
    out = []
    tokens = re.split(r'(<card\s+[^>]*?/?>|</p>|<h[1-6][^>]*>|</h[1-6]>)', xml)
    for tok in tokens:
        if not tok:
            continue
        if tok.startswith('<card'):
            attrs = dict(re.findall(r'(\w+)="([^"]*)"', tok[6:-2] if tok.endswith('/>') else tok[6:-1]))
            cname = attrs.get('name', '')
            d = parse_card_value(attrs.get('value', ''))
            if cname == 'codeblock':
                code = d.get('code', '')
                out.append(f"\n```{d.get('mode','')}\n{code}\n```\n")
            elif cname == 'image':
                src = d.get('src', '')
                name = d.get('name', 'img')
                out.append(f"\n![{name}]({src})\n")
            elif cname == 'heading':
                lvl = d.get('level', 2)
                out.append(f"\n{'#'*(int(lvl)+1) if str(lvl).isdigit() else '##'} ")
            elif cname == 'textlink':
                href = d.get('href', '')
                out.append(f"[{d.get('title', href)}]({href})")
            elif cname in ('hr', 'divider'):
                out.append('\n---\n')
            elif cname == 'math':
                out.append(f"`${d.get('latex','')}`")
        elif tok.startswith('<h'):
            m = re.match(r'<h(\d)', tok)
            if m: out.append('\n' + '#'*int(m.group(1)) + ' ')
        elif tok.startswith('</p>'):
            out.append('\n')
        elif tok.startswith('<p') or tok.startswith('</h'):
            continue
        else:
            # 纯文本节点（span 的容器文本）
            txt = re.sub(r'<[^>]+>', '', tok)
            txt = html.unescape(txt)
            if txt.strip():
                out.append(txt.strip())
    md = ''.join(out)
    md = re.sub(r'\n{3,}', '\n\n', md)
    # heading 后无内容的（内容在 value 外的节点已被 text 处理）
    return md

if __name__ == '__main__':
    src = sys.argv[1]
    xml = open(src, encoding='utf-8').read()
    md = convert(xml)
    dst = sys.argv[2] if len(sys.argv) > 2 else re.sub(r'\.lake\.xml$', '.md', src)
    open(dst, 'w', encoding='utf-8').write(md)
    print(f'{dst}: {len(md)} chars')
