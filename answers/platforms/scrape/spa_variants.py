# coding=utf-8
# spa3: 无页码翻页（实际 offset 照样可用）  spa4: 新闻索引（无限滚动 offset 翻页）
# spa2: 参数加密(401) 留下一轮 JS 逆向
import csv
import requests

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36'}

# ---- spa3 ----
rows = []
offset = 0
while True:
    r = requests.get('https://spa3.scrape.center/api/movie', params={'limit': 10, 'offset': offset}, headers=UA, timeout=15)
    d = r.json()
    results = d.get('results', [])
    if not results:
        break
    for m in results:
        rows.append({'id': m['id'], 'name': m['name'], 'score': m['score']})
    offset += len(results)
with open('spa3_movies.csv', 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=['id', 'name', 'score'])
    w.writeheader()
    w.writerows(rows)
print(f'spa3: {len(rows)} 部')

# ---- spa4 ----
rows4 = []
offset = 0
while offset < 200:  # 抽样前 200 条验证接口（总量 45 万）
    r = requests.get('https://spa4.scrape.center/api/news', params={'limit': 20, 'offset': offset}, headers=UA, timeout=15)
    d = r.json()
    results = d.get('results', [])
    if not results:
        break
    for n in results:
        rows4.append({'id': n['id'], 'title': n['title'], 'url': n.get('url', ''), 'code': n.get('code', '')})
    offset += len(results)
with open('spa4_news.csv', 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=['id', 'title', 'url', 'code'])
    w.writeheader()
    w.writerows(rows4)
print(f'spa4: {len(rows4)} 条新闻（抽样验证接口，全量45万可扩展）')
