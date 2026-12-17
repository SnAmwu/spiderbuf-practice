# -*- coding: utf-8 -*-
"""网易云 weapi 协议端复刻（两层 AES-CBC + RSA 随机 secKey）
常量自 music.163.com core.js 现场提取（emoji 码表混淆 → bxq4O(['流泪','强'])='010001'）"""
import base64, json, os, random, urllib.request, urllib.parse, ssl
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad, unpad

PRESET_KEY = b'0CoJUm6Qyw8W8jud'      # 第 1 层 AES key（固定）
IV = b'0102030405060708'
PUBKEY_EXP = '010001'                  # RSA 指数 = emj['流泪']+emj['强']
PUBKEY_MOD = '00e0b509f6259df8642dbc35662901477df22677ec152b5ff68ace615bb7b725152b3ab17a876aea8a5aa76d2e417629ec4ee341f56135fccf695280104e0312ecbda92557c93870114af6c9d05c4f7f0c3685b7a46bee255932575cce10b424d813cfe4875d3e82047b97ddef52741d546b8e289dc6935b3ece0462db0a22b8e7'  # RSA 模数 = emj[BH8O.md 全表]

def _aes_encrypt(text, key):
    c = AES.new(key, AES.MODE_CBC, IV)
    return base64.b64encode(c.encrypt(pad(text.encode(), 16))).decode()

def _rsa_encrypt(random_sec):
    text = random_sec[::-1]  # 前端 RSAKeyPair 是逆序明文
    rs = int(text.encode().hex(), 16) ** int(PUBKEY_EXP, 16) % int(PUBKEY_MOD, 16)
    return format(rs, '0>256x')

def gen_params(text):
    sec = ''.join(random.choice('0123456789abcdef') for _ in range(16))
    enc1 = _aes_encrypt(text, PRESET_KEY)
    enc2 = _aes_encrypt(enc1, sec.encode())   # 第 2 层用随机 16 位 secKey
    return {'params': enc2, 'encSecKey': _rsa_encrypt(sec)}

def selftest():
    """自解密验证实现正确性"""
    sec = 'a' * 16
    enc1 = _aes_encrypt('{"hello":"world"}', PRESET_KEY)
    enc2 = _aes_encrypt(enc1, sec.encode())
    d1 = unpad(AES.new(sec.encode(), AES.MODE_CBC, IV).decrypt(base64.b64decode(enc2)), 16).decode()
    assert d1 == enc1, 'layer2 roundtrip failed'
    d2 = unpad(AES.new(PRESET_KEY, AES.MODE_CBC, IV).decrypt(base64.b64decode(enc1)), 16).decode()
    assert d2 == '{"hello":"world"}', 'layer1 roundtrip failed'
    return True

CTX = ssl.create_default_context(); CTX.check_hostname = False; CTX.verify_mode = ssl.CERT_NONE
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0',
      'Referer': 'https://music.163.com/',
      'Origin': 'https://music.163.com',
      'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8'}

def weapi_post(path, payload: dict):
    body = json.dumps(payload)
    p = gen_params(body)
    data = urllib.parse.urlencode({'params': p['params'], 'encSecKey': p['encSecKey']}).encode()
    req = urllib.request.Request(f'https://music.163.com/weapi/{path}', data=data, headers=UA)
    r = urllib.request.urlopen(req, timeout=15, context=CTX)
    return json.loads(r.read())

def search(kw, limit=3):
    return weapi_post('cloudsearch/get/web', {'s': kw, 'type': 1, 'limit': limit, 'offset': 0})

def play_url(sid, br=320000):
    d = weapi_post('song/enhance/player/url', {'ids': f'[{sid}]', 'br': br, 'csrf_token': ''})
    item = (d.get('data') or [{}])[0]
    return item

if __name__ == '__main__':
    assert selftest(), 'aes roundtrip failed'
    print('AES 双层往返自校验: True')
    d = search('两只老虎 贝瓦儿歌')
    print('weapi search code:', d.get('code'))
    songs = (d.get('result') or {}).get('songs') or []
    if songs:
        print('first:', songs[0]['name'], '-', songs[0]['artists'][0]['name'], 'id:', songs[0]['id'])
        item = play_url(songs[0]['id'])
        print('play url:', (item.get('url') or 'null')[:90], '| br:', item.get('br'), '| fee:', item.get('fee'))
