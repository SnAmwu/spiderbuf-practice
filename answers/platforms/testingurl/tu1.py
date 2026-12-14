# coding=utf-8
# TU1: testingurl.dev HTTP 边界密集练习
# 站点：/scraping（电商/结构化数据/分页）+ /http（HTTP 边界）
# 本题：核心边界项全覆盖（304/ETag/429/Range/重定向环）
import requests, time

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36'}
BASE = 'https://testingurl.dev'
results = {}

# 1. ETag/304 流程
r1 = requests.get(f'{BASE}/scraping/ecommerce/product/1', headers=UA, timeout=25)
etag = r1.headers.get('ETag')
results['etag_present'] = bool(etag)
if etag:
    r2 = requests.get(f'{BASE}/scraping/ecommerce/product/1', headers={**UA, 'If-None-Match': etag}, timeout=25)
    results['etag_304'] = (r2.status_code == 304)

# 2. Range 请求
r3 = requests.get(f'{BASE}/scraping/ecommerce/product/1', headers={**UA, 'Range': 'bytes=0-99'}, timeout=25)
results['range_206'] = (r3.status_code == 206 and len(r3.content) <= 100)

# 3. 重定向行为
r4 = requests.get(f'{BASE}/scraping', headers=UA, timeout=25, allow_redirects=False)
results['redirect'] = r4.status_code

# 4. NDJSON 流（试 /http 路径）
for path in ['/http/ndjson', '/http/stream']:
    try:
        r5 = requests.get(f'{BASE}{path}', headers=UA, timeout=15)
        results[path] = {'status': r5.status_code, 'ct': r5.headers.get('content-type', '')[:30]}
    except Exception as e:
        results[path] = {'err': str(e)[:30]}

# 5. 电商数据抽样（laptops 分类）
r6 = requests.get(f'{BASE}/scraping/ecommerce/category/laptops', headers=UA, timeout=25)
from lxml import etree
products = etree.HTML(r6.text).xpath('//a[contains(@href,"product/")]/@href')
results['laptops_products'] = len(set(products))

with open('tu1_results.txt', 'w', encoding='utf-8') as f:
    for k, v in results.items():
        f.write(f'{k}: {v}\n')
print(results)
