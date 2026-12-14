# coding=utf-8
# E03: 无序号翻页
# 考点：分页链接是随机 hash 路径（/challenge/<slug>/<hex>），无法构造，只能解析页面上的分页链接逐一访问
# 解法：xpath 取 ul.pagination 下所有 a/@href，直接逐个 GET

import requests
from lxml import etree

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.164 Safari/537.36'}
base = 'https://spiderbuf.cn/challenge/scraping-random-pagination'

r = requests.get(base, headers=UA, timeout=20)
r.raise_for_status()
root = etree.HTML(r.text)
page_paths = root.xpath('//ul[@class="pagination"]//a/@href')

all_rows = []
headers = None
with open('e03_data.txt', 'w', encoding='utf-8') as f:
    for i, path in enumerate(page_paths, 1):
        url = 'https://spiderbuf.cn' + path
        rp = requests.get(url, headers=UA, timeout=20)
        proot = etree.HTML(rp.text)
        if headers is None:
            headers = [th.xpath('string(.)').strip() for th in proot.xpath('//table//thead//th')]
            f.write('|'.join(headers) + '\n')
        rows = []
        for tr in proot.xpath('//table//tbody//tr'):
            tds = [td.xpath('string(.)').strip() for td in tr.xpath('./td')]
            if tds:
                rows.append(tds)
        all_rows.extend(rows)
        print(f'第 {i} 页({path[-12:]}): {len(rows)} 行')
        for row in rows:
            f.write('|'.join(row) + '\n')

print(f'\n共 {len(all_rows)} 行数据，已保存到 e03_data.txt')
