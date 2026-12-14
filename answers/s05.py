# coding=utf-8
# S05: 网页图片的爬取及本地保存
# 考点：解析 img src，拼接域名下载保存二进制

import os
import requests
from lxml import etree

url = 'https://spiderbuf.cn/challenge/scraping-images-from-web'
myheaders = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.164 Safari/537.36'}

r = requests.get(url, headers=myheaders, timeout=20)
r.raise_for_status()
root = etree.HTML(r.text)

img_srcs = root.xpath('//main//img/@src')
print(f'发现 {len(img_srcs)} 张图片')

os.makedirs('s05_images', exist_ok=True)
for src in img_srcs:
    if src.startswith('/'):
        full = 'https://spiderbuf.cn' + src
    else:
        full = src
    filename = 's05_images/' + src.split('/')[-1]
    img = requests.get(full, headers=myheaders, timeout=30)
    img.raise_for_status()
    with open(filename, 'wb') as f:
        f.write(img.content)
    print(f'saved: {filename} ({len(img.content)} bytes)')

print('\n全部图片已保存到 s05_images/')
