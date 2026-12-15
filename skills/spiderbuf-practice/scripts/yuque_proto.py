# -*- coding: utf-8 -*-
"""语雀知识库纯协议端采集器（无浏览器依赖，requests-only）
====================================================
逆向链路（2026-12-15 实战打通，全链路零浏览器）：
1. GET /{user}/{book}   -> verify 页：appData(URL编码) 含 needVerifyTargetId=book_id
   同时种 aliyungf_tc / acw_tc / yuque_ctoken（requests 直接可拿，无 JS 挑战）
2. RSA-PKCS1v1.5 加密  明文 = f'{ms时间戳}:{密码}'，每 100 字符一块，
   各块 base64 后用 ':' 连接  -> PUT /api/books/{book_id}/verify body={"password":密文}
   -> 200 {"data":true}，种 verified_books cookie = 解锁凭证
   【重放旧密文必 400：密文内嵌时间戳，服务端校验时间窗口，必须现算现发】
3. GET /api/docs?book_id=   -> 全部文档清单
4. GET /api/docs/{slug}?book_id=   -> data.content = Lake XML 全文（代码块全保留）

RSA 公钥（webpack 模块 421886，common bundle 内联）：
MIGfMA0GCSqGSIb3DQEBAQUAA4GNADCBiQKBgQCfwyOyncSrUTmkaUPsXT6UUdXx...
其余要点：
- x-csrf-token header == cookie yuque_ctoken（24字符）
- /api/docs 系列匿名+verified_books 即可；/toc 需登录态（不必用）
- verified_books 为 session 级（expires=-1），进程生命周期内有效
用法：python yuque_proto.py
"""
import re, json, sys, time, os
import requests
from Crypto.PublicKey import RSA
from Crypto.Cipher import PKCS1_v1_5

UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36')
BASE = 'https://www.yuque.com'
BOOK_URL = 'robot-ky9r2/sn3fbu'
PASSWORD = 'iqkb'
RSA_PUB = '''-----BEGIN PUBLIC KEY-----
MIGfMA0GCSqGSIb3DQEBAQUAA4GNADCBiQKBgQCfwyOyncSrUTmkaUPsXT6UUdXx
TQ6a0wgPShvebfwq8XeNj575bUlXxVa/ExIn4nOUwx6iR7vJ2fvz5Ls750D051S7
q70sevcmc8SsBNoaMQtyF/gETPBSsyWv3ccBJFrzZ5hxFdlVUfg6tXARtEI8rbIH
su6TBkVjk+n1Pw/ihQIDAQAB
-----END PUBLIC KEY-----'''
OUT = r'E:\YMBCC\spiderbuf\docs\yuque_api'

def make_session():
    s = requests.Session()
    s.headers.update({'User-Agent': UA, 'Accept-Language': 'zh-CN,zh;q=0.9',
                      'Referer': f'{BASE}/{BOOK_URL}'})
    return s

def yq_encrypt(pwd):
    """明文 f'{ms}:{pwd}' 按 100 字符分块 RSA-PKCS1v1.5，base64 后 ':' 连接"""
    key = RSA.import_key(RSA_PUB)
    cipher = PKCS1_v1_5.new(key)
    plain = f'{int(time.time()*1000)}:{pwd}'
    chunks = [plain[i:i+100] for i in range(0, len(plain), 100)]
    return ':'.join(base64.b64encode(cipher.encrypt(c.encode())).decode()
                    for c in chunks)

import base64

def bootstrap(s):
    """访问 book 首页：种 cookie + 解析 book_id（appData 为 URL 编码需先 decode）"""
    from urllib.parse import unquote
    r = s.get(f'{BASE}/{BOOK_URL}', timeout=20)
    t = r.text
    m = re.search(r'window\.appData\s*=\s*JSON\.parse\(decodeURIComponent\("(.*?)"\)\)', t)
    if m:
        t = unquote(m.group(1))
    m = re.search(r'[\"\']needVerifyTargetId[\"\']\s*:\s*(\d+)', t)
    if not m:  # 已解锁或无密码
        m2 = re.search(r'[\"\']bookId[\"\']\s*:\s*[\"\']?(\d{7,})', t)
        bid = m2.group(1) if m2 else None
        return bid, ('verify' not in t)
    return int(m.group(1)), True

def unlock(s, book_id):
    """PUT verify + RSA(时间戳+密码) 现算现发 -> 种 verified_books"""
    r = s.put(f'{BASE}/api/books/{book_id}/verify',
              json={'password': yq_encrypt(PASSWORD)},
              headers={'Content-Type': 'application/json',
                       'X-Requested-With': 'XMLHttpRequest',
                       'x-csrf-token': s.cookies.get('yuque_ctoken', ''),
                       'Accept': 'application/json'},
              timeout=20)
    ok = r.status_code == 200 and r.json().get('data') is True
    return ok

def harvest(s, book_id, out_dir=OUT, limit=None):
    """拉全部文档：清单 + 每篇 doc API（Lake XML）"""
    os.makedirs(out_dir, exist_ok=True)
    ct = s.cookies.get('yuque_ctoken', '')
    r = s.get(f'{BASE}/api/docs', params={'book_id': book_id, 'offset': 0, 'limit': 100},
              headers={'Accept': 'application/json', 'x-csrf-token': ct}, timeout=20)
    r.raise_for_status()
    docs = r.json()['data']
    json.dump(docs, open(f'{out_dir}/index.json', 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print(f'[{len(docs)} docs] index saved')
    ok = 0
    for i, d in enumerate(docs):
        slug, title = d['slug'], d['title']
        safe = re.sub(r'[\\/:*?\"<>|]', '_', title)
        jf = f'{out_dir}/{i:02d}_{safe}.json'
        xf = f'{out_dir}/{i:02d}_{safe}.lake.xml'
        if os.path.exists(jf) and os.path.getsize(jf) > 500:
            ok += 1
            continue
        try:
            rr = s.get(f'{BASE}/api/docs/{slug}',
                       params={'book_id': book_id, 'merge_dynamic_data': 'false',
                               'include_contributors': 'false'},
                       headers={'Accept': 'application/json', 'x-csrf-token': ct},
                       timeout=30)
            rr.raise_for_status()
            j = rr.json()['data']
            content = j.get('content') or ''
            json.dump(j, open(jf, 'w', encoding='utf-8'), ensure_ascii=False)
            open(xf, 'w', encoding='utf-8').write(content)
            print(f'{i+1:02d}/{len(docs)} {title}  {len(content)}B')
            ok += 1
        except Exception as e:
            print(f'{i+1:02d} FAIL {title}: {e}')
        time.sleep(1.2)  # 温和限速
    print(f'done: {ok}/{len(docs)}')

if __name__ == '__main__':
    s = make_session()
    bid, need_verify = bootstrap(s)
    if not bid:
        print('book id 未解析到，检查页面结构'); sys.exit(1)
    print('book_id =', bid, 'need_verify =', need_verify)
    if need_verify:
        if unlock(s, bid):
            print('unlock OK, verified_books =', s.cookies.get('verified_books', '')[:20], '...')
        else:
            print('unlock FAILED'); sys.exit(1)
    harvest(s, bid)
