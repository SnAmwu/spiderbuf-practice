# coding=utf-8
# H02: 高分电影列表复杂页解析（仿豆瓣，xpath 高级）
# 失败链：①字段不在 <p> 在 <span> ②评分数字是 span 的 tail 兄弟文本节点（itertext 兜底也拿不到 tail 之外的顺序）
# 结构：h2 + div.col-xs-9 内每行 <span><span>导演</span>: <span>诺兰</span></span><br/>
# 评分行特殊：<span>豆瓣电影评分:</span> 8.9<br/> ← 值在 tail

import time, requests
from lxml import etree

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.164 Safari/537.36',
      'Referer': 'https://spiderbuf.cn/'}

def fetch(url, n=3):
    for i in range(n):
        try:
            return requests.get(url, headers=UA, timeout=30)
        except Exception:
            time.sleep(4)
    raise RuntimeError('fetch failed')

r = fetch('https://spiderbuf.cn/challenge/scraping-douban-movies-xpath-advanced')
r.raise_for_status()
root = etree.HTML(r.text)

KEYS = ['豆瓣电影评分', '导演', '编剧', '主演', '类型', '制片国家/地区', '语言', '上映日期', '片长', 'IMDb']
rows = []
for h2 in root.xpath('//h2'):
    title = ' '.join(h2.itertext()).strip()
    fl = {}
    info = h2.getparent().xpath('.//div[contains(@class,"col-xs-9")]')
    if info:
        for span in info[0].xpath('./span'):
            label = ' '.join(span.itertext()).strip()
            tail = (span.tail or '').strip()
            for key in KEYS:
                if label.startswith(key):
                    fl[key] = tail if key == '豆瓣电影评分' else label[len(key):].lstrip(' :　').strip()
                    break
    rows.append((title, fl))

with open('h02_data.txt', 'w', encoding='utf-8') as f:
    f.write('电影|评分|导演|主演|类型\n')
    for title, fl in rows:
        line = f"{title}|{fl.get('豆瓣电影评分','')}|{fl.get('导演','')}|{fl.get('主演','')[:50]}|{fl.get('类型','')}"
        f.write(line + '\n')
print(f'共 {len(rows)} 部电影（评分/导演/主演/类型全字段）')
