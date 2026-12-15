#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
魔改 frida 部署脚本 —— 把 patched server+agent 重签并以【新名/新端口/新 daemon】装到设备。

安全设计（绝不弄坏现有能用的 frida）：
  - 魔改 server 装到新路径 /usr/sbin/coreservd（不覆盖 /usr/sbin/frida-server；旧名 systemagentd 已废弃——源码 server 装该路径被路径键强杀 SIGKILL,2026-09-22 实证）
  - 魔改 agent 装到新目录 /usr/lib/frida-2.0/（不覆盖 /usr/lib/frida-1.0/，server 已 patch 成从此目录加载）
  - 新 LaunchDaemon re.coreload.svc2.plist，监听【新端口】（默认 27045，非 27042）
  - 原 frida-server(27042) daemon 与文件全程零改动 → 随时对照/回退
  - 全部操作有 --revert 一键清除魔改产物

前置：patch_frida.py 已生成 *.patched；设备 SSH 已 relay（tidevice relay 2222 22）。

用法：
  python deploy_frida.py --deploy    # 部署（写设备，需确认）
  python deploy_frida.py --test      # 连魔改版验证 spawn+inject（需先 relay 新端口）
  python deploy_frida.py --revert    # 清除魔改产物，设备复原
"""
import sys, os, argparse, posixpath

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

import paramiko

HERE = os.path.dirname(os.path.abspath(__file__))

# rootless 越狱:经 usbmux 直连 root SSH(公钥免密,与 ios-device MCP 同源),无需 relay/mobile 密码
KEY_PATH = os.path.join(HERE, "keys", "id_ios")
ROOTLESS_PATH = "export PATH=/var/jb/usr/bin:/var/jb/bin:/var/jb/usr/sbin:/var/jb/sbin:$PATH; "

# ── 魔改部署目标（rootless 真实路径 /var/jb/...，全部新路径不碰原 frida）──
# 2026-09-22 P3 定案:server 换名 coreservd + label svc2。根因实证:源码版 server
# 装旧路径 /var/jb/usr/sbin/systemagentd 必 SIGKILL(LastExitStatus=9,launchd 静默),
# 同一二进制装新路径+新 label 即活 → 路径/label 键强制(疑 Dopamine 注入entitlement按路径查表)。
# server 基线 = 全源码编译(artifact-installed + patch_frida level2 + P2 协议改名,抽 thin arm64):
#   frida-server.src.thin.patched(生成见 _p3_thin.py;回滚锚 frida-server.patched.std-rename-ok)
NEW_SERVER   = "/var/jb/usr/sbin/coreservd"
OLD_SERVER   = "/var/jb/usr/sbin/systemagentd"   # 旧名,deploy 时清理,防双 daemon
NEW_AGENT_DIR = "/var/jb/usr/lib/frida-2.0"
NEW_AGENT    = NEW_AGENT_DIR + "/coreservice.dylib"  # 与 patch 后 server 拼的路径一致（frida-agent.dylib→coreservice.dylib）
NEW_PORT     = 27045
DAEMON_LABEL = "re.coreload.svc2"
OLD_DAEMON_LABEL = "re.coreload.svc"             # 旧 daemon,deploy 时 unload+清
DAEMON_PLIST = f"/var/jb/Library/LaunchDaemons/{DAEMON_LABEL}.plist"

LOCAL_SERVER_ENT = os.path.join(HERE, "frida-server.entitlements.plist")
LOCAL_SERVER_PATCHED = os.path.join(HERE, "frida-server.src.thin.patched")
LOCAL_AGENT_PATCHED = os.path.join(HERE, "frida-agent.dylib.patched")


def ssh():
    """经 usbmux 直连 root SSH(公钥免密)。返回 client(keepalive conn 挂在 _keep_conn 防 GC)。"""
    from tidevice import Device, Usbmux
    devs = Usbmux().device_list()
    if not devs:
        raise RuntimeError("没有 usbmux 设备(检查数据线/设备是否解锁在线/越狱是否激活)")
    # 锁定目标 iPhone(防误连同机安卓设备,见 ios-only-no-android)
    # 显式 IOS_DEVICE_UDID 优先且 fail-closed(沿用 connect.py 的纪律);未设置时才退回历史锁定。
    want = os.environ.get("IOS_DEVICE_UDID", "").strip()
    if want:
        hits = [x.udid for x in devs if x.udid.lower().startswith(want.lower())]
        if len(hits) != 1:
            raise RuntimeError(
                f"IOS_DEVICE_UDID {want!r} 命中 {len(hits)} 台设备,拒绝猜测;当前: "
                + ", ".join(x.udid for x in devs))
        udid = hits[0]
    else:
        udid = next((x.udid for x in devs if x.udid.startswith("f054f9ed")), devs[0].udid)
        print(f"[warn] 未设 IOS_DEVICE_UDID,退回历史锁定/首个设备: {udid}")
    print(f"[i] target device: {udid}")
    d = Device(udid)
    conn = d.create_inner_connection(22)
    sock = conn.get_socket()
    key = paramiko.Ed25519Key.from_private_key_file(KEY_PATH)
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(hostname="ios-device", port=22, username="root", pkey=key, sock=sock,
              allow_agent=False, look_for_keys=False, timeout=15, banner_timeout=20, auth_timeout=15)
    c._keep_conn = conn  # 防 GC 关闭 socket
    return c


def sudo(c, cmd):
    """root 直连,直接执行(已自动设 rootless PATH)。"""
    _, so, se = c.exec_command(ROOTLESS_PATH + cmd, timeout=180)
    out = so.read().decode("utf-8", "replace")
    err = se.read().decode("utf-8", "replace")
    return out + ("\n[stderr] " + err if err.strip() else "")


def shq(s):
    return "'" + s.replace("'", "'\\''") + "'"


ORIG_DAEMON = "/var/jb/Library/LaunchDaemons/re.frida.server.plist"  # 原版 daemon（设默认时停它）


def make_plist(port):
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>{DAEMON_LABEL}</string>
  <key>Program</key><string>{NEW_SERVER}</string>
  <key>ProgramArguments</key><array>
    <string>{NEW_SERVER}</string>
    <string>-l</string><string>127.0.0.1:{port}</string>
  </array>
  <key>UserName</key><string>root</string>
  <key>POSIXSpawnType</key><string>Interactive</string>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>ThrottleInterval</key><integer>5</integer>
  <key>ExecuteAllowed</key><true/>
</dict></plist>"""


