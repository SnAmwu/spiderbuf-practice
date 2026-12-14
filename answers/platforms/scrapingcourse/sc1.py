# coding=utf-8
# SC1: scrapingcourse.com 分页器×4 + CSRF（CF/Turnstile 部分留浏览器）
# 分页类型：query-pagination / offset-pagination / cursor-pagination / post-pagination / js-pagination
import requests, time, json
from lxml import etree

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64) x64) AppleWebKit/537.36'.replace(' x64)', '')}
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36'}
BASE = 'https://www.scrapingcourse.com'
s = requests.Session(); s.headers.update(UA)
results = {}

def fetch(path, n=3, **kw):
    for i in range(n):
        try:
            return s.get(BASE + path, timeout=25, **kw)
        except Exception:
            time.sleep(6)
    return None

# 1. query 分页（?page=N）
r = fetch('/query-pagination')
root = etree.HTML(r.text)
pages = root.xpath('//a[contains(@href,"page=")]/@href')
products_q = len(root.xpath('//div[contains(@class,"product") or contains(@class,"card")]'))
results['query'] = {'pages': len(set(pages)), 'first_page_products': products_q}

# 2. offset 分页（?offset=N）
r = fetch('/offset-pagination')
root = etree.HTML(r.text)
off_links = root.xpath('//a[contains(@href,"offset")]/@href')
results['offset'] = {'links': len(set(off_links))}

# 3. cursor 分页（?cursor=xxx）
r = fetch('/cursor-pagination')
root = etree.HTML(r.text)
cur_links = root.xpath('//a[contains(@href,"cursor")]/@href')
results['cursor'] = {'links': len(set(cur_links)), 'sample': list(set(cur_links))[:2]}

# 4. POST 分页（表单提交翻页）
r = fetch('/post-pagination')
root = etree.HTML(r.text)
forms = root.xpath('//form')
results['post'] = {'forms': len(forms), 'method': [f.get('method') for f in forms[:2]]}

# 5. js 分页
r = fetch('/js-pagination')
root = etree.HTML(r.text)
js_products = len(root.xpath('//div[contains(@class,"product") or contains(@class,"card")]'))
results['js'] = {'products_ssr': js_products}

# 全量采集 query 分页（代表题）
all_products = []
page = 1
while page <= 10:
    r = fetch(f'/query-pagination?page={page}')
    root = etree.HTML(r.text)
    items = root.xpath('//div[contains(@class,"product") or contains(@class,"card")]')
    if not items:
        break
    names = [' '.join(x.xpath('.//h3//text() | .//h2//text() | .//a//text()')).strip()[:40] for x in items]
    all_products.extend(n for n in names if n)
    page += 1

with open('sc1_data.txt', 'w', encoding='utf-8') as f:
    f.write(json.dumps(results, ensure_ascii=False, indent=1) + '\n\n产品:\n')
    for p in all_products:
        f.write(p + '\n')
print(json.dumps(results, ensure_ascii=False, indent=1))
print(f'query 分页产品: {len(all_products)}')
