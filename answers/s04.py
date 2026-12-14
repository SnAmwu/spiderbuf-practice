# coding=utf-8
# S04: 分页参数分析及翻页爬取
# 考点：?pageno=N 分页参数，逐页抓取合并

import requests
from lxml import etree

url = 'https://spiderbuf.cn/challenge/web-pagination-scraper'
myheaders = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.164 Safari/537.36'}

all_rows = []
headers = None
pageno = 1

while True:
    r = requests.get(url, params={'pageno': pageno}, headers=myheaders, timeout=20)
    r.raise_for_status()
    root = etree.HTML(r.text)
    if headers is None:
        headers = [th.xpath('string(.)').strip() for th in root.xpath('//table//thead//th')]
    rows = []
    for tr in root.xpath('//table//tbody//tr'):
        tds = [td.xpath('string(.)').strip() for td in tr.xpath('./td')]
        if tds:
            rows.append(tds)
    if not rows:
        break
    all_rows.extend(rows)
    print(f'第 {pageno} 页: {len(rows)} 行')
    # 检查是否还有下一页
    page_links = root.xpath('//a[contains(@href,"pageno")]/@href')
    max_page = max(int(l.split('=')[1]) for l in page_links) if page_links else 1
    if pageno >= max_page:
        break
    pageno += 1

print()
print('|'.join(headers))
with open('s04_data.txt', 'w', encoding='utf-8') as f:
    f.write('|'.join(headers) + '\n')
    for row in all_rows:
        print('|'.join(row))
        f.write('|'.join(row) + '\n')

print(f'\n共 {len(all_rows)} 行数据，已保存到 s04_data.txt')
