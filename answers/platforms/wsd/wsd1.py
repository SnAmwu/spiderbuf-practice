# coding=utf-8
# WSD1: web-scraping.dev 电商产品站
# 结构：/products SSR 7 卡（h3 名称+price）+ JSON API /api/products 8 产品
import requests, json, time
from lxml import etree

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36'}

def fetch(url, n=3):
    for i in range(n):
        try:
            r = requests.get(url, headers=UA, timeout=25)
            if r.status_code == 200: return r
        except Exception: time.sleep(5)
    return None

r = fetch('https://www.web-scraping.dev/products')
root = etree.HTML(r.text)
rows = []
for card in root.xpath('//div[contains(@class,"product")]'):
    name = ' '.join(card.xpath('.//h3//text() | .//a//text()')).strip()[:40]
    price = card.xpath('.//*[contains(@class,"price")]/text()')
    desc = card.xpath('.//p/text()')
    rows.append((name, price[0].strip() if price else '', desc[0].strip()[:50] if desc else ''))

r2 = fetch('https://www.web-scraping.dev/api/products')
api_data = []
if r2:
    try: api_data = r2.json()
    except Exception: pass

with open('wsd1_products.txt', 'w', encoding='utf-8') as f:
    f.write('name|price|desc\n')
    for row in rows:
        f.write('|'.join(row) + '\n')
    if api_data and isinstance(api_data, list):
        f.write('\nAPI JSON:\n')
        for p in api_data:
            f.write(json.dumps(p, ensure_ascii=False) + '\n')
print(f'HTML 卡片: {len(rows)} | API 产品: {len(api_data)}')
