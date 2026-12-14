# coding=utf-8
# spa6: scrape.center SPA 源码混淆版
# 失败链：①复用 spa2 公式（url,offset 两参）→ 401
# ②读 index chunk 调用处：genToken(url)——**只传一参（url）**！
# 正解：token = b64(SHA1(f'{url},{ts}') + ',' + ts)——两元
# 教训：同系列站加密可能微调（参数个数变了），调用处实参必须核对

import hashlib, base64, time, requests

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36'}
API = 'https://spa6.scrape.center/api/movie'

def gen_token(url):
    ts = str(int(time.time()))
    sha1 = hashlib.sha1(f'{url},{ts}'.encode()).hexdigest()
    return base64.b64encode(f'{sha1},{ts}'.encode()).decode()

rows = []
offset = 0
while offset < 100:
    token = gen_token('/api/movie')
    r = requests.get(API, params={'limit': 10, 'offset': offset, 'token': token}, headers=UA, timeout=20)
    if r.status_code != 200:
        break
    d = r.json()
    results = d.get('results', [])
    if not results:
        break
    rows.extend(results)
    offset += len(results)

with open('spa6_movies.csv', 'w', encoding='utf-8') as f:
    f.write('id,name,alias,score\n')
    for m in rows:
        f.write(f"{m['id']},{m['name']},{m['alias']},{m['score']}\n")
print(f'共 {len(rows)} 部')
