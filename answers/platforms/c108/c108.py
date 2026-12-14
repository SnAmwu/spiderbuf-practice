# coding=utf-8
# C108: practice.scrapingcentral.com（Catalog108）
# 官方称未全交付——做可用部分：static 系列（tables/pagination/forms）
# 本题：tables/simple + pagination/numbered 两个代表题
import requests, time, json
from lxml import etree

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36'}
BASE = 'https://practice.scrapingcentral.com'

def fetch(path):
    for i in range(3):
        try:
            return requests.get(BASE + path, headers=UA, timeout=30)
        except Exception: time.sleep(6)
    return None

results = {}

# 1. tables/simple
r = fetch('/challenges/static/tables/simple')
if r:
    root = etree.HTML(r.text)
    rows = root.xpath('//table//tbody//tr')
    results['tables_simple'] = len(rows)
    if rows:
        with open('c108_tables.txt', 'w', encoding='utf-8') as f:
            for tr in rows[:20]:
                f.write('|'.join(td.xpath('string(.)').strip() for td in tr.xpath('./td')) + '\n')

# 2. pagination/numbered
r = fetch('/challenges/static/pagination/numbered')
if r:
    root = etree.HTML(r.text)
    rows = root.xpath('//table//tbody//tr')
    pages = root.xpath('//a[contains(@href,"page")]/@href')
    results['pagination_numbered'] = {'rows': len(rows), 'pages': len(set(pages))}
    # 翻页采集前 3 页
    all_rows = len(rows)
    for p in sorted(set(pages))[:2]:
        r2 = fetch(p if p.startswith('/') else '/' + p)
        if r2:
            all_rows += len(etree.HTML(r2.text).xpath('//table//tbody//tr'))
    results['pagination_3pages_rows'] = all_rows

with open('c108_results.txt', 'w', encoding='utf-8') as f:
    json.dump(results, f, ensure_ascii=False, indent=1)
print(results)
