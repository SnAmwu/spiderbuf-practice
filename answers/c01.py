# coding=utf-8
# C01: Cookie 反爬（mnist 数据表）
# 流程：GET 挑战页 → Set-Cookie __cgf3t（Session 自动带）→ 访问 /challenge/<slug>/mnist 数据页
# 题目要求：pix1 列平均值四舍五入 2 位小数（提交到 /challenge/verify/<slug>）

import time, requests
from lxml import etree

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.164 Safari/537.36',
      'Referer': 'https://spiderbuf.cn/'}

s = requests.Session()
s.headers.update(UA)

def fetch(url, n=4):
    for i in range(n):
        try:
            return s.get(url, timeout=35)
        except Exception:
            time.sleep(5)
    return None

# 1. 挑战页拿 Cookie
r = fetch('https://spiderbuf.cn/challenge/scraper-practice-c01')
r.raise_for_status()
print('cookie:', dict(s.cookies))

# 2. 数据页
r2 = fetch('https://spiderbuf.cn/challenge/scraper-practice-c01/mnist')
r2.raise_for_status()
root = etree.HTML(r2.text)
trs = root.xpath('//tbody/tr')
print('数据行:', len(trs))

# 3. pix1 列均值（第 2 列）
pix1 = []
for tr in trs:
    tds = tr.xpath('./td')
    if len(tds) > 1:
        pix1.append(int(tds[1].text))
avg = round(sum(pix1) / len(pix1), 2)
print(f'pix1 均值: {avg}（{len(pix1)} 行）')

with open('c01_data.txt', 'w', encoding='utf-8') as f:
    f.write(f'rows={len(pix1)}\npix1_avg={avg}\n')
    f.write('pix1 列前 10 值: ' + ','.join(map(str, pix1[:10])) + '\n')
print('已保存 c01_data.txt')
