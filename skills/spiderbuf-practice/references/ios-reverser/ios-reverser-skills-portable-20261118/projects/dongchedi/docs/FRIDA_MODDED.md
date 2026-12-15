# 懂车帝必须走魔改 Frida

## 结论（2026-07-16）

此前采集脚本用 `frida.get_device(UDID)` / USB 默认，连的是**原版** `frida-server:27042`，不是反检测魔改。懂车帝对 Frida 特征敏感，原版注入易闪退。

**已验证**：魔改 27045 + spawn 裸注入 → 进程 5s 稳定（`artifacts/frida_modded_spawn_stable.json`）。根因详表：`FRIDA_CRASH_ROOTCAUSE.md`。

| | 原版（勿用于懂车帝） | 魔改（必用） |
|---|---|---|
| 进程 | `/var/jb/usr/sbin/frida-server` | `/var/jb/usr/sbin/systemagentd` |
| daemon | `re.frida.server` | `re.coreload.svc` |
| 端口 | 27042（USB 默认） | **27045** |
| host 连接 | `get_usb_device()` / `get_device(UDID)` | `add_remote_device("127.0.0.1:27045")` |

## 安全 spawn 步骤

```powershell
# 0) 主机用项目 venv（frida 17.15.3）
# 1) 设备确认魔改进程（若无则 load plist，见下）
# 2) 主机转发（若未开）
.venv\Scripts\tidevice.exe relay 27045 27045

# 3) 采集入口（内部已走 frida_conn → 27045）
.venv\Scripts\python.exe projects\dongchedi\scripts\sign_oracle_spawn.py
.venv\Scripts\python.exe projects\dongchedi\scripts\capture.py 50
```

统一入口：`projects/dongchedi/scripts/frida_conn.py` 的 `get_device()`。  
根目录也可：`.venv\Scripts\python.exe connect.py`（默认即连接魔改 27045）。

### 设备端启动魔改 + 永久禁用库存

```sh
# 魔改：
launchctl load /var/jb/Library/LaunchDaemons/re.coreload.svc.plist
ps aux | grep systemagentd   # 期望 systemagentd -l 127.0.0.1:27045

# 库存（勿再 KeepAlive）：plist 已改名为
#   /var/jb/Library/LaunchDaemons/re.frida.server.plist.DISABLED
# （内含 Disabled=true / KeepAlive=false / RunAtLoad=false）
# 备份原 KeepAlive=true：*.bak-keepalive
```

主机一键加固/自检：

```powershell
.\.venv\Scripts\python.exe projects\dongchedi\scripts\ensure_modded_frida.py
# 产物: artifacts/ensure_modded_frida_latest.json
```

**禁止** `deploy_frida.py --set-default` 抢 27042（曾导致内核 panic / 掉越狱）。  
**禁止** 恢复 `re.frida.server.plist` 且 KeepAlive=true（重启后会再起 27042 → 懂车帝闪退）。

## 闪退常见因（与端口无关时）

禁用运行时钩：

- `Stalker.transform`
- `eacbe90` / `eabf0a0`
- 深读非法指针 / 深扫 `ea5af50`
- 裸 `create_script` 里用全局 `ObjC` / `require`（frida 17 无 bridge；用纯 `Interceptor` 或先 `frida-compile`）

优先 **spawn**（勿 attach 后台挂起进程）。e2e 勿高频重试无效签名请求。
