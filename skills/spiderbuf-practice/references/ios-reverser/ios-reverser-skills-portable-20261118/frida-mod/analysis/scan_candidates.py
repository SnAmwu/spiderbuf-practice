#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""扫描 device 二进制:所有含 frida/Frida 的独立 C 串 + 出现次数,生成替换候选清单"""
import re, os, sys

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'device-current')

def scan(path, label, out):
    data = open(path, 'rb').read()
    # 独立串: [\x20-\x7e]{4,} 且以 \x00 或非打印分隔(近似:直接提取所有可打印 run)
    runs = re.findall(rb'[\x20-\x7e]{4,}', data)
    from collections import Counter
    cnt = Counter(runs)
    out.append(f'===== {label} ({len(data)}) =====')
    # 含 frida(不区分大小写)的独立串
    hits = [s for s in cnt if b'frida' in s.lower()]
    out.append(f'--- strings containing "frida" (case-insensitive): {len(hits)} unique ---')
    for s in sorted(hits, key=lambda x: -cnt[x]):
        out.append(f'  x{cnt[s]:4d}  {s.decode("latin1")[:150]}')
    out.append('')

def main():
    out = []
    for fn, lab in [('systemagentd', 'server'), ('coreservice.dylib', 'agent')]:
        scan(os.path.join(BASE, fn), lab, out)
    dest = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'candidates.txt')
    open(dest, 'w', encoding='utf-8').write('\n'.join(out))
    print(f'written {dest} ({len("\n".join(out))} chars)')

if __name__ == '__main__':
    main()
