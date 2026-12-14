# coding=utf-8
# N03: 限制访问频率不低于1秒
# 失败链：立即连发 → 第二个请求 403(空body) → 假设"频率限制" → sleep 1.2s 验证 200
# 20 页编号路径 /challenge/scraper-bypass-request-limit/<n>，每页 10 行

import time
import requests
from lxml import etree

headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.164 Safari/537.36',
           'Referer': 'https://spiderbuf.cn/'}
base = 'https://spiderbuf.cn/challenge/scraper-bypass-request-limit'

all_rows = []
headers_row = None
with open('n03_data.txt', 'w', encoding='utf-8') as f:
    for page in range(1, 21):
        if page > 1:
            time.sleep(1.2)  # 限频要求 ≥1s
        r = requests.get(f'{base}/{page}', headers=headers, timeout=20)
        r.raise_for_status()
        root = etree.HTML(r.text)
        if headers_row is None:
            headers_row = [th.xpath('string(.)').strip() for th in root.xpath('//table//thead//th')]
            f.write('|'.join(headers_row) + '\n')
        rows = []
        for tr in root.xpath('//table//tbody//tr'):
            tds = [td.xpath('string(.)').strip() for td in tr.xpath('./td')]
            if tds:
                rows.append(tds)
        all_rows.extend(rows)
        print(f'第 {page} 页: {len(rows)} 行')
        for row in rows:
            f.write('|'.join(row) + '\n')

print(f'\n共 {len(all_rows)} 行，已保存 n03_data.txt')
