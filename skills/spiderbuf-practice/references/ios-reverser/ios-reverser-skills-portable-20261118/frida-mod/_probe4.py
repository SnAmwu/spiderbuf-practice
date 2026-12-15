#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""_probe4.py —— 源码 server launchd 死亡现场取证。"""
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

c = dep.ssh()


def run(x, t=60):
    i, o, e = c.exec_command(x, timeout=t)
    return o.read().decode("utf-8", "replace") + e.read().decode("utf-8", "replace")


print("== 装源码 server + 起 daemon ==")
print(run("cp /tmp/systemagentd /var/jb/usr/sbin/systemagentd 2>/dev/null; "
          "ls -la /var/jb/usr/sbin/systemagentd", t=20))
# /tmp/systemagentd 可能已被回滚覆盖 —— 重传源码版
sftp = c.open_sftp()
sftp.put(os.path.join(HERE, "frida-server.src.patched"), "/tmp/systemagentd-src")
sftp.close()
print(run("ldid -S/tmp/server.ent.plist /tmp/systemagentd-src && cp /tmp/systemagentd-src "
          "/var/jb/usr/sbin/systemagentd && chown root:wheel /var/jb/usr/sbin/systemagentd "
          "&& chmod 755 /var/jb/usr/sbin/systemagentd && echo src-installed", t=30))

print("\n== 清 syslog 标记 + kickstart ==")
run("rm -f /tmp/amfi2.log; pkill -f 'log stream' 2>/dev/null; true", t=15)
run("nohup log stream --style compact --predicate 'eventMessage CONTAINS[c] \"coreload\" OR "
    "eventMessage CONTAINS[c] \"systemagentd\" OR eventMessage CONTAINS[c] \"amfi\" OR "
    "eventMessage CONTAINS[c] \"sigkill\" OR eventMessage CONTAINS[c] \"exited\" OR "
    "eventMessage CONTAINS[c] \"crash\" OR sender CONTAINS[c] \"ReportCrash\"' > /tmp/amfi2.log 2>&1 &", t=15)
time.sleep(2)
print(run("launchctl kickstart -k system/re.coreload.svc; echo kicked", t=20))
time.sleep(6)
print("\n== launchctl list (LastExitStatus) ==")
print(run("launchctl list re.coreload.svc 2>&1 | head -20", t=20))
print("\n== ps ==")
print(run("ps aux | grep -v grep | grep systemagentd || echo NOT-RUNNING", t=20))
time.sleep(6)
print("\n== 再查一次(节流后再生) ==")
print(run("launchctl list re.coreload.svc 2>&1 | head -20; ps aux | grep -v grep | grep systemagentd || echo NOT-RUNNING", t=20))

run("pkill -f 'log stream'; sleep 1; true", t=10)
time.sleep(2)
print("\n== syslog 捕获 ==")
print(run("wc -l /tmp/amfi2.log; tail -50 /tmp/amfi2.log", t=20))
print("\n== CrashReporter 新报告 ==")
print(run("ls -lat /var/mobile/Library/Logs/CrashReporter/ 2>/dev/null | head -8; "
          "ls -lat /var/mobile/Library/Logs/CrashReporter/DiagnosticLogs/ 2>/dev/null | head -8; true", t=20))
c.close()
print("\nprobe4 完成")
