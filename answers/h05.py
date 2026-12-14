# coding=utf-8
# H05: js逆向破解时间戳反爬
# 破解（从混淆 JS 还原）：ts=Date.now()/1000 截断秒 → md5(ts) → s=btoa(ts+','+md5)
# → fetch /challenge/javascript-reverse-timestamp/api/<s> → JSON 表格数据
# 混淆手法：obfuscator.io（base64 数组+轮转+代理函数），直接搜 fetch( 定位核心 3 行

import hashlib, base64, time, json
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

# 生成签名（还原 JS 逻辑）
ts = int(time.time())
md5 = hashlib.md5(str(ts).encode()).hexdigest()
s = base64.b64encode(f'{ts},{md5}'.encode()).decode()
print(f'ts={ts} md5={md5[:16]}... s={s[:24]}...')

r = fetch(f'https://spiderbuf.cn/challenge/javascript-reverse-timestamp/api/{s}')
r.raise_for_status()
data = r.json()
print('数据条数:', len(data))
print('首条:', data[0])

with open('h05_data.txt', 'w', encoding='utf-8') as f:
    f.write('id|ranking|passwd|time_to_crack_it|used_count|year\n')
    for item in data:
        line = f"{item.get('id')}|{item.get('ranking')}|{item.get('passwd')}|{item.get('time_to_crack_it')}|{item.get('used_count')}|{item.get('year')}"
        f.write(line + '\n')
print(f'共 {len(data)} 条，已保存 h05_data.txt')
