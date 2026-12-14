# coding=utf-8
# S03: lxml进阶语法
# 考点：td 内含嵌套元素（span），td.text 只取首个文本节点会漏数据
# 解法：用 td.xpath('string(.)') 取整个 td 的全部文本

import requests
from lxml import etree

url = 'https://spiderbuf.cn/challenge/lxml-xpath-advanced'
myheaders = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.164 Safari/537.36'}

r = requests.get(url, headers=myheaders, timeout=20)
r.raise_for_status()

root = etree.HTML(r.text)
headers = [th.xpath('string(.))').strip() if False else th.xpath('string(.)').strip() for th in root.xpath('//table//thead//th')]
rows = []
for tr in root.xpath('//table//tbody//tr'):
    tds = [td.xpath('string(.)').strip() for td in tr.xpath('./td')]
    if tds:
        rows.append(tds)

print('|'.join(headers))
for row in rows:
    print('|'.join(row))

with open('s03_data.txt', 'w', encoding='utf-8') as f:
    f.write('|'.join(headers) + '\n')
    for row in rows:
        f.write('|'.join(row) + '\n')

print(f'\n共 {len(rows)} 行数据，已保存到 s03_data.txt')
