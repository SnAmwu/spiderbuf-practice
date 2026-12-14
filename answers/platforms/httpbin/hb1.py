# coding=utf-8
# HB1: httpbin.org HTTP 边界全练习
# 覆盖：headers/cookies/ip/user-agent/redirect/status/streams/base64/delay
import requests, json, time

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36'}
BASE = 'https://httpbin.org'
results = {}

def probe(name, method, url, **kw):
    for i in range(2):
        try:
            r = requests.request(method, BASE + url, headers=UA, timeout=25, **kw)
            results[name] = {'status': r.status_code, 'head': r.text[:120]}
            return r
        except Exception as e:
            results[name] = {'error': str(e)[:50]}
            time.sleep(3)

probe('headers', 'GET', '/headers')
probe('cookies_set', 'GET', '/cookies/set?k1=v1&k2=v2', allow_redirects=False)
probe('cookies_get', 'GET', '/cookies')
probe('ip', 'GET', '/ip')
probe('ua', 'GET', '/user-agent')
r = probe('redirect', 'GET', '/redirect/3', allow_redirects=False)
probe('status_404', 'GET', '/status/404')
probe('base64', 'GET', '/base64/dGVzdCBkYXRh')
probe('delay3', 'GET', '/delay/3')
probe('gzip', 'GET', '/gzip')
probe('json_echo', 'GET', '/json')

ok = sum(1 for v in results.values() if 'status' in v and v['status'] == 200)
with open('hb1_results.txt', 'w', encoding='utf-8') as f:
    for k, v in results.items():
        f.write(f'{k}: {v}\n')
print(f'通过 {ok}/{len(results)} 项')
for k, v in list(results.items())[:5]:
    print(k, '->', v)
