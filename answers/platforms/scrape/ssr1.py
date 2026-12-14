# coding=utf-8
# ssr1: scrape.center SSR 服务端渲染（猫眼电影 Top100）
# 结构：el-card.item ×10/页 共10页；字段：
#   h2.m-b-sm=名称(中英)，button.category=类型，div.info 第1行=地区/时长、第2行=上映
#   p.score=评分，a[href=/detail/N]=详情页

import csv
import requests
from lxml import etree

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36'}
BASE = 'https://ssr1.scrape.center'

rows = []
for page in range(1, 11):
    r = requests.get(f'{BASE}/page/{page}', headers=UA, timeout=15)
    r.raise_for_status()
    root = etree.HTML(r.text)
    cards = root.xpath('//div[contains(@class,"el-card") and contains(@class,"item")]')
    for c in cards:
        name = ' '.join(c.xpath('.//h2/text()')).strip()
        categories = ','.join(c.xpath('.//button[contains(@class,"category")]//span/text()'))
        infos = [' '.join(div.xpath('./span/text()')).strip() for div in c.xpath('.//div[contains(@class,"info")]')]
        region = infos[0] if len(infos) > 0 else ''
        date = infos[1] if len(infos) > 1 else ''
        score = c.xpath('.//p[contains(@class,"score")]/text()')
        score = score[0].strip() if score else ''
        link = c.xpath('.//a[contains(@href,"/detail/")]/@href')
        rows.append({'name': name, 'categories': categories, 'region': region,
                     'date': date, 'score': score,
                     'detail': BASE + link[0] if link else ''})
    print(f'page {page}: {len(cards)} 部，累计 {len(rows)}')

with open('ssr1_movies.csv', 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=['name', 'categories', 'region', 'date', 'score', 'detail'])
    w.writeheader()
    w.writerows(rows)
print(f'\n共 {len(rows)} 部电影，已保存 ssr1_movies.csv')
