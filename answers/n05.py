# coding=utf-8
# N05: CSS Sprites（雪碧图）反爬
# 考点：数字不作为文本存在，而是 sprite span 的背景切片
# 解法：style 里提取雪碧图 base64 + 各 class 的 background-position → PIL 按列切块 → ddddocr 识别每个块 → class→数字映射 → 拼 span 序列
# 本轮映射：qrstuv=7 mnopqr=2 cdefgh=9 klmnop=6 yzabcd=4 wxyzab=8 ghijkl=1 efghij=5 uvwxyz=3 abcdef=0
# 注意：offset 从 -106 到 0 共 10 档但顺序乱，识别而非猜位置

import io, re, base64, glob, os
import requests
from lxml import etree
import ddddocr
import PIL.Image
if not hasattr(PIL.Image, 'ANTIALIAS'):
    PIL.Image.ANTIALIAS = PIL.Image.LANCZOS

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.164 Safari/537.36',
      'Referer': 'https://spiderbuf.cn/'}
r = requests.get('https://spiderbuf.cn/challenge/css-sprites', headers=UA, timeout=20)
r.raise_for_status()
root = etree.HTML(r.text)
styles = ''.join(root.xpath('//style/text()'))

# 1. 雪碧图 + 位置映射
m = re.search(r"url\('data:image/png;base64,([^']+)'\)", styles)
im = PIL.Image.open(io.BytesIO(base64.b64decode(m.group(1))))
pos_map = {c: int(x) for c, x in re.finditer(r'\.(\w+)\s*\{\s*background-position:\s*(-?\d+)px', styles) and []}
pos_map = {pm.group(1): int(pm.group(2)) for pm in re.finditer(r'\.(\w+)\s*\{\s*background-position:\s*(-?\d+)px', styles)}

# 2. 切块 OCR 建 class→数字
ocr = ddddocr.DdddOcr()
os.makedirs('n05_sprites', exist_ok=True)
digit_map = {}
for cls, x in pos_map.items():
    col = -x
    crop = im.crop((col, 0, col + 10, 15)).resize((40, 60))
    buf = io.BytesIO(); crop.save(buf, format='PNG')
    digit_map[cls] = ocr.classification(buf.getvalue()).strip()

# 3. 解析每个块：h2 标题 + 块内 p/span 序列拼数字
# 注意：h2 的 parent div 就是单个数据块（col-xs-6），不要再去 getparent()
results = []
for h2 in root.xpath('//h2'):
    title = h2.text
    block = h2.getparent()  # 单个数据块
    for p in block.xpath('.//p'):
        label = ''.join(p.xpath('./text()')).strip()
        spans = p.xpath('./span[@class]')
        if not spans:
            continue
        val = ''.join(digit_map.get(s.get('class', '').replace('sprite', '').strip(), '?') for s in spans)
        results.append((title, label.rstrip('：'), val))

with open('n05_data.txt', 'w', encoding='utf-8') as f:
    f.write('公司|字段|数值\n')
    for title, label, val in results:
        print(f'{title}|{label}|{val}')
        f.write(f'{title}|{label}|{val}\n')

print(f'\n共 {len(results)} 条，映射 {digit_map}')
