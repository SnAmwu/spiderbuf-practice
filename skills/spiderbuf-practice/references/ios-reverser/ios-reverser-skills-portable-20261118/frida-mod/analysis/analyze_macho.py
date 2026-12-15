#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Mach-O 结构分析:符号表 / DWARF 调试段 / 符号内容特征统计"""
import struct, sys, os

NLIST64 = 16  # nlist_64: n_strx(4) n_type(1) n_sect(1) n_desc(2) n_value(8)

def parse_arch(data, off, size, label):
    print(f'--- arch {label} off={off} size={size} ---')
    magic = struct.unpack('<I', data[off:off+4])[0]
    if magic != 0xfeedfacf:
        print('  not MH_MAGIC_64, skip'); return
    cpu, sub, ft, ncmds, sizeofcmds = struct.unpack('<5I', data[off+4:off+24])
    print(f'  cpu=0x{cpu:x} filetype={ft} ncmds={ncmds}')
    o = off + 32 + 8 + sizeofcmds
    dbg_sects = []
    symoff = nsyms = stroff = strsize = None
    for i in range(ncmds):
        cmd, cs = struct.unpack('<II', data[o:o+8])
        if cmd == 0x19:  # SEGMENT_64
            seg = data[o+8:o+24].split(b'\0')[0]
            nsects = struct.unpack('<I', data[o+64:o+68])[0]
            s = o + 72
            for j in range(nsects):
                sn = data[s:s+16].split(b'\0')[0]
                if sn.startswith(b'__debug'):
                    dbg_sects.append(f'{seg.decode()}/{sn.decode()}')
                s += 80
        elif cmd == 0x2:  # SYMTAB
            symoff, nsyms, stroff, strsize = struct.unpack('<IIII', data[o+8:o+24])
        o += cs
    print(f'  debug sections: {dbg_sects or "none"}')
    if symoff is None:
        print('  no symtab'); return
    print(f'  symtab: nsyms={nsyms} strsize={strsize}')
    strtab = data[stroff:stroff+strsize]
    sym_frida = sym_gum = 0
    n_local = n_ext = 0
    sample = []
    for i in range(nsyms):
        e = symoff + i * NLIST64
        n_strx, n_type, n_sect, n_desc = struct.unpack('<IBBH', data[e:e+8])
        if n_strx and n_strx < strsize:
            end = strtab.find(b'\0', n_strx)
            nm = strtab[n_strx:end]
            if b'frida' in nm.lower(): sym_frida += 1
            if b'gum' in nm.lower(): sym_gum += 1
            if n_type & 0x0e == 0x0e: n_ext += 1
            else: n_local += 1
            if len(sample) < 8 and (b'frida' in nm.lower() or b'gum' in nm.lower()):
                sample.append(nm.decode('latin1', 'replace'))
    print(f'  symbols containing frida: {sym_frida}, gum: {sym_gum}, ext={n_ext} local={n_local}')
    for s in sample: print(f'    {s}')
    print()

def main(path):
    data = open(path, 'rb').read()
    print(f'===== {os.path.basename(path)} ({len(data)}) =====')
    nfat = struct.unpack('>I', data[4:8])[0]
    for ai in range(nfat):
        cpu, sub, off, size, align = struct.unpack('>IIIII', data[8+ai*20:28+ai*20])
        label = {0x100000c: 'arm64', 0x100000c|0x80000000: 'arm64e'}.get(cpu, hex(cpu))
        try:
            parse_arch(data, off, size, label)
        except Exception as e:
            print(f'  parse error: {e}')

if __name__ == '__main__':
    base = os.path.dirname(os.path.abspath(__file__))
    for fn in ['systemagentd', 'coreservice.dylib']:
        main(os.path.join(base, '..', 'device-current', fn))
