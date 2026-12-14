# coding=utf-8
# glidedsky 客户端：登录 + 抓数据页 + 提交答案
import requests, json, re
from lxml import etree

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36'}
BASE = 'http://www.glidedsky.com'

def login(email, password):
    s = requests.Session()
    s.headers.update(UA)
    r = s.get(BASE + '/login', timeout=20)
    token = etree.HTML(r.text).xpath('//input[@name="_token"]/@value')[0]
    s.post(BASE + '/login', data={'_token': token, 'email': email, 'password': password}, timeout=20)
    return s

def submit(s, level, answer):
    # 拿提交页 CSRF
    r = s.get(f'{BASE}/level/{level}', timeout=20)
    token = etree.HTML(r.text).xpath('//input[@name="_token"]/@value')
    if not token:
        return 'no form token', None
    r2 = s.post(f'{BASE}/submission/{level}', data={'_token': token[0], 'answer': str(answer)}, timeout=20, allow_redirects=True)
    tree = etree.HTML(r2.text)
    text = re.sub(r'\s+', ' ', tree.xpath('string(//body)'))
    return r2.status_code, text
