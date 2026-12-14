# coding=utf-8
# CT1: crawler-test.com 反爬特征集合
# 考点：mobile 检测（UA 判移动端给不同页）、编码、表格/链接陷阱
# 本题：①移动端 UA vs 桌面 UA 差异对比 ②首页测试分类全枚举
import requests, time
from lxml import etree

UA_D = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36'}
UA_M = {'User-Agent': 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1'}

def fetch(url, ua, n=3):
    for i in range(n):
        try:
            return requests.get(url, headers=ua, timeout=25)
        except Exception: time.sleep(5)
    return None

# 1. 桌面 vs 移动（同 URL 不同 UA）
url = 'https://www.crawler-test.com/mobile/dynamic'
rd = fetch(url, UA_D); rm = fetch(url, UA_M)
hd = etree.HTML(rd.text).xpath('string(//h1)').strip() if rd else ''
hm = etree.HTML(rm.text).xpath('string(//h1)').strip() if rm else ''
print(f'dynamic: 桌面 h1={hd[:40]!r} | 移动 h1={hm[:40]!r} | 差异={"有" if hd != hm else "无"}')

# 2. 首页全部测试分类
r = fetch('https://www.crawler-test.com/', UA_D)
root = etree.HTML(r.text)
cats = {}
for a in root.xpath('//a[@href]'):
    href = a.get('href', '')
    if href.startswith('/') and '/' in href[1:]:
        cat = href.split('/')[1]
        cats[cat] = cats.get(cat, 0) + 1

with open('ct1_results.txt', 'w', encoding='utf-8') as f:
    f.write(f'desktop_h1={hd}\nmobile_h1={hm}\n\n测试分类:\n')
    for c, n in sorted(cats.items(), key=lambda x: -x[1]):
        f.write(f'{c}: {n} 个测试页\n')
print(f'分类数: {len(cats)}，总测试页: {sum(cats.values())}')
print('top5:', sorted(cats.items(), key=lambda x: -x[1])[:5])
