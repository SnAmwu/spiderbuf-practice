# coding=utf-8
# S08: http post请求的数据爬取
# 考点：页面隐藏 form（name=form_level, action=当前路径, method=post），需提交 level 参数
# 解法：解析隐藏 input 拿到 name/value，POST 后解析服务端渲染的表格

import requests
from lxml import etree

url = 'https://spiderbuf.cn/challenge/scraper-via-http-post'
myheaders = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.164 Safari/537.36'}

# 1. GET 页面解析隐藏表单
r = requests.get(url, headers=myheaders, timeout=20)
r.raise_for_status()
root = etree.HTML(r.text)
form = root.xpath('//form[@name="form_level"]')[0]
action = form.get('action')
method = form.get('method')
payload = {inp.get('name'): inp.get('value') for inp in form.xpath('.//input')}
print(f'form: action={action} method={method} payload={payload}')

# 2. POST 提交
post_url = 'https://spiderbuf.cn/challenge/' + action.lstrip('./') if action.startswith('./') else url
r2 = requests.post(url, data=payload, headers=myheaders, timeout=20)
r2.raise_for_status()
root2 = etree.HTML(r2.text)

headers = [th.xpath('string(.)').strip() for th in root2.xpath('//table//thead//th')]
rows = []
for tr in root2.xpath('//table//tbody//tr'):
    tds = [td.xpath('string(.)').strip() for td in tr.xpath('./td')]
    if tds:
        rows.append(tds)

print('|'.join(headers))
with open('s08_data.txt', 'w', encoding='utf-8') as f:
    f.write('|'.join(headers) + '\n')
    for row in rows:
        print('|'.join(row))
        f.write('|'.join(row) + '\n')

print(f'\n共 {len(rows)} 行数据，已保存到 s08_data.txt')
