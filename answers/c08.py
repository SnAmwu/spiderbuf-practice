# coding=utf-8
# C08: Selenium高级对抗及浏览器Hook反调试（金融数据）
# 失败链：①照参考实现（perf_counter*1000 整数毫秒）→被拦"请求参数"
# ②读混淆 JS 发现反 Selenium 陷阱（遍历 window 找 cdc_ 特征改签名——requests 无此问题）
# ③字符串表是自定义加密无法静态解码 → **转 browser-use 拿真实签名样本**：
#   t=秒时间戳 s=b64(performance.now()) sig=HMAC-SHA256(URL, salt+ts) b64
# ④样本复刻：salt=b64('%.13f' % perf_counter)（13 位小数模拟 now()）→ 200
# ⑤解密：d 字段 AES-CBC（key=sig[:16]，IV=cipher[:16]）→ 10 条金融数据
# 均值 322.76（与浏览器渲染值一致交叉验证✓）

import time, base64, hmac, hashlib, json
import requests
from Crypto.Cipher import AES

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36',
      'Referer': 'https://spiderbuf.cn/challenge/scraper-practice-c08'}
URL = 'https://spiderbuf.cn/challenge/scraper-practice-c08'

s = requests.Session(); s.headers.update(UA)
s.get(URL, timeout=35)

ts = int(time.time())
salt = base64.b64encode(f'{time.perf_counter():.13f}'.encode()).decode()
digest = hmac.new(URL.encode(), (salt + str(ts)).encode(), hashlib.sha256).digest()
sig = base64.b64encode(digest).decode()

r = s.get(URL + '/api', params={'t': str(ts), 's': salt, 'sig': sig}, timeout=35)
result = r.json()

key = sig[:16].encode()
data = base64.b64decode(result['d'])
dec = AES.new(key, AES.MODE_CBC, data[:16]).decrypt(data[16:])
raw = dec[:-dec[-1]].decode('utf-8')
items = json.loads(raw)

prices = [item['price'] for item in items]
avg = round(sum(prices) / len(prices), 2)
print(f'共 {len(items)} 条金融数据，price 均值 {avg}')

with open('c08_data.txt', 'w', encoding='utf-8') as f:
    f.write(f'avg={avg}\n')
    for item in items:
        f.write(json.dumps(item, ensure_ascii=False) + '\n')
