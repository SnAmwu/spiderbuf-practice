# coding=utf-8
# C06: 用户行为检测及模拟浏览器对抗
# 结构：页面 div.detail 固定数据（豆瓣评分 9.3）+ POST 签名接口拿 rating 列表
# 签名公式（混淆数组 base64 解码还原）：md5(f'{random}spiderbuf{timestamp}')
# POST JSON {random, signture(拼写如此), timestamp} → [{rating}, ...]
# 失败链：①403 限频拦截 → 15s 退避重试 ②混淆数组是 base64 双重编码 → 先 b64decode 数组项再找密钥要素

import re, base64, ast, hashlib, json, time, random
import requests
from lxml import etree

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36',
      'Referer': 'https://spiderbuf.cn/challenges'}
URL = 'https://spiderbuf.cn/challenge/scraper-practice-c06'

def fetch(url, method='get', n=6, **kw):
    for i in range(n):
        try:
            r = requests.request(method, url, headers=UA, timeout=35, **kw)
            if r.status_code == 200 and len(r.text) > 800:
                return r
            time.sleep(15)
        except Exception:
            time.sleep(8)
    return None

# 1. 固定部分：豆瓣评分
r = fetch(URL)
r.raise_for_status()
root = etree.HTML(r.text)
spans = root.xpath('//div[contains(@class,"detail")]//span')
total = 0.0
for s in spans:
    t = (s.text or '').strip()
    try:
        total += float(t)
        break  # 取第一个数值（9.3 豆瓣评分）
    except ValueError:
        continue
print(f'固定评分: {total}')

# 2. POST 签名接口（session 自动带 _asd2sdf99 cookie）
s = requests.Session()
s.headers.update(UA)
s.get(URL, timeout=35)
random_value = random.randint(1000, 9999)
timestamp = int(time.time())
sig = hashlib.md5(f'{random_value}spiderbuf{timestamp}'.encode()).hexdigest()
r2 = s.post(URL, json={'random': random_value, 'signture': sig, 'timestamp': timestamp}, timeout=35)
items = r2.json()
for item in items:
    total += float(item['rating'])
print(f'rating 条数: {len(items)}')
print(f'总分: {total:.2f}')

with open('c06_data.txt', 'w', encoding='utf-8') as f:
    f.write(f'total={total:.2f}\n')
    for item in items:
        f.write(json.dumps(item, ensure_ascii=False) + '\n')
print('已保存 c06_data.txt')
