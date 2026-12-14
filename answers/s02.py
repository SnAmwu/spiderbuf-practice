# coding=utf-8
# S02: http请求分析及头构造使用
# 考点：不带 UA 返回 403，需构造 User-Agent
# 数据页 = 挑战详情页本身（服务端渲染）

import requests
from lxml import etree

url = 'https://spiderbuf.cn/challenge/scraper-http-header'
myheaders = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.164 Safari/537.36'}

r = requests.get(url, headers=myheaders, timeout=20)
r.raise_for_status()

root = etree.HTML(r.text)
headers = [th.text.strip() for th in root.xpath('//table//thead//th')]
rows = []
for tr in root.xpath('//table//tbody//tr'):
    tds = [td.text.strip() if td.text else '' for td in tr.xpath('./td')]
    if tds:
        rows.append(tds)

print('|'.join(headers))
for row in rows:
    print('|'.join(row))

with open('s02_data.txt', 'w', encoding='utf-8') as f:
    f.write('|'.join(headers) + '\n')
    for row in rows:
        f.write('|'.join(row) + '\n')

print(f'\n共 {len(rows)} 行数据，已保存到 s02_data.txt')
