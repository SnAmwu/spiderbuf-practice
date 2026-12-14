# coding=utf-8
# E02: 带验证码的登录爬取
# 考点：3 个字段 username/password/captchaSolution + 隐藏 captchaId(=验证码png文件名)
# 坑：漏提交 captchaId 会一直登录失败（表单模板自动解析所有 input 可避开此坑）
# OCR：ddddocr 识别数字验证码，识别错就刷新重试

import requests
from lxml import etree
import ddddocr
import PIL.Image
if not hasattr(PIL.Image, 'ANTIALIAS'):
    PIL.Image.ANTIALIAS = PIL.Image.LANCZOS

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.164 Safari/537.36'}
ocr = ddddocr.DdddOcr()

session = requests.Session()
session.headers.update(UA)

url = 'https://spiderbuf.cn/challenge/web-scraping-with-captcha'

for attempt in range(20):
    r = session.get(url, timeout=20)
    tree = etree.HTML(r.text)
    # 表单里所有 input（含隐藏的 captchaId）
    form = tree.xpath('//form')[0]
    payload = {inp.get('name'): inp.get('value', '') for inp in form.xpath('.//input[@name]')}
    captcha_src = tree.xpath('//img[@id="image"]/@src')[0]
    img = session.get('https://spiderbuf.cn' + captcha_src, timeout=20)
    payload['captchaSolution'] = ocr.classification(img.content)
    print(f'[{attempt+1}] payload keys: {list(payload.keys())}, captcha={payload["captchaSolution"]}')

    r2 = session.post(url + '/login', data=payload, timeout=20)
    root2 = etree.HTML(r2.text)
    rows = root2.xpath('//table//tbody//tr')
    if rows:
        headers = [th.xpath('string(.)').strip() for th in root2.xpath('//table//thead//th')]
        data = [[td.xpath('string(.)').strip() for td in tr.xpath('./td')] for tr in rows]
        with open('e02_data.txt', 'w', encoding='utf-8') as f:
            f.write('|'.join(headers) + '\n')
            for row in data:
                f.write('|'.join(row) + '\n')
        print(f'登录成功！共 {len(data)} 行，已保存 e02_data.txt')
        for row in data[:3]:
            print('|'.join(row))
        break
else:
    print('20 次尝试均失败')
