#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""组装 Frida.app 并打包成 Frida.tipa(TrollStore 安装用)。
可执行体 = 已用 rcodesign 签了最小权限的 frida-server.signed。
"""
import os, shutil, zipfile, sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)

base = 'tipa-build'
appdir = os.path.join(base, 'Payload', 'Frida.app')
if os.path.isdir(base):
    shutil.rmtree(base)
os.makedirs(appdir)

exe_src = 'frida-server.signed'
if not os.path.exists(exe_src):
    print('[!] 缺 frida-server.signed，先跑签名步骤'); sys.exit(1)
shutil.copyfile(exe_src, os.path.join(appdir, 'frida-server'))

INFO = '''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleExecutable</key><string>frida-server</string>
    <key>CFBundleIdentifier</key><string>re.frida.server</string>
    <key>CFBundleName</key><string>Frida</string>
    <key>CFBundleDisplayName</key><string>Frida</string>
    <key>CFBundleVersion</key><string>17.15.3</string>
    <key>CFBundleShortVersionString</key><string>17.15.3</string>
    <key>CFBundlePackageType</key><string>APPL</string>
    <key>CFBundleSupportedPlatforms</key><array><string>iPhoneOS</string></array>
    <key>LSRequiresIPhoneOS</key><true/>
    <key>MinimumOSVersion</key><string>14.0</string>
    <key>UIDeviceFamily</key><array><integer>1</integer><integer>2</integer></array>
    <key>CFBundleInfoDictionaryVersion</key><string>6.0</string>
</dict>
</plist>
'''
with open(os.path.join(appdir, 'Info.plist'), 'w', encoding='utf-8') as f:
    f.write(INFO)

out = 'Frida.tipa'
if os.path.exists(out):
    os.remove(out)
with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
    for root, _, files in os.walk(base):
        for fn in files:
            p = os.path.join(root, fn)
            arc = os.path.relpath(p, base).replace(os.sep, '/')
            z.write(p, arc)

print('Frida.tipa 打包完成:', os.path.getsize(out), 'bytes')
with zipfile.ZipFile(out) as z:
    for n in z.namelist():
        print('  ', n)
