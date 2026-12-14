# coding=utf-8
# S06: 带iframe的页面源码分析及数据爬取
# 考点：数据在 iframe 内页，需先解析 iframe src 再请求内页
# 内页 td 数据有 <a>/<font> 嵌套，必须用 string(.) 提取

import requests
from lxml import etree

myheaders = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.164 Safari/537.36'}

# 1. 外层页面找 iframe
r = requests.get('https://spiderbuf.cn/challenge/scraping-iframe', headers=myheaders, timeout=20)
r.raise_for_status()
root = etree.HTML(r.text)
iframe_srcs = root.xpath('//iframe/@src')
print('iframe srcs:', iframe_srcs)

# 2. 请求内嵌页面
for src in iframe_srcs:
    inner_url = 'https://spiderbuf.cn' + src if src.startswith('/') else src
    ri = requests.get(inner_url, headers=myheaders, timeout=20)
    ri.raise_for_status()
    iroot = etree.HTML(ri.text)
    headers = [th.xpath('string(.)').strip() for th in iroot.xpath('//table//thead//th')]
    rows = []
    for tr in iroot.xpath('//table//tbody//tr'):
        tds = [td.xpath('string(.)').strip() for td in tr.xpath('./td')]
        if tds:
            rows.append(tds)

    print('|'.join(headers))
    with open('s06_data.txt', 'w', encoding='utf-8') as f:
        f.write('|'.join(headers) + '\n')
        for row in rows:
            print('|'.join(row))
            f.write('|'.join(row) + '\n')
    print(f'\n共 {len(rows)} 行数据，已保存到 s06_data.txt')
