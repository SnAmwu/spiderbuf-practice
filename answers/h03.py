# coding=utf-8
# H03: 网页滚动加载爬取（JS 混淆逆向基础）
# 失败链：①试 ?page=/?pageno= 等 query 参数全返回首屏 ②路径 /2 有效但 /2~/5 相同（只 2 屏）
# ③dump 页面发现第 4 个 script src=/static/js/<随机名>.min.js（混淆 JS 才是滚动逻辑）
# 破解：JS 内容=window scroll 监听 → fetch /challenge/scraping-scroll-load/<页码div的hash>
# 页面尾部 <div id="随机" hidden>5f685274073b</div> 藏下一页 hash（E03 同款随机 hex 链）
# 每次响应是 HTML 片段（含新 hash div）→ 循环抓直到无 hash。共 25 部电影。

import re, time, requests
from lxml import etree

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.164 Safari/537.36',
      'Referer': 'https://spiderbuf.cn/'}

def fetch(url):
    for i in range(4):
        try:
            return requests.get(url, headers=UA, timeout=35)
        except Exception:
            time.sleep(5)
    return None

base = 'https://spiderbuf.cn/challenge/scraping-scroll-load'
all_rows = []
seen_hashes = set()
url = base

with open('h03_data.txt', 'w', encoding='utf-8') as f:
    f.write('电影|IMDb\n')
    while url:
        r = fetch(url)
        if r is None:
            break
        root = etree.HTML(r.text)
        for h2 in root.xpath('//h2'):
            title = (h2.text or '').strip()
            block = h2.getparent()
            imdb = ''
            for span in block.xpath('.//span'):
                t = ' '.join(span.itertext()).strip()
                if t.startswith('IMDb'):
                    imdb = t.replace('IMDb:', '').strip()
            if title and (title, imdb) not in all_rows:
                all_rows.append((title, imdb))
                f.write(f'{title}|{imdb}\n')
        m = re.search(r'<div id="\w+" hidden>([0-9a-f]{12})</div>', r.text)
        if m and m.group(1) not in seen_hashes:
            seen_hashes.add(m.group(1))
            url = f'{base}/{m.group(1)}'
            print(f'滚动加载下一批: {m.group(1)}，累计 {len(all_rows)} 部')
        else:
            url = None

print(f'\n共 {len(all_rows)} 部电影（滚动加载全量），已保存 h03_data.txt')
