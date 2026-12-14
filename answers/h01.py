# coding=utf-8
# H01: CSS样式偏移混淆（spiderbuf）
# 原理：字符包在 <i style="width:Wpx; left:Npx">，真实位置 = DOM索引 + round(left/width)
# 失败链：①参考答案"swap前两位"是旧版规律 ②left/width 整除丢小数(10/14=0) → round() 修复
# ③纯文本 p（无 i 节点）decode 返回空 → 加 itertext 分支
# 验证：台积电36900/京东9010/平安8910 与 E01 胡润榜一致；排名 CEO 行业全取

import re, time, requests
from lxml import etree

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.164 Safari/537.36',
      'Referer': 'https://spiderbuf.cn/'}

def fetch(url, n=3):
    for i in range(n):
        try:
            return requests.get(url, headers=UA, timeout=30)
        except Exception:
            time.sleep(4)
    raise RuntimeError(f'fetch {url} failed')

def decode_spans(el):
    nodes = el.xpath('./i | ./span')
    if not nodes:
        return ' '.join(el.itertext()).strip()
    chars = []
    for idx, node in enumerate(nodes):
        text = ''.join(node.itertext()).strip()
        style = node.get('style', '')
        w = re.search(r'width:\s*(\d+)px', style)
        width = int(w.group(1)) if w else 32
        m = re.search(r'left:\s*(-?\d+)px', style)
        offset = round(int(m.group(1)) / width) if m else 0
        chars.append((idx + offset, text))
    chars.sort(key=lambda x: x[0])
    return ''.join(t for _, t in chars)

def get_field(p, key):
    label = ''.join(p.xpath('./text()')).strip()
    if not label.startswith(key):
        return None
    val = decode_spans(p)
    prefix = label[:len(key) + 1]
    return val.replace(prefix, '', 1).strip()

r = fetch('https://spiderbuf.cn/challenge/scraping-css-confuse-offset')
r.raise_for_status()
root = etree.HTML(r.text)

results = []
for h2 in root.xpath('//h2'):
    name = decode_spans(h2)
    fl = {}
    for p in h2.getparent().xpath('.//p'):
        for key in ['排名', '企业估值(亿元)', 'CEO', '行业']:
            v = get_field(p, key)
            if v is not None:
                fl[key] = v
    results.append((name, fl))

with open('h01_data.txt', 'w', encoding='utf-8') as f:
    f.write('企业|排名|估值|CEO|行业\n')
    for name, fl in results:
        line = f"{name}|{fl.get('排名','')}|{fl.get('企业估值(亿元)','')}|{fl.get('CEO','')}|{fl.get('行业','')}"
        print(line)
        f.write(line + '\n')
print(f'共 {len(results)} 家')
