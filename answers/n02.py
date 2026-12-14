# coding=utf-8
# N02: 使用Base64编码的图片爬取与解码还原
# 考点：img src 是 data:image/png;base64,... 内嵌数据，解码还原图片
# 解法：剥前缀 → b64decode → 写二进制

import base64
import requests
from lxml import etree

url = 'https://spiderbuf.cn/challenge/scraping-images-base64'
headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.164 Safari/537.36',
           'Referer': 'https://spiderbuf.cn/'}

r = requests.get(url, headers=headers, timeout=20)
r.raise_for_status()
root = etree.HTML(r.text)

imgs = [i for i in root.xpath('//img/@src') if i.startswith('data:')]
print(f'发现 {len(imgs)} 张 base64 图片')

for idx, item in enumerate(imgs, 1):
    header, b64data = item.split(',', 1)
    ext = header.split('/')[1].split(';')[0]  # image/png -> png
    decoded = base64.b64decode(b64data)
    fname = f'n02_image_{idx}.{ext}'
    with open(fname, 'wb') as f:
        f.write(decoded)
    print(f'saved: {fname} ({len(decoded)} bytes)')

print('\n完成')
