# coding=utf-8
# C03: 时间戳哈希签名+随机数防重放
# 签名公式（从参考实现逆向）：xorResult = page ^ timestamp；hash = md5(f'{xorResult}{timestamp}')
# POST JSON {random: 2000-10000 随机, timestamp, hash, xorResult} → JSON 数据（鸢尾花）
# 题目要求：sepal_width 列求和

import hashlib, random, time, json
import requests

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36',
      'Referer': 'https://spiderbuf.cn/challenges'}
URL = 'https://spiderbuf.cn/challenge/scraper-practice-c03'

def fetch_page(page):
    for attempt in range(4):
        timestamp = int(time.time())
        xorResult = page ^ timestamp
        hash_ = hashlib.md5(f'{xorResult}{timestamp}'.encode()).hexdigest()
        payload = {'random': random.randint(2000, 10000), 'timestamp': timestamp,
                   'hash': hash_, 'xorResult': xorResult}
        try:
            r = requests.post(URL, headers=UA, json=payload, timeout=35)
            if len(r.text) < 50:
                time.sleep(10)
                continue
            return r.json()
        except Exception:
            time.sleep(5)
    return None

all_rows = []
for page in range(1, 6):
    data = fetch_page(page)
    if not data:
        print(f'page {page} 失败')
        continue
    all_rows.extend(data)
    print(f'page {page}: {len(data)} 行')

total = sum(item['sepal_width'] for item in all_rows)
print(f'\n共 {len(all_rows)} 行，sepal_width 总和: {total}')

with open('c03_data.txt', 'w', encoding='utf-8') as f:
    f.write('sepal_width 总和=' + str(total) + '\n')
    for item in all_rows:
        f.write(json.dumps(item, ensure_ascii=False) + '\n')
print('已保存 c03_data.txt')
