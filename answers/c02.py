# coding=utf-8
# C02: 拖拽式滑块验证码反爬虫
# 失败链：①参考实现 Selenium 拖滑块——重且慢 ②直接抠 encryptedData 未命中
# ③根因：连续快速请求触发 UA 特征拦截页（161 字节"你已经被识别为网络爬虫"）
# 破解：滑块纯前端 UI 门，数据=JS const encryptedData="base64(JSON)" 20 条航班
# 防拦截：响应 <1000 字节视为拦截页，sleep 10 重试

import re, base64, json, time
import requests

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36',
      'Referer': 'https://spiderbuf.cn/challenges'}

def fetch(url, n=4):
    for i in range(n):
        try:
            r = requests.get(url, headers=UA, timeout=35)
            if len(r.text) < 1000:
                time.sleep(10)
                continue
            return r
        except Exception:
            time.sleep(5)
    return None

r = fetch('https://spiderbuf.cn/challenge/scraper-practice-c02')
r.raise_for_status()
m = re.search(r'const encryptedData = "([^"]+)"', r.text)
data = json.loads(base64.b64decode(m.group(1)).decode())
flights = data['flights']

with open('c02_data.txt', 'w', encoding='utf-8') as f:
    f.write('from|to|price\n')
    for fl in flights:
        f.write(f"{fl['from']}|{fl['to']}|{fl['price']}\n")
print(f'共 {len(flights)} 条航班数据，最低价 {min(f["price"] for f in flights)} 元（广州→珠海）')
