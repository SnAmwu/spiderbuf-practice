# coding=utf-8
# Q1: quotes.toscrape 登录+全站翻页
# 登录：GET /login 拿 csrf_token（Session 保持）→ POST /login（admin/admin 之外的默认演示账号 admin/12345678）
# 翻页：/page/N/ 直到无 next
# 字段：span.text（引文含开头引号）、small.author、a.tag（多值）

import csv
import requests
from lxml import etree

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36'}
BASE = 'https://quotes.toscrape.com'

s = requests.Session()
s.headers.update(UA)

# 1. 登录（站点默认演示凭据）
r = s.get(f'{BASE}/login', timeout=15)
token = etree.HTML(r.text).xpath('//input[@name="csrf_token"]/@value')[0]
r2 = s.post(f'{BASE}/login', data={'csrf_token': token, 'username': 'admin', 'password': '12345678'}, timeout=15)
# 登录成功标志：出现 logout 链接
logged_in = 'logout' in r2.text
print('登录:', '成功' if logged_in else '失败')

# 2. 全站翻页
rows = []
page = 1
while True:
    r3 = s.get(f'{BASE}/page/{page}/', timeout=15)
    if r3.status_code != 200:
        break
    root = etree.HTML(r3.text)
    quotes = root.xpath('//div[@class="quote"]')
    if not quotes:
        break
    for q in quotes:
        rows.append({
            'text': q.xpath('./span[@class="text"]/text()')[0].strip('“”'),
            'author': q.xpath('.//small[@class="author"]/text()')[0],
            'tags': ','.join(q.xpath('.//a[@class="tag"]/text()')),
        })
    print(f'page {page}: {len(quotes)} 条，累计 {len(rows)}')
    page += 1

with open('q1_quotes.csv', 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=['text', 'author', 'tags'])
    w.writeheader()
    w.writerows(rows)

print(f'\n共 {len(rows)} 条名言（已登录状态），已保存 q1_quotes.csv')
