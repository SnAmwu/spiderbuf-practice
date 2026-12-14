# coding=utf-8
# spa1: scrape.center SPA Ajax（无加密）
# API: GET /api/movie?limit=10&offset=N → JSON {count, results[]}
# 字段：id/name/alias/cover/categories/published_at/minute/score/regions

import csv, json
import requests

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36'}
API = 'https://spa1.scrape.center/api/movie'

rows = []
offset = 0
while True:
    r = requests.get(API, params={'limit': 10, 'offset': offset}, headers=UA, timeout=15)
    r.raise_for_status()
    d = r.json()
    results = d.get('results', [])
    if not results:
        break
    for m in results:
        rows.append({'id': m['id'], 'name': m['name'], 'alias': m['alias'],
                     'categories': ','.join(m['categories']), 'published_at': m['published_at'],
                     'minute': m['minute'], 'score': m['score'], 'regions': ','.join(m['regions'])})
    offset += len(results)
    print(f'offset {offset}/{d.get("count", "?")}')

with open('spa1_movies.csv', 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=['id', 'name', 'alias', 'categories', 'published_at', 'minute', 'score', 'regions'])
    w.writeheader()
    w.writerows(rows)
print(f'\n共 {len(rows)} 部电影，已保存 spa1_movies.csv')
