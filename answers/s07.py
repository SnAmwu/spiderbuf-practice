# coding=utf-8
# S07: ajax动态加载数据的爬取
# 考点：表格数据由 fetch('/challenge/iplist') 动态渲染，直接调 JSON 接口
# 坑：接口返回的中文是 UTF-8 字节但 r.json() 按 latin-1 解码会乱码，需 r.encoding='utf-8' 再解析

import json
import requests

api = 'https://spiderbuf.cn/challenge/iplist'
myheaders = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.164 Safari/537.36'}

r = requests.get(api, headers=myheaders, timeout=20)
r.raise_for_status()
r.encoding = 'utf-8'  # content-type 是 text/json 无 charset，requests 默认猜成 ISO-8859-1
data = json.loads(r.text)

with open('s07_data.txt', 'w', encoding='utf-8') as f:
    keys = list(data[0].keys())
    f.write('|'.join(keys) + '\n')
    for item in data:
        line = '|'.join(str(item.get(k, '')) for k in keys)
        print(line)
        f.write(line + '\n')

print(f'\n共 {len(data)} 条数据，已保存到 s07_data.txt')
