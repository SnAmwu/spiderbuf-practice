# coding=utf-8
# ST1: scrapethissite.com（5 门课程 + 250 国数据）
# 站点特性（失败链）：①证书链异常 → verify=False ②连接极慢（20s 超时常见）
# ③3 次重试仍可能全 None → 需 6 次+timeout=60+退避 10s ④table xpath 空手——
# 数据不是 <table> 是 div.country 卡片（h3.country-name+span.country-capital/population/area）
# 修正链：table→country 卡片类名定位（看原始 HTML 找 Andorra 所在结构）

import requests, urllib3, time
urllib3.disable_warnings()
from lxml import etree

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36'}

def fetch(url, n=6):
    for i in range(n):
        try:
            return requests.get(url, headers=UA, timeout=60, verify=False)
        except Exception:
            time.sleep(10)
    return None

def main():
    # 1. 课程列表
    r = fetch('https://www.scrapethissite.com/pages/')
    if r is None:
        print('课程页不可达'); return
    root = etree.HTML(r.text)
    titles = [' '.join(h.itertext()).strip() for h in root.xpath('//h3')]
    subpages = [l for l in root.xpath('//a[contains(@href,"/pages/")]/@href') if l != '/pages/']
    with open('st1_courses.txt', 'w', encoding='utf-8') as f:
        f.write('课程|子页\n')
        for t, p in zip(titles, subpages):
            f.write(f'{t}|{p}\n')

    # 2. simple 子站：250 国
    r2 = fetch('https://www.scrapethissite.com/pages/simple/')
    if r2 is None:
        print('国家页不可达'); return
    root2 = etree.HTML(r2.text)
    countries = []
    for c in root2.xpath('//div[contains(@class,"country")]'):
        name = ' '.join(c.xpath('.//h3[contains(@class,"country-name")]/text()')).strip()
        cap = c.xpath('.//span[contains(@class,"country-capital")]/text()')
        pop = c.xpath('.//span[contains(@class,"country-population")]/text()')
        area = c.xpath('.//span[contains(@class,"country-area")]/text()')
        if name:
            countries.append((name, cap[0] if cap else '', pop[0] if pop else '', area[0] if area else ''))
    with open('st1_countries.txt', 'w', encoding='utf-8') as f:
        f.write('country|capital|population|area\n')
        for row in countries:
            f.write('|'.join(row) + '\n')
    print(f'课程 {len(titles)} 门，国家 {len(countries)} 个')

if __name__ == '__main__':
    main()
