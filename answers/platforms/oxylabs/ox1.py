# coding=utf-8
# OX1: sandbox.oxylabs.io 电商+分页
# 结构：Emotion CSS（styled-components 风格）产品卡：div.product-card > a.card-header
# 标题/价格在嵌套 span。分页 ?page=N
import requests, time
from lxml import etree

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64: x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36'}

rows = []
for page in range(1, 6):
    r = None
    for i in range(3):
        try:
            r = requests.get(f'https://sandbox.oxylabs.io/products?page={page}', headers=UA, timeout=25)
            break
        except Exception: time.sleep(5)
    if r is None: break
    root = etree.HTML(r.text)
    cards = root.xpath('//div[contains(@class,"product-card")]')
    if not cards: break
    for c in cards:
        # 标题在 card-header 下层 h4/h3 或 span
        title = ' '.join(c.xpath('.//h4//text() | .//h3//text() | .//a//text()')).strip()[:50]
        price = ' '.join(c.xpath('.//div[contains(@class,"price") or contains(@class,"e1") ]//text()')).strip()
        # fallback: 全文本找 $ 数字
        if not price:
            import re
            m = re.search(r'\$[\d.]+', ' '.join(c.itertext()))
            price = m.group(0) if m else ''
        if title:
            rows.append((title, price))
    print(f'page {page}: {len(cards)} 卡')

with open('ox1_products.txt', 'w', encoding='utf-8') as f:
    f.write('title|price\n')
    for t, p in rows:
        f.write(f'{t}|{p}\n')
print(f'共 {len(rows)} 个产品')
