#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""_probe6.py —— H4:同一份源码 server 装新路径+新 label,验证是否路径键缓存杀。"""
import base64
import os
import sys
import time

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import deploy_frida as dep  # noqa: E402

NEWPATH = "/var/jb/usr/sbin/coreservd3"
LABEL = "re.coreload.t3"
PLIST = "/var/jb/Library/LaunchDaemons/re.coreload.t3.plist"

c = dep.ssh()


def run(x, t=40):
    i, o, e = c.exec_command(x, timeout=t)
    return o.read().decode("utf-8", "replace") + e.read().decode("utf-8", "replace")


sftp = c.open_sftp()
sftp.put(os.path.join(HERE, "frida-server.src.thin.patched"), "/tmp/coreservd3")
sftp.close()
print(run("ldid -S/tmp/server.ent.plist /tmp/coreservd3 && echo signed", t=30))
print(run(f"cp /tmp/coreservd3 {NEWPATH} && chown root:wheel {NEWPATH} && chmod 755 {NEWPATH} && echo installed", t=30))
plist = f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>{LABEL}</string>
  <key>Program</key><string>{NEWPATH}</string>
  <key>ProgramArguments</key><array>
    <string>{NEWPATH}</string>
    <string>-l</string><string>127.0.0.1:27046</string>
  </array>
  <key>UserName</key><string>root</string>
  <key>POSIXSpawnType</key><string>Interactive</string>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>ThrottleInterval</key><integer>5</integer>
</dict></plist>"""
b64 = base64.b64encode(plist.encode()).decode()
print(run(f"echo {b64} | base64 -d > {PLIST} && chown root:wheel {PLIST} && chmod 644 {PLIST} && echo plist", t=20))
print(run(f"launchctl load {PLIST} && echo loaded", t=20))
time.sleep(5)
st = run(f"launchctl list {LABEL} 2>&1 | grep -E 'LastExitStatus|\"PID\"'; ps aux | grep -v grep | grep coreservd3 || echo DEAD", t=20)
print(st)
run(f"launchctl unload {PLIST} 2>/dev/null; rm -f {PLIST} {NEWPATH} /tmp/coreservd3; true", t=20)
c.close()
if "DEAD" in st or '"LastExitStatus" = 9' in st:
    print("\n✗ 新路径同死 → 内容键问题(amfid 内容验证),非路径缓存")
else:
    print("\n★ 新路径活了!→ 路径键缓存杀;正式部署可轮换文件名")
