# coding=utf-8
# spa5: 豆瓣图书大批量（无反爬，9040 本）
# API: /api/book?limit=100&offset=N（limit 上限测试过 100 可用）
import csv
import requests
from concurrent.futures import ThreadPoolExecutor, as_completed

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36'}
API = 'https://spa5.scrape.center/api/book'
TOTAL = 9040
PAGE = 100

def fetch_page(offset):
    r = requests.get(API, params={'limit': PAGE, 'offset': offset}, headers=UA, timeout=20)
    r.raise_for_status()
    return r.json().get('results', [])

rows = []
offsets = list(range(0, TOTAL, PAGE))
with ThreadPoolExecutor(max_workers=4) as ex:
    futs = {ex.submit(fetch_page, o): o for o in offsets}
    for fut in as_completed(futs):
        try:
            for b in fut.result():
                rows.append({'id': b.get('id'), 'name': b.get('name'),
                             'authors': ','.join(b.get('authors', [])),
                             'score': b.get('score', ''), 'price': b.get('price', '')})
        except Exception as e:
            print(f'offset {futs[fut]} err: {str(e)[:50]}')

rows.sort(key=lambda x: int(x['id']) if str(x['id']).isdigit() else 0)
with open('spa5_books.csv', 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=['id', 'name', 'authors', 'score', 'price'])
    w.writeheader()
    w.writerows(rows)
print(f'共 {len(rows)}/{TOTAL} 本图书，已保存 spa5_books.csv')
