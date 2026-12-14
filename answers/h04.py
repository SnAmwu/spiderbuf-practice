# coding=utf-8
# H04: js加密混淆及简单反调试
# 混淆手法：unicode 转义键名 + hex 数字 + 单双引号混用（最弱密码榜 30 条）
# 解法：script src 清单发现 /static/js/udSL29.min.js → 下载 → 剥 "var data=" 和 ";" → eval 解析
# 对比参考实现：无需 Selenium（静态数据直接从 JS 拿，比渲染快 10 倍）

import time, requests

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.164 Safari/537.36',
      'Referer': 'https://spiderbuf.cn/'}

def fetch(url):
    for i in range(4):
        try:
            return requests.get(url, headers=UA, timeout=35)
        except Exception:
            time.sleep(5)
    return None

r = fetch('https://spiderbuf.cn/static/js/udSL29.min.js')
r.raise_for_status()
js = r.text
a = js.index('=') + 1
b = js.index(';')
data = eval(js[a:b])

with open('h04_data.txt', 'w', encoding='utf-8') as f:
    f.write('id|ranking|passwd|time_to_crack_it|used_count|year\n')
    for item in data:
        line = f"{item['id']}|{item['ranking']}|{item['passwd']}|{item['time_to_crack_it']}|{item['used_count']}|{item['year']}"
        f.write(line + '\n')
print(f'共 {len(data)} 条最弱密码数据，已保存 h04_data.txt')