def deploy():
    assert os.path.exists(LOCAL_SERVER_PATCHED), "缺 frida-server.patched，先跑 patch_frida.py"
    assert os.path.exists(LOCAL_AGENT_PATCHED), "缺 frida-agent.dylib.patched"
    assert os.path.exists(LOCAL_SERVER_ENT), "缺 frida-server.entitlements.plist"
    c = ssh()
    print("[1/6] 上传 patched 产物到 /tmp ...")
    sftp = c.open_sftp()
    sftp.put(LOCAL_SERVER_PATCHED, "/tmp/systemagentd")
    sftp.put(LOCAL_AGENT_PATCHED, "/tmp/frida-agent.dylib")
    sftp.put(LOCAL_SERVER_ENT, "/tmp/server.ent.plist")
    sftp.close()

    print("[2/6] ldid 重签（server 回填原 entitlements，agent adhoc）...")
    print(sudo(c, "ldid -S/tmp/server.ent.plist /tmp/systemagentd && echo server-signed"))
    print(sudo(c, "ldid -S /tmp/frida-agent.dylib && echo agent-signed"))

    print(f"[3/6] 装 agent → {NEW_AGENT} ...")
    print(sudo(c, f"mkdir -p {NEW_AGENT_DIR} && cp /tmp/frida-agent.dylib {NEW_AGENT} "
                  f"&& chown root:wheel {NEW_AGENT} && chmod 755 {NEW_AGENT} && echo agent-installed"))

    print(f"[4/6] 装 server → {NEW_SERVER} ...")
    print(sudo(c, f"cp /tmp/systemagentd {NEW_SERVER} && chown root:wheel {NEW_SERVER} "
                  f"&& chmod 755 {NEW_SERVER} && echo server-installed"))

    print(f"[5/6] 写 LaunchDaemon {DAEMON_PLIST} ...")
    # 用 base64 传 plist 避免转义问题
    import base64
    b64 = base64.b64encode(make_plist(NEW_PORT).encode()).decode()
    print(sudo(c, f"echo {b64} | base64 -d > {DAEMON_PLIST} && chown root:wheel {DAEMON_PLIST} "
                  f"&& chmod 644 {DAEMON_PLIST} && echo plist-written"))

    print("[6/6] 清理旧 daemon（systemagentd/re.coreload.svc）并加载新 daemon ...")
    print(sudo(c, f"launchctl unload /var/jb/Library/LaunchDaemons/{OLD_DAEMON_LABEL}.plist 2>/dev/null; "
                  f"rm -f /var/jb/Library/LaunchDaemons/{OLD_DAEMON_LABEL}.plist {OLD_SERVER}; "
                  f"launchctl unload {DAEMON_PLIST} 2>/dev/null; "
                  f"launchctl load {DAEMON_PLIST} && echo daemon-loaded"))
    print(sudo(c, f"sleep 1; ps aux | grep -v grep | grep -E 'coreservd|systemagentd' || echo 'NOT RUNNING (查日志)'"))
    print("\n原 frida-server(27042) 全程未动。测试：")
    print(f"  tidevice relay {NEW_PORT} {NEW_PORT}")
    print("  python deploy_frida.py --test")
    c.close()


