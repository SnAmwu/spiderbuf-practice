# coding=utf-8
# B1: books.toscrape 全站爬取（1000 书 × 50 页）
# 结构：article.product_pod；标题 h3/a/@title、价格 p.price_color（£符号需 utf-8）、星级 p.star-rating class 末词、库存 p.instock、链接 h3/a/@href（相对路径）
# 分页：catalogue/page-N.html 直到 404/无 pager
# 坑：价格 £ 在默认解码下乱码 → r.encoding='utf-8'

import csv
import requests
from lxml import etree

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36'}
BASE = 'https://books.toscrape.com/'

RATING = {'One': 1, 'Two': 2, 'Three': 3, 'Four': 4, 'Five': 5}
rows = []
page, empty_streak = 1, 0

while True:
    url = f'{BASE}catalogue/page-{page}.html'
    r = requests.get(url, headers=UA, timeout=20)
    if r.status_code != 200:
        break
    r.encoding = 'utf-8'
    root = etree.HTML(r.text)
    arts = root.xpath('//article[@class="product_pod"]')
    if not arts:
        break
    for art in arts:
        rows.append({
            'title': art.xpath('.//h3/a/@title')[0],
            'price': art.xpath('.//p[@class="price_color"]/text()')[0],
            'rating': RATING.get(art.xpath('.//p[contains(@class,"star-rating")]/@class')[0].split()[-1], 0),
            'stock': ' '.join(art.xpath('.//p[@class="instock availability"]/text()')).strip(),
            'url': BASE + 'catalogue/' + art.xpath('.//h3/a/@href')[0].replace('catalogue/', ''),
        })
    print(f'page {page}: {len(arts)} 本，累计 {len(rows)}')
    page += 1

with open('b1_books.csv', 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=['title', 'price', 'rating', 'stock', 'url'])
    w.writeheader()
    w.writerows(rows)

print(f'\n共 {len(rows)} 本图书，已保存 b1_books.csv')
