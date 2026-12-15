#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
_p3_src_server.py —— P3 收尾:源码版 server 走真实部署路径上线。

依据(2026-09-22 实测):
  - A1/A2/A3 手动跑 std/src 全部存活不 SIGKILL → 旧"RC=137"非 binary 本体罪
  - 手动跑全部 hang(空 log 不 bind) → 手动运行环境性假象,不作判据
  - 真判官 = launchd daemon 路径(与现役 std 同 plist/同 ent 同端口流程)

流程:
  1. 备份现役可用产物 -> *.std-rename-ok(回滚锚)
  2. patch_frida.process(artifact-installed server, level=2) -> frida-server.src.patched
  3. 只换 server 文件:签(std ent) → 装 /var/jb/usr/sbin/systemagentd → kickstart -k
  4. verify_rpc.py 判官 → 绿 = P3 完成;红 = 回滚
"""
import os
import shutil
import subprocess
import sys
import time

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))          # frida-mod/
SRC_SERVER = os.path.join(HERE, "frida-build", "artifact-installed",
                          "subprojects", "frida-core", "server", "frida-server")
OUT_PATCHED = os.path.join(HERE, "frida-server.src.patched")
ROLLBACK = os.path.join(HERE, "frida-server.patched.std-rename-ok")
DEPLOYED = os.path.join(HERE, "frida-server.patched")

sys.path.insert(0, HERE)
import deploy_frida as dep  # noqa: E402
import patch_frida  # noqa: E402


def step(msg):
    print(f"\n### {msg}")


def main():
    assert os.path.exists(SRC_SERVER), f"缺 {SRC_SERVER}"

    step("1) 回滚锚:备份现役 std-based patched")
    if not os.path.exists(ROLLBACK):
        shutil.copy2(DEPLOYED, ROLLBACK)
        print(f"  {os.path.basename(ROLLBACK)} <- {os.path.getsize(ROLLBACK)} B")
    else:
        print("  已存在,跳过")

    step("2) patch_frida.process(source installed server, level=2)")
    s = patch_frida.process(SRC_SERVER, OUT_PATCHED, 2, write=True)
    print(f"  {os.path.basename(OUT_PATCHED)} <- {s['size_out']} B (assert 大小不变: {s['size_in'] == s['size_out']})")
    proto = s["residual"]["_protocol_renamed"]
    print("  协议串:", {k: v for k, v in proto.items()})

    step("3) 部署 server(不动 agent)")
    c = dep.ssh()
    sftp = c.open_sftp()
    sftp.put(OUT_PATCHED, "/tmp/systemagentd")
    sftp.put(os.path.join(HERE, "frida-server.entitlements.plist"), "/tmp/server.ent.plist")
    sftp.close()
    print(dep.sudo(c, "ldid -S/tmp/server.ent.plist /tmp/systemagentd && echo signed"))
    print(dep.sudo(c, "cp /tmp/systemagentd /var/jb/usr/sbin/systemagentd && chown root:wheel "
                      "/var/jb/usr/sbin/systemagentd && chmod 755 /var/jb/usr/sbin/systemagentd && echo installed"))
    print(dep.sudo(c, "launchctl kickstart -k system/re.coreload.svc && echo kicked"))
    time.sleep(2)
    ps = dep.sudo(c, "ps aux | grep -v grep | grep systemagentd || echo NOT-RUNNING")
    print(ps)
    c.close()
    if "NOT-RUNNING" in ps:
        print("\n✗ 源码 server daemon 未起 → 回滚")
        rollback()
        return 1

    step("4) 判官 verify_rpc.py")
    r = subprocess.run([sys.executable, os.path.join(HERE, "verify_rpc.py")],
                       capture_output=True, text=True, timeout=120,
                       env={**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1",
                            "IOS_DEVICE_UDID": "RETIRED_DEVICE_UDID"})
    print(r.stdout[-1500:])
    if r.returncode != 0:
        print(r.stderr[-800:])
        print("\n✗ RPC 判官红 → 回滚")
        rollback()
        return 1

    print("\n★ P3 完成:源码版 server(artifact-installed + level2 + P2 改名)已上线,RPC e2e 绿。")
    print(f"  现役: {os.path.basename(OUT_PATCHED)};回滚锚: {os.path.basename(ROLLBACK)}")
    return 0


def rollback():
    c = dep.ssh()
    sftp = c.open_sftp()
    sftp.put(ROLLBACK, "/tmp/systemagentd")
    sftp.close()
    print(dep.sudo(c, "ldid -S/tmp/server.ent.plist /tmp/systemagentd && cp /tmp/systemagentd "
                      "/var/jb/usr/sbin/systemagentd && chown root:wheel /var/jb/usr/sbin/systemagentd "
                      "&& chmod 755 /var/jb/usr/sbin/systemagentd && launchctl kickstart -k system/re.coreload.svc "
                      "&& echo rollback-done"))
    time.sleep(2)
    print(dep.sudo(c, "ps aux | grep -v grep | grep systemagentd || echo NOT-RUNNING"))
    c.close()
    print("回滚完成(std server 恢复)。")


if __name__ == "__main__":
    sys.exit(main())
