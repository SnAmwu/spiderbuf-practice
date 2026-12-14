# coding=utf-8
# login3: scrape.center JWT 模拟登录（FastAPI 风格）
# 失败链：①Bearer 前缀→401 ②/api/movie 404→app.js 找到 /api/book（图书站）
# 正解：Authorization: jwt <token>（小写 jwt 前缀）；9200 本全量
import requests

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36'}
BASE = 'https://login3.scrape.center'

s = requests.Session(); s.headers.update(UA)
r = s.post(f'{BASE}/api/login', json={'username': 'admin', 'password': 'admin'}, timeout=20)
token = r.json()['token']
auth = {**UA, 'Authorization': f'jwt {token}'}

rows = []
offset = 0
while offset < 9200:
    r2 = s.get(f'{BASE}/api/book', params={'limit': 100, 'offset': offset}, headers=auth, timeout=20)
    d = r2.json()
    results = d.get('results', [])
    if not results:
        break
    rows.extend(results)
    offset += len(results)

with open('login3_books.txt', 'w', encoding='utf-8') as f:
    f.write('id|name|authors\n')
    for b in rows:
        authors = ','.join(b.get('authors') or [])
        f.write(f"{b.get('id')}|{b.get('name')}|{authors}\n")
print(f'共 {len(rows)} 本图书（JWT jwt 前缀）')
