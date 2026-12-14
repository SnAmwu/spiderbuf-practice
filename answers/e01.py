# coding=utf-8
# E01: 用户名密码登录爬取后台数据
# 考点：登录表单 action=/challenge/<slug>/login method=post
# 表单里直接给了 value="admin" value="123456"（表单预填），解析 input 的 value 即可
# 登录成功后返回数据表格页

import requests
from lxml import etree

url = 'https://spiderbuf.cn/challenge/scraper-login-username-password'
myheaders = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.164 Safari/537.36'}

session = requests.Session()
session.headers.update(myheaders)

# 1. GET 登录页解析表单
r = session.get(url, timeout=20)
r.raise_for_status()
root = etree.HTML(r.text)
form = root.xpath('//form')[0]
action = form.get('action')
payload = {inp.get('name'): inp.get('value', '') for inp in form.xpath('.//input[@name]')}
print(f'action={action} payload={payload}')

# 2. POST 登录
login_url = 'https://spiderbuf.cn' + action
r2 = session.post(login_url, data=payload, timeout=20)
r2.raise_for_status()
print('login response:', r2.status_code, len(r2.text))
root2 = etree.HTML(r2.text)

headers = [th.xpath('string(.)').strip() for th in root2.xpath('//table//thead//th')]
rows = []
for tr in root2.xpath('//table//tbody//tr'):
    tds = [td.xpath('string(.)').strip() for td in tr.xpath('./td')]
    if tds:
        rows.append(tds)

if rows:
    print('|'.join(headers))
    with open('e01_data.txt', 'w', encoding='utf-8') as f:
        f.write('|'.join(headers) + '\n')
        for row in rows:
            print('|'.join(row))
            f.write('|'.join(row) + '\n')
    print(f'\n共 {len(rows)} 行数据，已保存到 e01_data.txt')
else:
    print('未拿到数据，页面片段:')
    print(''.join(root2.xpath('string(//main)'))[:300])
