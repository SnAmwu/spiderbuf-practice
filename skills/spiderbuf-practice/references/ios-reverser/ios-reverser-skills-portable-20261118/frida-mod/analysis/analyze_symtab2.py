#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""正确解析 export trie(label 是 \0 结尾 cstring,非长度前缀)+ 统计导出符号里的 frida/gum"""
import struct, os

def uleb(data, i):
    val = 0; shift = 0
    while True:
        b = data[i]; i += 1
        val |= (b & 0x7f) << shift; shift += 7
        if not (b & 0x80): break
    return val, i

def parse_export_trie(data, exp_off, exp_size):
    """标准 dyld export trie。节点 = terminal_size(uleb) + [terminal data] + child_count(uleb) + [(label\\0 + child_off uleb)...]"""
    trie = data[exp_off:exp_off+exp_size]
    found = []
    stack = [(0, b'')]  # (node_offset, prefix)
    while stack:
        node_off, prefix = stack.pop()
        if node_off == 0 or node_off >= len(trie):
            continue
        i = node_off
        terminal_size, i = uleb(trie, i)
        if terminal_size > 0:
            flags, j = uleb(trie, i)
            # 读 address(非 reexport 时)
            addr = 0
            if not (flags & 0x08):  # not REEXPORT
                addr, j = uleb(trie, j)
            found.append((flags, addr, prefix))
            i = j + terminal_size - (j - i)  # 跳过 terminal data 剩余
            i = node_off
            ts, i = uleb(trie, i)
            # 跳过 terminal_size 字节
            i += terminal_size
        child_count, i = uleb(trie, i)
        for _ in range(child_count):
            # cstring label
            start = i
            while i < len(trie) and trie[i] != 0:
                i += 1
            label = trie[start:i]
            i += 1  # skip \0
            child_off, i = uleb(trie, i)
            stack.append((child_off, prefix + label))
    return found

def parse_arch(data, off, label, out):
    magic = struct.unpack('<I', data[off:off+4])[0]
    if magic != 0xfeedfacf: return
    ncmds, sizeofcmds = struct.unpack('<II', data[off+16:off+24])
    o = off + 32
    exp_off = exp_size = None
    for i in range(ncmds):
        cmd, cs = struct.unpack('<II', data[o:o+8])
        if cmd in (0x22, 0x2d):
            vals = struct.unpack('<10I', data[o+8:o+48]); exp_off, exp_size = vals[8], vals[9]
        elif cmd == 0x80000033:
            exp_off, exp_size = struct.unpack('<II', data[o+8:o+16])
        o += cs
    out.append(f'  --- {label}: export_off={exp_off} size={exp_size} ---')
    if not exp_off or not exp_size:
        out.append('    no exports'); return
    found = parse_export_trie(data, exp_off, exp_size)
    fg = [(f, a, n) for f, a, n in found if b'frida' in n.lower() or b'gum' in n.lower()]
    out.append(f'    total exports: {len(found)}, frida/gum: {len(fg)}')
    for f, a, n in fg:
        kind = {0:'abs', 0x08:'reexport', 0x10:'stub', 0x20:'resolver'}.get(f & 0x38, hex(f))
        out.append(f'      [{kind}] {n.decode("latin1")} @ 0x{a:x}')

def main():
    base = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'device-current')
    out = []
    for fn in ['systemagentd', 'coreservice.dylib']:
        data = open(os.path.join(base, fn), 'rb').read()
        out.append(f'===== {fn} =====')
        nfat = struct.unpack('>I', data[4:8])[0]
        for ai in range(nfat):
            cpu, sub, off, size, align = struct.unpack('>IIIII', data[8+ai*20:28+ai*20])
            lab = 'arm64' if sub == 0 else 'arm64e'
            try: parse_arch(data, off, lab, out)
            except Exception as e: out.append(f'    {lab} err: {e}')
        out.append('')
    txt = '\n'.join(out)
    print(txt)
    open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'exports_report.txt'), 'w', encoding='utf-8').write(txt)

if __name__ == '__main__':
    main()
