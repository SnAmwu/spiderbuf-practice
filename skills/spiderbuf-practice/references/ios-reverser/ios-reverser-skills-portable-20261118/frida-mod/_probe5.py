#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""_probe5.py —— 自己拉 syslog(pymobiledevice3),kickstart 源码 server,抓凶手行。"""
import os
import re
import sys
import threading
import time

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import deploy_frida as dep  # noqa: E402

captured = []
PAT = re.compile(r"coreload|jetsam|AMFI|amfid|SIGKILL|memorystatus|systemagentd|deny|invalid|cs_",
                 re.IGNORECASE)


def syslog_watcher(stop):
    import asyncio

    async def _run():
        from pymobiledevice3.lockdown import create_using_usbmux
        from pymobiledevice3.services.syslog import SyslogService
        lockdown = await create_using_usbmux(serial="RETIRED_DEVICE_UDID")
        svc = SyslogService(lockdown)
        async for entry in svc.watch():
            if stop.is_set():
                break
            try:
                line = entry.get("text", "") or str(entry)
            except Exception:
                line = str(entry)
            if PAT.search(line):
                captured.append(line)
                if len(captured) < 15:
                    print("  [log]", line[:180])

    try:
        asyncio.run(_run())
    except Exception as e:
        print("syslog watcher err:", type(e).__name__, str(e)[:150])


def main():
    c = dep.ssh()

    def run(x, t=40):
        i, o, e = c.exec_command(x, timeout=t)
        return o.read().decode("utf-8", "replace") + e.read().decode("utf-8", "replace")

    stop = threading.Event()
    th = threading.Thread(target=syslog_watcher, args=(stop,), daemon=True)
    th.start()
    time.sleep(3)  # 等 watcher 起来

    print("== kickstart 源码 server ==")
    print(run("cp /tmp/systemagentd-thin /var/jb/usr/sbin/systemagentd && chown root:wheel "
              "/var/jb/usr/sbin/systemagentd && chmod 755 /var/jb/usr/sbin/systemagentd && "
              "launchctl kickstart -k system/re.coreload.svc && echo kicked", t=30))
    time.sleep(8)
    print(run("launchctl list re.coreload.svc | grep LastExitStatus; ps aux | grep -v grep | grep systemagentd || echo DEAD", t=20))
    stop.set()
    th.join(timeout=5)
    c.close()

    print(f"\n== 捕获 {len(captured)} 行,全部回显 ==")
    for line in captured[-40:]:
        print(line[:220])


if __name__ == "__main__":
    main()
