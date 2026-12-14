# coding=utf-8
# N04: CSS伪元素反爬
# 失败链：按参考实现找旧版 div 路径 → 0 结果 → 分析新版页面 → 发现评分 span 双伪元素 class 结构
# 破解：评分=style里 .cls1::before content + '.' + .cls2::after content（页面文本的"9.3"是干扰）
# 验证：肖申克9.7/阿甘9.5/触不可及9.3 与真实豆瓣评分一致

import re
import requests
from lxml import etree

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.164 Safari/537.36',
      'Referer': 'https://spiderbuf.cn/'}
r = requests.get('https://spiderbuf.cn/challenge/css-pseudo-elements', headers=UA, timeout=20)
r.raise_for_status()
root = etree.HTML(r.text)

# 解析 <style> 内伪元素 content 映射
style_text = ''.join(root.xpath('//style/text()'))
class_map = {}
for m in re.finditer(r'\.(\w+)::(before|after)\s*\{\s*content:\s*"([^"]*)"', style_text):
    cls, pos, content = m.groups()
    class_map[f'{cls}::{pos}'] = content

results = []
for h2 in root.xpath('//h2'):
    title = h2.text
    container = h2.getparent().getparent()
    for sp in container.xpath('.//span[@class]'):
        classes = sp.attrib.get('class', '').split()
        if len(classes) >= 2 and f'{classes[0]}::before' in class_map and f'{classes[1]}::after' in class_map:
            score = class_map[classes[0] + '::before'] + '.' + class_map[classes[1] + '::after']
            results.append((title, score))
            print(f'{title} -> {score}')
            break

with open('n04_data.txt', 'w', encoding='utf-8') as f:
    f.write('电影|评分\n')
    for t, s in results:
        f.write(f'{t}|{s}\n')
print(f'\n共 {len(results)} 部电影，已保存 n04_data.txt')
