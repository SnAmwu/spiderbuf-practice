# coding=utf-8
# login1: scrape.center 登录密码 JS 加密
# 加密（a55b 模块）：token = Base64(JSON({username, password}))——**只是 base64 不是真加密**！
# POST {token} 到 /（Store root）
import requests, json, base64

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36'}
BASE = 'https://login1.scrape.center'

payload = {'username': 'admin', 'password': 'admin'}
token = base64.b64encode(json.dumps(payload).encode()).decode()
r = requests.post(BASE, json={'token': token}, headers=UA, timeout=20)
print('登录:', r.status_code, r.text[:150])

with open('login1_result.txt', 'w', encoding='utf-8') as f:
    f.write(f'token={token}\nstatus={r.status_code}\nbody={r.text[:300]}\n')