def test():
    import frida, time
    print(f"连魔改版（127.0.0.1:{NEW_PORT}，需已 tidevice relay {NEW_PORT} {NEW_PORT}）...")
    mgr = frida.get_device_manager()
    dev = mgr.add_remote_device(f"127.0.0.1:{NEW_PORT}")
    print("device:", dev.name)
    apps = dev.enumerate_applications()
    print("applications:", len(apps))
    pid = dev.spawn(["com.apple.Preferences"])
    s = dev.attach(pid)
    sc = s.create_script(
        "send({pid:Process.id, arch:Process.arch, main:Process.enumerateModules()[0].name,"
        " threads:Process.enumerateThreads().map(t=>t.id).length});")
    got = {}
    sc.on("message", lambda m, d: (got.update(m.get("payload", {})), print("[JS]", m)))
    sc.load(); dev.resume(pid); time.sleep(0.6); s.detach()
    try: dev.kill(pid)
    except Exception: pass
    print("魔改版 spawn+inject:", "OK" if got else "FAIL", got)
    print("→ 目标进程里线程名应为 ios-ui-loop（不是 gum-js-loop）")


def revert():
    c = ssh()
    print("清除魔改产物（原 frida 不受影响）...")
    print(sudo(c, f"launchctl unload {DAEMON_PLIST} 2>/dev/null; "
                  f"launchctl unload /var/jb/Library/LaunchDaemons/{OLD_DAEMON_LABEL}.plist 2>/dev/null; "
                  f"rm -f {DAEMON_PLIST} /var/jb/Library/LaunchDaemons/{OLD_DAEMON_LABEL}.plist "
                  f"{NEW_SERVER} {OLD_SERVER} {NEW_AGENT}; rmdir {NEW_AGENT_DIR} 2>/dev/null; "
                  f"rm -f /tmp/systemagentd /tmp/frida-agent.dylib /tmp/server.ent.plist; echo reverted"))
    print(sudo(c, "ps aux | grep -v grep | grep -E 'frida-server|systemagentd|coreservd' || echo none"))
    c.close()


