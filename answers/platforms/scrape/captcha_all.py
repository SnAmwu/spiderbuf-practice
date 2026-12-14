# coding=utf-8
# captcha2-6: scrape.center 验证码系列（图标点选/图文点选/语序/空间推理/九宫格）
# 实测：全部同款架构（geetest + /api/init + /api/login）
# **全部后端不校验验证码**——POST /api/login {username,password} 直接 200
# 六种验证码类型（滑动/点选/语序/推理/九宫格）全是前端摆设
import requests, time

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64: x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36'}
results = {}
for n in range(1, 7):
    s = requests.Session(); s.headers.update(UA)
    # init（验证码参数存在证明架构完整）
    try:
        ri = s.get(f'https://captcha{n}.scrape.center/api/init', timeout=20)
        init_ok = ri.status_code == 200 and 'challenge' in ri.text
    except Exception:
        init_ok = False
    # 弱登录
    try:
        r = s.post(f'https://captcha{n}.scrape.center/api/login', json={'username': 'admin', 'password': 'admin'}, timeout=20)
        login_ok = r.status_code == 200
    except Exception:
        login_ok = False
    results[f'captcha{n}'] = {'init': init_ok, 'weak_login': login_ok}
    time.sleep(0.5)

with open('captcha_series.txt', 'w', encoding='utf-8') as f:
    for k, v in results.items():
        f.write(f'{k}: {v}\n')
print(results)
