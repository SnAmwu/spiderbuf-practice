# coding=utf-8
# C07: 服务端 Token 及 API 参数签名（新版）
# 失败链：①照参考实现（固定 key+md5(token+ts+key)）→"识别为爬虫:请求参数"
# ②读新版 c07.min.js 混淆代码定位 md5 调用 → 发现三处变更：
#   key=前端随机生成 32 位（非固定）；公式=md5(timestamp+token+key)（顺序变了）；
#   cookie 由 document.cookie 设置（session 自动带）
# 复刻：随机 key → md5 → cookie → POST {key, token, timestamp} → 10 条关键词数据
# 数据：(cpc_usd ^ monthly_search_volume)/100 均值 = 33.36

import hashlib, json, random, string, time
import requests
from lxml import etree

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36',
      'Referer': 'https://spiderbuf.cn/challenges'}
URL = 'https://spiderbuf.cn/challenge/scraper-practice-c07'

s = requests.Session(); s.headers.update(UA)
r = None
for i in range(5):
    try:
        r = s.get(URL, timeout=35)
        if r.status_code == 200 and len(r.text) > 800: break
        time.sleep(12)
    except Exception: time.sleep(8)
r.raise_for_status()
token = etree.HTML(r.text).xpath('//input[@id="token"]/@value')[0]

key = ''.join(random.choices(string.ascii_letters + string.digits, k=32))
timestamp = int(time.time())
md5_ = hashlib.md5(f'{timestamp}{token}{key}'.encode()).hexdigest()
s.cookies.set('_asd2sdf99', md5_)
r2 = s.post(URL, json={'key': key, 'token': token, 'timestamp': timestamp}, timeout=35)
data = r2.json()

cpc = [(int(item['cpc_usd']) ^ int(item['monthly_search_volume'])) / 100 for item in data]
avg = round(sum(cpc) / len(cpc), 2)
print(f'共 {len(data)} 条关键词，异或均值 {avg}')

with open('c07_data.txt', 'w', encoding='utf-8') as f:
    f.write(f'avg={avg}\n')
    for item in data:
        f.write(json.dumps(item, ensure_ascii=False) + '\n')
