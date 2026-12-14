# coding=utf-8
# login2: scrape.center Session+Cookies 模拟登录
# POST /login form {username, password} → sessionid cookie → 登录态翻页
# 100 部（10页×10）
import requests
from lxml import etree

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36'}
BASE = 'https://login2.scrape.center'
s = requests.Session(); s.headers.update(UA)
s.get(f'{BASE}/login', timeout=20)
r2 = s.post(f'{BASE}/login', data={'username': 'admin', 'password': 'admin'}, timeout=20, allow_redirects=True)

all_names = []
for page in range(1, 11):
    rp = s.get(f'{BASE}/' if page == 1 else f'{BASE}/page/{page}', timeout=15)
    np_ = etree.HTML(rp.text).xpath('//h2/text()')
    if not np_: break
    all_names.extend(np_)

with open('login2_movies.txt', 'w', encoding='utf-8') as f:
    for n in all_names:
        f.write(n.strip() + '\n')
print(f'共 {len(all_names)} 部（sessionid 登录态）')
