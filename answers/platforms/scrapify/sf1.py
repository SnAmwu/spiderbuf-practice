# coding=utf-8
# SF1: scrapifydatalabs.com playground 综合练习场
# 页面：static-products/html-tables/js-rendered/pagination/nestly/careermesh/directory/ecommerce
# 本题：核心 4 页数据采集
import requests, time, json
from lxml import etree

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36'}
BASE = 'https://scrapifydatalabs.com'

def fetch(path):
    for i in range(3):
        try:
            return requests.get(BASE + path, headers=UA, timeout=30)
        except Exception: time.sleep(5)
    return None

results = {}

# 1. static-products
r = fetch('/playground/static-products')
if r:
    root = etree.HTML(r.text)
    cards = root.xpath('//div[contains(@class,"product") or contains(@class,"card")]')
    results['static_products'] = len(cards)

# 2. html-tables
r = fetch('/playground/html-tables')
if r:
    root = etree.HTML(r.text)
    tables = root.xpath('//table')
    rows = root.xpath('//table//tbody//tr')
    results['html_tables'] = {'tables': len(tables), 'rows': len(rows)}
    # 存第一表数据
    if rows:
        with open('sf1_tables.txt', 'w', encoding='utf-8') as f:
            for tr in tables[0].xpath('.//tr'):
                f.write('|'.join(td.xpath('string(.))').strip() for td in tr.xpath('./td|./th')) + '\n')

# 3. pagination
r = fetch('/playground/pagination/')
if r:
    root = etree.HTML(r.text)
    page_links = root.xpath('//a[contains(@href,"page")]/@href')
    results['pagination'] = len(set(page_links))

# 4. js-rendered（SPA 空壳预期）
r = fetch('/playground/js-rendered')
if r:
    results['js_rendered_len'] = len(r.text)

with open('sf1_results.txt', 'w', encoding='utf-8') as f:
    json.dump(results, f, ensure_ascii=False, indent=1)
print(results)
