# -*- coding: utf-8 -*-
"""酷狗音乐协议端全链客户端（2026-12-18 通关版）
链路：mobilecdn搜索 → infSign签名 songinfo → CDN直链下载
登录态：token+userid 从浏览器 getBaseInfo 摘取（KuGoo 登录后），失效重新摘即可
"""
import hashlib, time, json, random, string, urllib.request, ssl
from urllib.parse import urlencode

CTX = ssl.create_default_context(); CTX.check_hostname = False; CTX.verify_mode = ssl.CERT_NONE
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36'
SALT = 'NVPh5oo715z5DIWAeQlhMDsWXXQV4hwt'

# ===== 登录态（失效后从已登录浏览器 getBaseInfo(1014, cb) 重新摘取）=====
TOKEN = '9ff4cbd3b8c92df694f0ee3f9ed939457c07cf72740941ededcd390521b5c698'
USERID = '1162643577'
MID = '6913b702cee900080bc8ee7fc9b26d2d'
DFID = '08zpDy3R2Rpi4V1djj1lCFQy'

def _get_params(extra):
    p = {'appid': '1014', 'srcappid': '2919', 'clientver': '20000',
         'clienttime': str(int(time.time() * 1000)), 'mid': MID, 'uuid': MID, 'dfid': DFID}
    p.update({k: str(v) for k, v in extra.items()})
    parts = [f'{k}={p[k]}' for k in sorted(p)]
    p['signature'] = hashlib.md5((SALT + ''.join(parts) + SALT).encode()).hexdigest().upper()
    return p

def _headers():
    return {'User-Agent': UA, 'Origin': 'https://www.kugou.com', 'Referer': 'https://www.kugou.com/',
            'Cookie': f'kg_mid={MID}; kg_dfid={DFID}'}

def search(kw, pagesize=5):
    q = urlencode({'keyword': kw, 'page': 1, 'pagesize': pagesize})
    url = f'http://mobilecdn.kugou.com/api/v3/search/song?format=json&{q}'
    r = urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=15, context=CTX)
    return json.loads(r.read())['data']['info']

def songinfo(encode_album_audio_id=None, hash_=None, album_id=0, album_audio_id=0):
    extra = {'platid': '4', 'token': TOKEN, 'userid': USERID}
    if encode_album_audio_id:
        extra['encode_album_audio_id'] = encode_album_audio_id
    else:
        extra.update({'hash': hash_, 'album_id': album_id, 'album_audio_id': album_audio_id})
    url = 'https://wwwapi.kugou.com/play/songinfo?' + urlencode(_get_params(extra))
    r = urllib.request.urlopen(urllib.request.Request(url, headers=_headers()), timeout=15, context=CTX)
    body = json.loads(r.read())
    if body.get('err_code') != 0:
        raise RuntimeError(f'songinfo err_code={body.get("err_code")}（token 失效或仍遇风控）')
    return body['data']

def download(kw, out_path, pick=0):
    songs = search(kw)
    s = songs[pick]
    print(f'匹配: {s["songname"]} - {s["singername"]} (album_audio_id={s.get("album_audio_id")})')
    data = songinfo(hash_=s['hash'], album_id=s.get('album_id', 0), album_audio_id=s.get('album_audio_id', 0))
    url = data['play_url']
    if not url:
        raise RuntimeError('无 play_url（可能版权限制）')
    r = urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA, 'Referer': 'https://www.kugou.com/'}), timeout=60, context=CTX)
    content = r.read()
    open(out_path, 'wb').write(content)
    print(f'已下载 {len(content)//1024} KB → {out_path} | head: {content[:4]}')
    return out_path

if __name__ == '__main__':
    download('两只老虎 可一儿歌', 'kugou_dl_test.mp3')
