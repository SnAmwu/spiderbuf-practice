# coding=utf-8
# H06: 初识浏览器指纹：Selenium是如何被反爬的
# 表面考 Selenium 反检测（--disable-blink-features=AutomationControlled 等），
# 实际数据接口与 H05 完全同款：ts+md5+base64 签名 GET /api/<s>
# 策略选择：API 直连秒解 > Selenium 对抗渲染（指纹对抗留给线5 指纹站专项）

import hashlib, base64, time
import requests

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.164 Safari/537.36',
      'Referer': 'https://spiderbuf.cn/'}

def fetch(url, n=4):
    for i in range(n):
        try:
            return requests.get(url, headers=UA, timeout=35)
        except Exception:
            time.sleep(5)
    return None

ts = int(time.time())
md5 = hashlib.md5(str(ts).encode()).hexdigest()
s = base64.b64encode(f'{ts},{md5}'.encode()).decode()

r = fetch(f'https://spiderbuf.cn/challenge/selenium-fingerprint-anti-scraper/api/{s}')
r.raise_for_status()
data = r.json()

with open('h06_data.txt', 'w', encoding='utf-8') as f:
    f.write('ranking|passwd|time_to_crack_it|used_count|year\n')
    for item in data:
        line = f"{item.get('ranking')}|{item.get('passwd')}|{item.get('time_to_crack_it')}|{item.get('used_count')}|{item.get('year')}"
        f.write(line + '\n')
print(f'共 {len(data)} 条，已保存 h06_data.txt（API 直连，绕过 Selenium 指纹检测）')
