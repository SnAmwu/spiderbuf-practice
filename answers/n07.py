# coding=utf-8
# N07: 随机CSS样式类名，无Element ID
# 考点：class 名随机（sFQIIx/VvfLck 每次刷新都变），不能按 class/ID 定位
# 解法：按结构定位——题目 div 与答案 div 成对出现（题号. 开头的 div 后跟答案 div）
# 参考答案的旧路径 /html/body/main/div[2]/div 已过时，用 //main 下层 div 遍历

import requests
from lxml import etree

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.164 Safari/537.36',
      'Referer': 'https://spiderbuf.cn/'}
r = requests.get('https://spiderbuf.cn/challenge/random-css-classname', headers=UA, timeout=20)
r.raise_for_status()
root = etree.HTML(r.text)

results = []
prev_q = None
for d in root.xpath('//main//div'):
    text = (d.text or '').strip()
    if not text or '爬虫练习' in text or '在线习题' in text:
        continue
    import re
    if re.match(r'^\d+\.', text):  # 题目行：以"0."/"1."开头
        prev_q = text.replace('\xa0', ' ')
    elif prev_q is not None:  # 紧随其后的 div 是答案
        results.append((prev_q, text.replace('\xa0', ' ')))
        prev_q = None

with open('n07_data.txt', 'w', encoding='utf-8') as f:
    f.write('题目|答案\n')
    for q, a in results:
        print(f'{q} -> {a}')
        f.write(f'{q}|{a}\n')

print(f'\n共 {len(results)} 题，已保存 n07_data.txt')
