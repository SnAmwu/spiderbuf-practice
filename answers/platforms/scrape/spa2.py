# coding=utf-8
# spa2: scrape.center SPA 参数加密（token 时效）
# 破解（webpack 模块 7d92）：
# ts=秒级时间戳
# sha1 = SHA1(f'{url},{offset},{ts}') hex（url 含 /api/movie，参数逗号拼接+ts 追加）
# token = b64(f'{sha1},{ts}')
# GET /api/movie?limit=10&offset=N&token=token → JSON
import hashlib, base64, time, requests, json

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36'}
API = 'https://spa2.scrape.center/api/movie'

def gen_token(url, offset):
    ts = str(int(time.time()))
    sha1 = hashlib.sha1(f'{url},{offset},{ts}'.encode()).hexdigest()
    return base64.b64encode(f'{sha1},{ts}'.encode()).decode()

rows = []
offset = 0
while True:
    token = gen_token('/api/movie', offset)
    r = requests.get(API, params={'limit': 10, 'offset': offset, 'token': token}, headers=UA, timeout=20)
    if r.status_code != 200:
        print('失败:', r.status_code, r.text[:80])
        break
    d = r.json()
    results = d.get('results', [])
    if not results:
        break
    rows.extend(results)
    print(f'offset {offset}: {len(results)} 条（token OK）')
    offset += len(results)
    if len(rows) >= 100:
        break

with open('spa2_movies.csv', 'w', encoding='utf-8') as f:
    f.write('id,name,alias,score\n')
    for m in rows:
        f.write(f"{m['id']},{m['name']},{m['alias']},{m['score']}\n")
print(f'共 {len(rows)} 部')
