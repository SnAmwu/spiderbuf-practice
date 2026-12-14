# coding=utf-8
# ssr2/ssr3/ssr4: ssr1 的三个变体（同结构不同网络层反爬）
# ssr2: 证书无效 → verify=False + urllib3 警告关闭
# ssr3: HTTP Basic Auth → auth=('admin','admin')
# ssr4: 每响应 5s 延迟 → timeout=15+，共10页约1分钟

import csv, warnings
import requests
from lxml import etree
warnings.filterwarnings('ignore')  # InsecureRequestWarning

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36'}

def parse_cards(html):
    root = etree.HTML(html)
    cards = root.xpath('//div[contains(@class,"el-card") and contains(@class,"item")]')
    rows = []
    for c in cards:
        name = ' '.join(c.xpath('.//h2/text()')).strip()
        categories = ','.join(c.xpath('.//button[contains(@class,"category")]//span/text()'))
        infos = [' '.join(div.xpath('./span/text()')).strip() for div in c.xpath('.//div[contains(@class,"info")]')]
        score = c.xpath('.//p[contains(@class,"score")]/text()')
        rows.append({'name': name, 'categories': categories,
                     'region': infos[0] if infos else '', 'date': infos[1] if len(infos) > 1 else '',
                     'score': score[0].strip() if score else ''})
    return rows

CONFIGS = {
    'ssr2': {'base': 'https://ssr2.scrape.center', 'verify': False},
    'ssr3': {'base': 'https://ssr3.scrape.center', 'auth': ('admin', 'admin')},
    'ssr4': {'base': 'https://ssr4.scrape.center', 'timeout': 20},
}

for site, cfg in CONFIGS.items():
    base = cfg.pop('base')
    verify = cfg.pop('verify', True)
    auth = cfg.pop('auth', None)
    timeout = cfg.pop('timeout', 15)
    rows = []
    for page in range(1, 11):
        try:
            r = requests.get(f'{base}/page/{page}', headers=UA, auth=auth, timeout=timeout, verify=verify)
            rows.extend(parse_cards(r.text))
        except Exception as e:
            print(f'{site} page {page} err: {str(e)[:60]}')
            break
    ok = len(rows)
    print(f'{site}: {ok} 部电影')
    if ok:
        with open(f'{site}_movies.csv', 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, fieldnames=['name', 'categories', 'region', 'date', 'score'])
            w.writeheader()
            w.writerows(rows)
        print(f'  样例: {rows[0]["name"][:30]} | {rows[0]["score"]}')