def set_default():
    """⚠ 危险/不推荐:把魔改版改绑 27042。connect.py 实测记录 --set-default 抢 27042 曾导致内核 panic / 掉越狱!
    除非确切需要 frida.get_usb_device() 直连魔改版,否则**不要用**——魔改版默认 27045 并存即可,
    抗检测 App 走 add_remote_device('127.0.0.1:27045')(先 tidevice relay 27045 27045)。
    原版文件保留,只是 daemon 停;随时 --restore-default 复原。"""
    import base64
    c = ssh()
    print("[1/4] 停原版 frida-server daemon（27042 让出）...")
    print(sudo(c, f"launchctl unload {ORIG_DAEMON} && echo orig-unloaded; "
                  f"sleep 1; ps aux|grep -v grep|grep '/usr/sbin/frida-server' || echo 'orig stopped'"))
    print("[2/4] 魔改版 daemon 改绑 27042 ...")
    b64 = base64.b64encode(make_plist(27042).encode()).decode()
    print(sudo(c, f"echo {b64} | base64 -d > {DAEMON_PLIST} && echo plist-updated"))
    print("[3/4] 重载魔改版 daemon ...")
    print(sudo(c, f"launchctl unload {DAEMON_PLIST} 2>/dev/null; launchctl load {DAEMON_PLIST} && echo reloaded; "
                  f"sleep 1; ps aux|grep -v grep|grep systemagentd || echo 'NOT RUNNING'"))
    print("[4/4] 完成。现在 27042=魔改版，frida.get_usb_device() 直连魔改版。")
    print("  验证:  python deploy_frida.py --verify-default")
    c.close()


def restore_default():
    """复原：魔改版改回 27045，重载原版 daemon(27042)。"""
    import base64
    c = ssh()
    print("[1/3] 魔改版改回 27045 ...")
    b64 = base64.b64encode(make_plist(NEW_PORT).encode()).decode()
    print(sudo(c, f"echo {b64} | base64 -d > {DAEMON_PLIST} && launchctl unload {DAEMON_PLIST} 2>/dev/null; "
                  f"launchctl load {DAEMON_PLIST} && echo modded-back-to-27045"))
    print("[2/3] 重载原版 frida-server daemon(27042) ...")
    print(sudo(c, f"launchctl load {ORIG_DAEMON} && echo orig-reloaded; sleep 1; "
                  f"ps aux|grep -v grep|grep '/usr/sbin/frida-server' || echo 'orig NOT running'"))
    print("[3/3] 复原完成：27042=原版，27045=魔改版。")
    c.close()


def verify_default():
    """验证 USB 默认(27042)现在是魔改版：spawn+inject 应通，且 agent 走 frida-2.0。"""
    import frida, time
    d = frida.get_usb_device(timeout=10)
    print("get_usb_device ->", d.name)
    pid = d.spawn(["com.apple.Preferences"]); s = d.attach(pid)
    sc = s.create_script("send({pid:Process.id, arch:Process.arch});")
    got = {}
    sc.on("message", lambda m, dd: got.update(m.get("payload", {})))
    sc.load(); d.resume(pid); time.sleep(0.5); s.detach()
    try: d.kill(pid)
    except Exception: pass
    print("USB 默认 spawn+inject:", "OK ✅ (魔改版已是默认)" if got else "FAIL", got)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--deploy", action="store_true")
    ap.add_argument("--test", action="store_true")
    ap.add_argument("--revert", action="store_true")
    ap.add_argument("--set-default", dest="set_default", action="store_true", help="魔改版绑 27042 设为默认")
    ap.add_argument("--restore-default", dest="restore_default", action="store_true", help="复原原版为默认")
    ap.add_argument("--verify-default", dest="verify_default", action="store_true")
    a = ap.parse_args()
    if a.deploy: deploy()
    elif a.test: test()
    elif a.revert: revert()
    elif a.set_default: set_default()
    elif a.restore_default: restore_default()
    elif a.verify_default: verify_default()
    else: ap.print_help()


if __name__ == "__main__":
    sys.exit(main())
