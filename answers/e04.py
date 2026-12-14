# coding=utf-8
# E04: 被屏蔽IP后使用代理服务器爬取页面
# 考点：1) 多次访问本 IP 会被封，需走代理；2) 分页有 trap 陷阱页（class="item trap"）不能点
# 解法：先正常访问（未封时直接抓），分页过滤掉 trap；被封则走代理重试
# 参考：作者答案用 47.122.65.254:8080 代理

import requests
from lxml import etree

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.164 Safari/537.36'}
base = 'https://spiderbuf.cn/challenge/block-ip-proxy'
proxies = {'http': 'http://47.122.65.254:8080', 'https': 'http://47.122.65.254:8080'}

def fetch(url, use_proxy=False):
    p = proxies if use_proxy else None
    r = requests.get(url, headers=UA, proxies=p, timeout=25)
    return r

# 第一次尝试直连
r = fetch(base)
print('direct status:', r.status_code)
if r.status_code != 200:
    print('IP 已被封，切换代理')
    r = fetch(base, use_proxy=True)
    print('proxy status:', r.status_code)
r.raise_for_status()

root = etree.HTML(r.text)
# 过滤 trap 陷阱页
items = root.xpath('//ul[@class="pagination"]/li/a[not(contains(@class,"trap"))]/@href')
print('有效分页:', len(items))

all_rows = []
headers = None
with open('e04_data.txt', 'w', encoding='utf-8') as f:
    for i, path in enumerate(items, 1):
        rp = fetch('https://spiderbuf.cn' + path)
        if rp.status_code != 200:
            rp = fetch('https://spiderbuf.cn' + path, use_proxy=True)
        rp.raise_for_status()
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
        print(f'第 {i} 页: {len(rows)} 行')
        for row in rows:
            f.write('|'.join(row) + '\n')

print(f'\n共 {len(all_rows)} 行数据，已保存到 e04_data.txt')
