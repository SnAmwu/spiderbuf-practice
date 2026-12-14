# coding=utf-8
# N01: User-Agent与Referer校验反爬
# 失败链复盘：仅 UA → 403(空body)；加 Referer → 200。假设1一次验证通过
# 数据非表格，是 div.container 下 h2(公司名)+4个p(排名/估值/CEO/行业，带中文前缀)

import requests
from lxml import etree

url = 'https://spiderbuf.cn/challenge/user-agent-referrer'
headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.164 Safari/537.36',
           'Referer': 'https://spiderbuf.cn/'}

r = requests.get(url, headers=headers, timeout=20)
r.raise_for_status()
root = etree.HTML(r.text)

items = root.xpath('//div[@class="container"]/div/div')
with open('n01_data.txt', 'w', encoding='utf-8') as f:
    f.write('企业|排名|企业估值(亿元)|CEO|行业\n')
    for item in items:
        h2 = item.xpath('./h2')
        ps = item.xpath('./p')
        if not h2 or len(ps) < 4:
            continue
        name = h2[0].text
        rank = ps[0].text.replace('排名：', '')
        val = ps[1].text.replace('企业估值(亿元)：', '')
        ceo = ps[2].text.replace('CEO：', '')
        ind = ps[3].text.replace('行业：', '')
        line = f'{name}|{rank}|{val}|{ceo}|{ind}'
        print(line)
        f.write(line + '\n')

print(f'\n共 {len(items)} 条，已保存 n01_data.txt')
