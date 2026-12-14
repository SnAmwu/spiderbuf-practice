# coding=utf-8
# C09: 浏览器指纹检测及爬虫 IP 封禁
# 破解（c09.min.js 只有 4.7KB 混淆，明文段落可读）：
# fp=getFingerprint()（canvas 指纹，需浏览器执行一次）
# t=cookie _token_c09；tt=时间戳
# s=HmacSHA256(f'{fp}{tt}{t}', key=t) hex
# POST {tt, s} + X-Client-Id: fp → JSON {code, volume,...} → (code^volume)/100 均值
# 注：fp 是 canvas 指纹每浏览器固定，浏览器跑一次获取后协议端可一直复用

import hmac, hashlib, json, time, requests

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36',
      'Referer': 'https://spiderbuf.cn/challenges'}
URL = 'https://spiderbuf.cn/challenge/scraper-practice-c09'
FP = '88711ff105e82d86325227b61e0fd0f0fdb42d747604b5d091e7747bf799ea60'  # canvas 指纹（本浏览器固定值）

s = requests.Session(); s.headers.update(UA)
r = None
for i in range(5):
    try:
        r = s.get(URL, timeout=35)
        if r.status_code == 200 and len(r.text) > 800: break
        time.sleep(12)
    except Exception: time.sleep(8)
token = s.cookies.get('_token_c09')
print('token:', token[:16], '...')

tt = int(time.time())
sig = hmac.new(token.encode(), f'{FP}{tt}{token}'.encode(), hashlib.sha256).hexdigest()
r2 = s.post(URL, json={'tt': tt, 's': sig},
            headers={**UA, 'X-Client-Id': FP, 'Content-Type': 'application/json',
                     'Referer': 'https://spiderbuf.cn/challenge/scraper-practice-c09'}, timeout=35)
print('POST:', r2.status_code)
try:
    data = r2.json()
    print('条数:', len(data))
    vals = [(int(item['code']) ^ int(item['monthly_search'])) / 100 for item in data] if data and 'code' in data[0] else None
    if vals is None:
        # 字段名自适应
        k1 = [k for k in data[0] if 'cpc' in k.lower() or 'code' in k.lower()][0]
        k2 = [k for k in data[0] if 'search' in k.lower() or 'volume' in k.lower()][0]
        vals = [(int(item[k1]) ^ int(item[k2])) / 100 for item in data]
    avg = round(sum(vals) / len(vals), 2)
    print('异或均值:', avg)
    with open('c09_data.txt', 'w', encoding='utf-8') as f:
        f.write(f'avg={avg}\n')
        for item in data:
            f.write(json.dumps(item, ensure_ascii=False) + '\n')
    print('已保存')
except Exception as e:
    print('非 JSON:', r2.text[:150])
