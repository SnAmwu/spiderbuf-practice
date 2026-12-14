# coding=utf-8
# antispider1-5: scrape.center 反爬系列实测全部弱化/失效
# antispider2/5: SSR 直出（Element-UI 电影站翻页）
# antispider1/4: SPA /api/movie 裸 API（无 token 无限频）
# antispider3: SPA /api/book 裸 API（9040 本）
# 教训：先弱试再逆向——"antispider"系列的反爬强度已降级（可能平台维护后未恢复）
import requests, time

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36'}

# 1. SSR 系列（2/5）
from lxml import etree
def crawl_ssr(base, tag):
    s = requests.Session(); s.headers.update(UA)
    rows = []
    for page in range(1, 11):
        try:
            rp = s.get(f'{base}/page/{page}', timeout=20)
        except Exception:
            break
        root = etree.HTML(rp.text)
        cards = root.xpath('//div[contains(@class,"el-card") and contains(@class,"item")]')
        if not cards: break
        for c in cards:
            name = ' '.join(c.xpath('.//h2/text()')).strip()
            score = c.xpath('.//p[contains(@class,"score")]/text()')
            rows.append((name, score[0].strip() if score else ''))
    with open(f'{tag}_movies.txt', 'w', encoding='utf-8') as f:
        for n, s_ in rows:
            f.write(f'{n}|{s_}\n')
    print(f'{tag}: {len(rows)} 部')

crawl_ssr('https://antispider2.scrape.center', 'antispider2')
crawl_ssr('https://antispider5.scrape.center', 'antispider5')

# 2. SPA 系列（1/4 movie, 3 book）
def crawl_api(base, api, tag, total):
    s = requests.Session(); s.headers.update(UA)
    rows = []
    offset = 0
    while offset < total:
        r = s.get(f'{base}/api/{api}', params={'limit': 100, 'offset': offset}, timeout=20)
        d = r.json()
        results = d.get('results', [])
        if not results: break
        rows.extend(results)
        offset += len(results)
    with open(f'{tag}_data.txt', 'w', encoding='utf-8') as f:
        for item in rows:
            f.write(str(item.get('name')) + '\n')
    print(f'{tag}: {len(rows)} 条')

crawl_api('https://antispider1.scrape.center', 'movie', 'antispider1', 100)
crawl_api('https://antispider4.scrape.center', 'movie', 'antispider4', 100)
crawl_api('https://antispider3.scrape.center', 'book', 'antispider3', 9040)
