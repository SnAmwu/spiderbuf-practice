# coding=utf-8
# C04: 用户行为检测反爬虫（鼠标轨迹+checkbox）
# 失败链：①页面 403 拦截页（限频）→15s 退避重试恢复
# ②无 fetch/XHR——数据从哪来？→ obfuscator.io 字符串数组里藏着长 base64 项
# ③b64decode 后 JSONDecodeError "Extra data" → 解码尾部有 \x0bd padding 噪声
# 破解：正则提取混淆 JS 函数数组段 → ast.literal_eval 解析 → 长纯 base64 项
# → decode 后截掉尾部噪声（json 解析报错点之前）→ 10 篇博客 reads/likes/shares
# 验证公式（参考实现）：results = reads+likes? 实际 spans[0]=reads spans[3]=likes

import re, ast, base64, json, time
import requests

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36',
      'Referer': 'https://spiderbuf.cn/challenges'}

def fetch(url, n=6):
    for i in range(n):
        try:
            r = requests.get(url, headers=UA, timeout=35)
            if r.status_code == 200 and len(r.text) > 1000:
                return r
            time.sleep(15)
        except Exception:
            time.sleep(8)
    return None

# 1. 页面 → 提取随机名 JS
r = fetch('https://spiderbuf.cn/challenge/scraper-practice-c04')
m = re.search(r'src="(/static/js/[A-Za-z0-9]+\.min\.js)"', r.text)
js_url = 'https://spiderbuf.cn' + m.group(1)
print('混淆 JS:', js_url)

# 2. 下载 → 提取数组 → base64 项解码
r2 = fetch(js_url)
arr_m = re.search(r'function _0x\w+\(\)\{const _0x\w+=\[(.*?)\];', r2.text, re.S)
items = ast.literal_eval('[' + arr_m.group(1) + ']')
b64 = [it for it in items if isinstance(it, str) and len(it) > 50 and re.fullmatch(r'[A-Za-z0-9+/=]+', it)][0]
d = base64.b64decode(b64 + '==').decode()

# 3. 截尾噪声解析
dec = json.JSONDecoder()
obj, _ = dec.raw_decode(d)
data = obj if isinstance(obj, list) else [obj]

with open('c04_data.txt', 'w', encoding='utf-8') as f:
    f.write('title|reads|likes|shares\n')
    for item in data:
        f.write(f"{item['title']}|{item['reads']}|{item['likes']}|{item['shares']}\n")

# 4. 题目统计：阅读+点赞平均（按参考实现公式 spans[0]=reads, spans[3]=likes）
results = [item['reads'] + item['likes'] for item in data]
avg = round(sum(results) / len(results), 2)
print(f'共 {len(data)} 篇博客；reads+likes 平均值 = {avg}')
