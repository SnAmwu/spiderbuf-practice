# coding=utf-8
# SC1 post-pagination: POST 表单翻页（form POST page=N + _token csrf）
import requests, re, time, json
from lxml import etree

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36'}
BASE = 'https://www.scrapingcourse.com'
s = requests.Session(); s.headers.update(UA)

# 1. GET 首页拿 _token
r = s.get(f'{BASE}/post-pagination', timeout=25)
root = etree.HTML(r.text)
csrf = root.xpath('//input[@name="_token"]/@value')[0]

# 2. POST 翻页采集（page=N）
all_names = []
page = 1
while True:
    r2 = s.post(f'{BASE}/post-pagination', data={'_token': csrf, 'page': page}, headers=UA, timeout=25)
    root2 = etree.HTML(r2.text)
    items = root2.xpath('//div[contains(@class,"product") or contains(@class,"card")]')
    if not items:
        break
    for c in items:
        name = ' '.join(c.xpath('.//h3//text() | .//h2//text() | .//a//text()')).strip()[:40]
        if name:
            all_names.append(name)
    # 看下一页按钮
    next_page = root2.xpath('//input[@name="page"]/@value')
    if not next_page:
        break
    new_page = int(next_page[0])
    if new_page <= page:
        break
    page = new_page
    time.sleep(0.5)

with open('sc1_post_products.txt', 'w', encoding='utf-8') as f:
    f.write('\n'.join(all_products))
print(f'post-pagination: {len(all_products)} 产品（{page} 页）')
