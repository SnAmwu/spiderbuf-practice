#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""修正偏移后的 Mach-O 符号表/导出 trie 分析:统计 frida/gum 特征符号"""
import struct, os, sys

NLIST64 = 16

def uleb(data, i):
    val = 0; shift = 0
    while True:
        b = data[i]; i += 1
        val |= (b & 0x7f) << shift
        shift += 7
        if not (b & 0x80): break
    return val, i

def parse_arch(data, off, label, out):
    magic = struct.unpack('<I', data[off:off+4])[0]
    if magic != 0xfeedfacf:
        out.append(f'  {label}: not MH_MAGIC_64'); return
    ncmds, sizeofcmds = struct.unpack('<II', data[off+16:off+24])
    o = off + 32
    symoff = nsyms = stroff = strsize = None
    exp_off = exp_size = None
    for i in range(ncmds):
        cmd, cs = struct.unpack('<II', data[o:o+8])
        if cmd == 0x2:  # SYMTAB
            symoff, nsyms, stroff, strsize = struct.unpack('<IIII', data[o+8:o+24])
        elif cmd in (0x22, 0x2d):
            vals = struct.unpack('<10I', data[o+8:o+48])
            exp_off, exp_size = vals[8], vals[9]
        elif cmd == 0x80000033:  # DYLD_EXPORTS_TRIE
            exp_off, exp_size = struct.unpack('<II', data[o+8:o+16])
        o += cs

    out.append(f'  --- {label} ---')
    # 1) SYMTAB
    if symoff:
        strtab = data[stroff:stroff+strsize]
        frida = gum = ext = 0
        samples = []
        for i in range(nsyms):
            e = symoff + i * NLIST64
            n_strx, n_type, n_sect = struct.unpack('<IBB', data[e:e+6])
            if n_strx and n_strx < strsize:
                end = strtab.find(b'\0', n_strx)
                nm = strtab[n_strx:end]
                low = nm.lower()
                if b'frida' in low: frida += 1
                if b'gum' in low: gum += 1
                if n_type & 0x0e == 0x0e: ext += 1
                if len(samples) < 10 and (b'frida' in low or b'gum' in low):
                    samples.append(nm.decode('latin1', 'replace'))
        out.append(f'    symtab: nsyms={nsyms} strsize={strsize} frida={frida} gum={gum} ext={ext}')
        for s in samples: out.append('      ' + s)
    else:
        out.append('    symtab: none')
    # 2) export trie
    if exp_off:
        trie = data[exp_off:exp_off+exp_size]
        found = []
        def walk(node_off, prefix):
            if node_off >= len(trie): return
            i = node_off
            while i < len(trie) and trie[i] != 0:
                j = i + 1
                length, j = uleb(trie, j)
                edge = trie[j:j+length]
                term = j + length
                if term < len(trie) and trie[term] != 0:
                    flags, k = uleb(trie, term)
                    found.append((flags & 1, prefix + edge))
                k = term
                child = 0
                if k < len(trie) and trie[k] == 0:
                    child, k = uleb(trie, k+1)
                walk(child, prefix + edge)
                i = j
        walk(0, b'')
        fg = [n for f, n in found if b'frida' in n.lower() or b'gum' in n.lower()]
        out.append(f'    exports: total={len(found)} frida/gum={len(fg)}')
        for f, n in found:
            if b'frida' in n.lower() or b'gum' in n.lower():
                out.append(f'      [{"reexp" if f else "exp"}] {n.decode()}')
    else:
        out.append('    exports: none')

def main():
    base = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'device-current')
    out = []
    for fn in ['systemagentd', 'coreservice.dylib']:
        path = os.path.join(base, fn)
        data = open(path, 'rb').read()
        out.append(f'===== {fn} ({len(data)}) =====')
        nfat = struct.unpack('>I', data[4:8])[0]
        for ai in range(nfat):
            cpu, sub, off, size, align = struct.unpack('>IIIII', data[8+ai*20:28+ai*20])
            lab = 'arm64' if sub == 0 else ('arm64e' if sub == 0x80000002 else f'cpu={hex(cpu)} sub={sub}')
            try:
                parse_arch(data, off, lab, out)
            except Exception as e:
                out.append(f'  {lab} err: {e}')
        out.append('')
    txt = '\n'.join(out)
    open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'symtab_report.txt'), 'w', encoding='utf-8').write(txt)
    print(txt)

if __name__ == '__main__':
    main()
