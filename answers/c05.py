# coding=utf-8
# C05: AES加密及拖拽式滑块验证码反爬虫
# 失败链：页面带 crypto-js.min.js + c05.min.js（随机函数名混淆但数组明文）
# 破解：数组里直接翻出 passphrase='mySecretKey123' 和密文 'U2FsdGVkX1...'（Salted__ 格式）
# CryptoJS passphrase 模式 = OpenSSL EVP_BytesToKey(MD5 迭代 48B) + AES-256-CBC + PKCS7
# Python 复刻 3 步：b64decode→取盐→EVP 派生 key/iv→decrypt。滑块照旧是 UI 门不用管

import re, ast, base64, hashlib, json, time
import requests
from Crypto.Cipher import AES

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36',
      'Referer': 'https://spiderbuf.cn/challenges'}

def fetch(url, n=6):
    for i in range(n):
        try:
            r = requests.get(url, headers=UA, timeout=35)
            if r.status_code == 200 and len(r.text) > 1000:
                return r
            time.sleep(15)
        except Exception:
            time.sleep(8)
    return None

def cryptojs_passphrase_decrypt(cipher_b64: str, passphrase: str) -> str:
    raw = base64.b64decode(cipher_b64)
    salt = raw[8:16]  # Salted__ + 8B salt
    body = raw[16:]
    d, prev = b'', b''
    while len(d) < 48:
        prev = hashlib.md5(prev + passphrase.encode() + salt).digest()
        d += prev
    key, iv = d[:32], d[32:48]
    dec = AES.new(key, AES.MODE_CBC, iv).decrypt(body)
    return dec[:-dec[-1]].decode('utf-8')

# 1. 页面→找 c05 JS
r = fetch('https://spiderbuf.cn/challenge/scraper-practice-c05')
m = re.search(r'src="(/static/js/c05[^"]*\.js)"', r.text)
r2 = fetch('https://spiderbuf.cn' + m.group(1))

# 2. 提取数组里的密钥与密文
arr = re.search(r"const _0x\w+=\[(.*?)\];", r2.text, re.S)
items = ast.literal_eval('[' + arr.group(1) + ']')
passphrase = [it for it in items if isinstance(it, str) and 'SecretKey' in it][0]
cipher = [it for it in items if isinstance(it, str) and it.startswith('U2FsdGVkX1')][0]

# 3. 解密
text = cryptojs_passphrase_decrypt(cipher, passphrase)
data = json.loads(text)
flights = data['flights']

with open('c05_data.txt', 'w', encoding='utf-8') as f:
    f.write('from|to|price\n')
    for fl in flights:
        f.write(f"{fl['from']}|{fl['to']}|{fl['price']}\n")
print(f'AES 解密成功：{len(flights)} 条航班，密钥={passphrase}')
