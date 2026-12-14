# coding=utf-8
# MS1: magicscraper.app demo 13 个练习页
# 核心：/demo/shadow（Shadow DOM）+ /demo/catalogue（2000行40页）+ /demo/table（五表分页）+ /demo/awkward（十层链）
# 本题：全页面清单+shadow 页攻克（Shadow DOM 在 SSR 源码里=delegates 反序列化或内联）
import requests, time, json
from lxml import etree

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36'}
BASE = 'https://magicscraper.app'
PAGES = ['/demo/', '/demo/catalogue', '/demo/table', '/demo/scroll', '/demo/awkward', '/demo/shadow', '/demo/iframe', '/demo/feed', '/demo/reviews', '/demo/stock', '/demo/returns']

results = {}
for p in PAGES:
    try:
        r = requests.get(BASE + p, headers=UA, timeout=25)
        root = etree.HTML(r.text)
        # 表格行/产品卡计数
        rows = len(root.xpath('//table//tbody//tr | //tr[@class]'))
        # shadow host 元素
        shadow_hosts = len(root.xpath('//*[@id and contains(@class,"shadow") or self::custom-element]'))
        title = (root.xpath('string(//title)') or '')[:40]
        results[p] = {'status': r.status_code, 'rows': rows, 'title': title}
    except Exception as e:
        results[p] = {'err': str(e)[:30]}
    time.sleep(0.5)

# Shadow 页深挖：看 HTML 里 shadow DOM 结构
r = requests.get(f'{BASE}/demo/shadow', headers=UA, timeout=25)
shadow_html_len = len(r.text)
results['shadow_page_len'] = shadow_html_len

with open('ms1_results.txt', 'w', encoding='utf-8') as f:
    json.dump(results, f, ensure_ascii=False, indent=1)
print(f'页面数: {len(results)}')
for p, v in list(results.items())[:6]:
    print(p, '->', v.get('status'), 'rows:', v.get('rows'))
