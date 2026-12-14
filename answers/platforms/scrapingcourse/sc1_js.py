# coding=utf-8
# SC1 js-pagination: htmx fragment 分页
# 首页 SSR=div.product-item（25 个）；fragment?page=N 也返回 div.product-item
# 页码按钮在 fragment 尾部（数字按钮 + Next）
import requests, re, time
from lxml import etree

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36'}
BASE = 'https://www.scrapingcourse.com'
s = requests.Session(); s.headers.update(UA)

def extract_products(root):
    names = []
    for c in root.xpath('//div[contains(@class,"product-item")] | //div[contains(@class,"product") and contains(@class,"card")]'):
        name = ' '.join(c.xpath('.//h3//text() | .//a//text()')).strip()[:40]
        if name:
            names.append(name)
    return names

# 1. 首页
r = s.get(f'{BASE}/js-pagination', timeout=25)
all_products = extract_products(etree.HTML(r.text))
print(f'首页: {len(all_products)} 产品')

# 2. fragment 翻页
page = 2
while page <= 12:
    rf = s.get(f'{BASE}/js-pagination/fragment?page={page}',
               headers={'HX-Request': 'true', 'Referer': f'{BASE}/js-pagination'}, timeout=25)
    froot = etree.HTML(rf.text)
    items = extract_products(froot)
    if not items:
        break
    all_products.extend(items)
    print(f'fragment p{page}: {len(items)} 个')
    page += 1

with open('sc1_js_products.txt', 'w', encoding='utf-8') as f:
    f.write('\n'.join(all_products))
print(f'js-pagination 共 {len(all_products)} 产品')
