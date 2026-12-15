#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""_cs_dump.py —— 深解 CodeSignature superblob:csflags/entitlements/slot 对比。

拉设备上两个已签名二进制(/tmp/systemagentd=std 签后, /var/jb/usr/sbin/systemagentd=src 签后),
解析 arm64 切片的 CS superblob,逐字段 diff。
"""
import os
import struct
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import deploy_frida as dep  # noqa: E402

CS_NAMES = {0x1: "VALID", 0x2: "ADHOC", 0x4: "GET_TASK_ALLOW", 0x8: "INSTALLER",
            0x10: "FORCE_HARD", 0x20: "FORCE_EXPIRATION", 0x40: "RESTRICT",
            0x80: "ENFORCEMENT", 0x100: "REQUIRE_LV", 0x200: "ENTITLEMENTS_VALID",
            0x400: "NTS", 0x800: "RUNTIME", 0x1000: "LINKER_SIGNED", 0x2000: "ALLOW_UNSIGNED_MEMMAP"}
SLOT_NAMES = {0: "Info", 1: "Requirements", 2: "CodeDirectory", 3: "Entitlements(plist)",
              4: "DERformatRequirements...", 5: "Entitlements(DER)", 0x1000: "MultiHash+CMS"}


def parse_cs(blob):
    magic, _blen, count = struct.unpack(">III", blob[:12])
    assert magic == 0xFADE0CC0, f"magic={magic:#x}"
    out = {"slots": [], "cd": []}
    idx = 12
    index = []
    for _ in range(count):
        typ, boff = struct.unpack(">II", blob[idx:idx + 8])
        index.append((typ, boff))
        idx += 8
    for typ, boff in index:
        smagic, slen = struct.unpack(">II", blob[boff:boff + 8])
        out["slots"].append((SLOT_NAMES.get(typ, str(typ)), slen))
        if smagic == 0xFADE0C02:  # CodeDirectory
            (version, flags, hashoff, identoff, nspec, nhash, codeLimit,
             hashsize, hashtype, platform, pagesize, spare2) = struct.unpack(
                ">IIIIIIIIIBBBB", blob[boff + 8:boff + 8 + 36])
            ident = blob[boff + identoff:boff + identoff + 128].split(b"\x00")[0].decode("latin1")
            out["cd"].append(dict(version=hex(version), flags=flags,
                                  flags_named=[n for bit, n in CS_NAMES.items() if flags & bit],
                                  ident=ident, platform=platform, nhash=nhash,
                                  codeLimit=codeLimit, hashtype=hashtype,
                                  pagesize=pagesize, len=slen))
        elif smagic == 0xFADE7171:  # entitlements plist
            ent = blob[boff + 8:boff + slen]
            out["ent_len"] = slen
            out["ent_has_frida"] = b"frida" in ent
    return out


def parse_file(path):
    d = open(path, "rb").read()
    if struct.unpack("<I", d[:4])[0] == 0xBEBAFECA:
        cputype, cpusub, off, size, _a = struct.unpack(">iiIII", d[8:28])
        d = d[off:off + size]
        print(f"  (arm64 slice @ {off}+{size})")
    ncmds = struct.unpack("<I", d[16:20])[0]
    off = 32
    info = {"min_ver": None, "cmds": []}
    for _ in range(ncmds):
        cmd, csz = struct.unpack("<II", d[off:off + 8])
        info["cmds"].append(hex(cmd))
        if cmd == 0x26:  # VERSION_MIN_IPHONEOS
            ver, sdk = struct.unpack("<II", d[off + 8:off + 16])
            info["min_ver"] = (ver >> 16 & 0xFFFF, ver >> 8 & 0xFF, ver & 0xFF)
            info["sdk"] = (sdk >> 16 & 0xFFFF, sdk >> 8 & 0xFF, sdk & 0xFF)
        if cmd == 0x32:  # CODE_SIGNATURE
            dataoff, dsize = struct.unpack("<II", d[off + 8:off + 16])
            info["cs"] = parse_cs(d[dataoff:dataoff + dsize])
        if cmd == 0x1C:  # SEGMENT_64 — __TEXT flags/initprot for r-x etc
            name = d[off + 8:off + 24].split(b"\x00")[0].decode()
            if name == "__TEXT":
                info["text_initprot"] = struct.unpack("<I", d[off + 52:off + 56])[0]
        off += csz
    return info


def show(name, path):
    print(f"\n=== {name}: {path}")
    try:
        i = parse_file(path)
        print("  min_ver:", i.get("min_ver"), "sdk:", i.get("sdk"), "text_initprot:", i.get("text_initprot"))
        cs = i.get("cs")
        if not cs:
            print("  无 CS!")
            return
        print("  slots:", cs["slots"])
        for cd in cs["cd"]:
            print("  CD:", cd)
        print("  ent_len:", cs.get("ent_len"), "ent 含 frida 子串:", cs.get("ent_has_frida"))
    except Exception as e:
        print("  parse err:", type(e).__name__, str(e)[:200])


def main():
    c = dep.ssh()
    sftp = c.open_sftp()
    os.makedirs(os.path.join(HERE, "_pull"), exist_ok=True)
    for remote, local in [("/tmp/systemagentd", "std.signed.bin"),
                          ("/var/jb/usr/sbin/systemagentd", "src.signed.bin")]:
        try:
            sftp.get(remote, os.path.join(HERE, "_pull", local))
            print(f"pulled {remote} -> {local} ({os.path.getsize(os.path.join(HERE,'_pull',local))} B)")
        except Exception as e:
            print(f"pull {remote} 失败: {e}")
    sftp.close()
    c.close()
    show("std(活)", os.path.join(HERE, "_pull", "std.signed.bin"))
    show("src(死)", os.path.join(HERE, "_pull", "src.signed.bin"))


if __name__ == "__main__":
    main()
