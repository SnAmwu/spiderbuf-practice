#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""_p3_thin.py —— T1:源码 server 抽 thin arm64 切片 → 签名 → launchd 判官。"""
import os
import struct
import subprocess
import sys
import time

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
FAT = os.path.join(HERE, "frida-server.src.patched")      # level2+P2 改名后
THIN = os.path.join(HERE, "frida-server.src.thin.patched")
ROLLBACK = os.path.join(HERE, "frida-server.patched.std-rename-ok")

sys.path.insert(0, HERE)
import deploy_frida as dep  # noqa: E402


def rollback():
    c = dep.ssh()
    sftp = c.open_sftp()
    sftp.put(ROLLBACK, "/tmp/systemagentd")
    sftp.close()
    _, o, _ = c.exec_command("ldid -S/tmp/server.ent.plist /tmp/systemagentd && cp /tmp/systemagentd "
                             "/var/jb/usr/sbin/systemagentd && chown root:wheel /var/jb/usr/sbin/systemagentd "
                             "&& chmod 755 /var/jb/usr/sbin/systemagentd && launchctl kickstart -k system/re.coreload.svc",
                             timeout=30)
    print(o.read().decode())
    time.sleep(2)
    _, o, _ = c.exec_command("ps aux | grep -v grep | grep systemagentd", timeout=15)
    print(o.read().decode())
    c.close()


# 1) 抽 arm64 切片
d = open(FAT, "rb").read()
assert struct.unpack("<I", d[:4])[0] == 0xBEBAFECA
cputype, cpusub, off, size, align = struct.unpack(">iiIII", d[8:28])
assert cputype == 0x100000C and cpusub == 0, (hex(cputype), hex(cpusub))
open(THIN, "wb").write(d[off:off + size])
print(f"thin arm64: off={off} size={size} -> {os.path.basename(THIN)}")

# 2) 签名 + 装 + kickstart
c = dep.ssh()


def run(x, t=40):
    i, o, e = c.exec_command(x, timeout=t)
    return o.read().decode("utf-8", "replace") + e.read().decode("utf-8", "replace")


sftp = c.open_sftp()
sftp.put(THIN, "/tmp/systemagentd-thin")
sftp.close()
print(run("ldid -S/tmp/server.ent.plist /tmp/systemagentd-thin && echo thin-signed", t=30))
print(run("cp /tmp/systemagentd-thin /var/jb/usr/sbin/systemagentd && chown root:wheel "
          "/var/jb/usr/sbin/systemagentd && chmod 755 /var/jb/usr/sbin/systemagentd && echo thin-installed", t=30))
print(run("launchctl kickstart -k system/re.coreload.svc && echo kicked", t=20))
time.sleep(4)
st = run("launchctl list re.coreload.svc | grep LastExitStatus; ps aux | grep -v grep | grep systemagentd || echo DEAD", t=20)
print(st)
c.close()

if "DEAD" in st or '"LastExitStatus" = 9' in st:
    print("\n✗ thin arm64 也死 → 非切片结构问题,回滚 std")
    rollback()
    sys.exit(1)

print("\n★ T1 存活!thin arm64 源码 server 过 launchd。跑 RPC 判官 ...")
r = subprocess.run([sys.executable, os.path.join(HERE, "verify_rpc.py")],
                   capture_output=True, text=True, timeout=120,
                   env={**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1",
                        "IOS_DEVICE_UDID": "RETIRED_DEVICE_UDID"})
print(r.stdout[-1200:])
if r.returncode != 0:
    print(r.stderr[-600:])
    print("\n✗ RPC 判官红 → 回滚")
    rollback()
    sys.exit(1)
print("\n★★ P3 完成:thin arm64 全源码 server 上线 + RPC 绿")
print("  现役 frida-server.src.thin.patched;回滚锚 frida-server.patched.std-rename-ok")
sys.exit(0)
