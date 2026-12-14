# coding=utf-8
# N06: 网页表单爬取（RPA初阶）
# 考点：表单各 input 的预填 value 就是目标数据，逐字段提取

import requests
from lxml import etree

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.164 Safari/537.36',
      'Referer': 'https://spiderbuf.cn/'}
r = requests.get('https://spiderbuf.cn/challenge/scraping-form-rpa', headers=UA, timeout=20)
r.raise_for_status()
root = etree.HTML(r.text)

labels = {'username': '用户名', 'password': '密码', 'email': '邮箱', 'website': '网站',
          'date': '生日', 'time': '时间', 'number': '数量', 'range': '滑块',
          'color': '颜色', 'search': '搜索', 'tel': '电话', 'url': 'URL'}

results = []
for inp in root.xpath('//input[@name]'):
    name = inp.get('name')
    value = inp.get('value', '')
    label = labels.get(name, name)
    results.append((label, name, value))
    print(f'{label}: {value}')

# select/textarea 也可能有数据
for sel in root.xpath('//select[@name]'):
    selected = sel.xpath('.//option[@selected]/@value') or sel.xpath('.//option[1]/@value')
    label = labels.get(sel.get('name'), sel.get('name'))
    results.append((label, sel.get('name'), selected[0] if selected else ''))
    print(f'{label}(select): {selected[0] if selected else ""}')

with open('n06_data.txt', 'w', encoding='utf-8') as f:
    f.write('字段|name|值\n')
    for label, name, value in results:
        f.write(f'{label}|{name}|{value}\n')

print(f'\n共 {len(results)} 个字段，已保存 n06_data.txt')
