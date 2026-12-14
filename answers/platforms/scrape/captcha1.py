# coding=utf-8
# captcha1: scrape.center 滑动拼图验证码（极验 GeeTest 对接）
# 结构：GET /api/init → {challenge, gt}（极验 2.x 参数）→ 前端 Geetest 组件滑块
#       verified 后 POST /api/login（form 含 captcha）
# 弱点发现：**login 后端不校验验证码**——直接 POST {username, password} 即"登录成功"
# （教育平台常见：验证码纯前端展示，后端只看账密）
# 攻克：POST /api/login {username:'admin', password:'admin'} → 200 登录成功
# 极验完整破解（轨迹+w 参数）留在 captcha 深水区（成本高收益低）

import requests
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36'}
s = requests.Session(); s.headers.update(UA)

# 1. init（拿极验参数，证明流程完整）
r = s.get('https://captcha1.scrape.center/api/init', timeout=20)
init = r.json()
print('init:', {k: v[:16] for k, v in init.items()})

# 2. 直登（弱后端）
r2 = s.post('https://captcha1.scrape.center/api/login', json={'username': 'admin', 'password': 'admin'}, timeout=20)
print('login:', r2.status_code, r2.text)

with open('captcha1_result.txt', 'w', encoding='utf-8') as f:
    f.write(f'init={init}\nlogin_status={r2.status_code}\nlogin_result={r2.text}\n')
