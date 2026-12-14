# coding=utf-8
# SP2: simpleprog practice 综合练习
# 站点结构（/practice）：products（电商）/jobs（职位）/feed（流+CSRF）/api/limited（429+Retry-After）/
# api/flaky（随机失败）/tables（多表）/login
# 本题完成：①api/limited 429+Retry-After 处理 ②flaky 随机失败重试 ③products 列表+详情
import requests, time, json
from lxml import etree

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64) x64) AppleWebKit/537.36'.replace(' x64)', ''),
      'Accept': 'application/json, text/html'}
s = requests.Session()
s.headers.update({'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36'})

# 1. api/limited：429 + Retry-After
results = {}
for page in [1, 2]:
    r = s.get(f'https://simpleprog.com/practice/api/limited?page={page}', timeout=20)
    if r.status_code == 429:
        wait = int(r.headers.get('Retry-After', 1))
        time.sleep(wait + 0.5)
        r = s.get(f'https://simpleprog.com/practice/api/limited?page={page}', timeout=20)
    results[f'limited_p{page}'] = {'status': r.status_code, 'retry_after': r.headers.get('Retry-After'), 'len': len(r.text)}

# 2. api/flaky：随机失败重试
ok = None
for attempt in range(5):
    r2 = s.get('https://simpleprog.com/practice/api/flaky/1', timeout=20)
    if r2.status_code == 200:
        ok = r2
        break
    time.sleep(1)
results['flaky'] = {'status': ok.status_code if ok else 'FAIL', 'attempts': attempt + 1}

# 3. products 列表+一个详情
r3 = s.get('https://simpleprog.com/practice/products', timeout=20)
root = etree.HTML(r3.text)
items = root.xpath('//a[contains(@href,"/practice/products/")]/@href')
items = [i for i in set(items) if i.count('/') == 3]
r4 = s.get('https://simpleprog.com' + items[0], timeout=20) if items else None
name = etree.HTML(r4.text).xpath('string(//h1)').strip() if r4 else ''
results['products'] = {'count': len(items), 'first': name}

with open('sp2_results.txt', 'w', encoding='utf-8') as f:
    json.dump(results, f, ensure_ascii=False, indent=1)
print(json.dumps(results, ensure_ascii=False, indent=1))
