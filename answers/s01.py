# coding=utf-8
# S01: requests库及lxml库入门
# 目标：爬取设备信息表格数据
# 数据源：挑战详情页本身就是数据页（服务端渲染表格）

import requests
from lxml import etree

url = 'https://spiderbuf.cn/challenge/requests-lxml-for-scraping-beginner'
r = requests.get(url, timeout=20)
r.raise_for_status()

root = etree.HTML(r.text)
# 表头
headers = [th.text.strip() for th in root.xpath('//table//thead//th')]
# 数据行
rows = []
for tr in root.xpath('//table//tbody//tr'):
    tds = [td.text.strip() if td.text else '' for td in tr.xpath('./td')]
    if tds:
        rows.append(tds)

print('|'.join(headers))
for row in rows:
    print('|'.join(row))

with open('s01_data.txt', 'w', encoding='utf-8') as f:
    f.write('|'.join(headers) + '\n')
    for row in rows:
        f.write('|'.join(row) + '\n')

print(f'\n共 {len(rows)} 行数据，已保存到 s01_data.txt')
