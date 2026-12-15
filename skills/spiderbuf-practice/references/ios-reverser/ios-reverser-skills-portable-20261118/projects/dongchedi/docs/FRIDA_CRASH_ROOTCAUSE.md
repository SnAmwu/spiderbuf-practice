# 懂车帝闪退根因与修复（2026-07-16）

## 结论

用户质疑成立：**此前闪退主因是连了原版 Frida（27042），不是魔改 systemagentd（27045）**。  
魔改端口 + 裸注入约束下，spawn 可稳定存活（见下方验证）。

## 根因分层

| # | 原因 | 表现 | 修复 |
|---|---|---|---|
| 1 | `frida.get_device(UDID)` / `get_usb_device()` | 连 **原版** `frida-server:27042`，agent 特征（`gum-js-loop` / `FridaAgent` / `frida-1.0`）被检测 → **秒退** | 统一 `frida_conn.get_device()` → `add_remote_device("127.0.0.1:27045")` |
| 2 | 主机全局 frida 16.x | ProtocolError / 行为异常 | 只用 `.venv` frida **17.15.3** |
| 3 | 裸注入脚本用 `ObjC` / `require` | frida 17 无 bridge → 脚本炸或进程不稳 | 纯 `Interceptor` / 先 `frida-compile` |
| 4 | `Stalker.transform`、钩 `eacbe90` / `eabf0a0`、深读非法指针 | destroy script / 闪退 | 禁这些钩；浅扫 + 已知安全点 |
| 5 | attach 后台挂起进程 | 固定 ~25s 超时（非检测） | **spawn 优先** |

## 验证（本轮）

```
systemagentd -l 127.0.0.1:27045  ✅ 在跑（与原版 27042 并存）
host: .venv frida 17.15.3 + tidevice relay 27045
spawn com.ss.ios.auto + 裸 JS（ping/enumerateModules）
  → 3s/5s 进程仍在，rpc.ping=pong，RESULT STABLE
```

产物：`artifacts/frida_modded_spawn_stable.json`  
全离线头 e2e（无 Frida）：`artifacts/e2e_full_offline_success.json`（见 `SIGN_PURE_IOS.md` §4.2）

## 统一入口

- `projects/dongchedi/scripts/frida_conn.py`
- 文档：`docs/FRIDA_MODDED.md`
- 记忆：`.claude/memory/modded-frida-deployed.md`

**禁止** `deploy_frida.py --set-default` 抢 27042（曾内核 panic / 掉越狱）。

## 永久加固（库存 27042，2026-07-16）

原版 plist 默认 `RunAtLoad=true` + `KeepAlive=true` → **每次重启**都会再拉起 `frida-server:27042`。仅改键值仍可能被 `launchctl load` 捡回。

**已落盘**（`artifacts/frida_stock_disabled_permanent.json`）：

```sh
launchctl unload /var/jb/Library/LaunchDaemons/re.frida.server.plist 2>/dev/null
launchctl remove re.frida.server 2>/dev/null
# 原 KeepAlive 备份：re.frida.server.plist.bak-keepalive
mv /var/jb/Library/LaunchDaemons/re.frida.server.plist \
   /var/jb/Library/LaunchDaemons/re.frida.server.plist.DISABLED
```

| 路径 | 作用 |
|---|---|
| `…/re.frida.server.plist.DISABLED` | launchd **不加载**（非 `.plist` 后缀） |
| `…/re.frida.server.plist.bak-keepalive` | 原始 KeepAlive=true 备份 |
| `…/re.coreload.svc.plist` | 魔改 `systemagentd:27045`（KeepAlive） |

**重启后检查**（应不必再 unload）：

```sh
launchctl list | grep -iE 'frida|coreload'   # 仅 re.coreload.svc
ps aux | grep -E 'frida-server|systemagentd' | grep -v grep
# 期望：只有 systemagentd -l 127.0.0.1:27045
```

若仍见库存：`scripts/ensure_modded_frida.py` → `artifacts/ensure_modded_frida_latest.json`。  
主机：`tidevice relay 27045` + `frida_conn.get_device()`。

**恢复库存（一般不需要）**：`.DISABLED` 改回 `.plist`（或从 `.bak-keepalive` 拷回）后 `launchctl load`。

> 注：裸注入稳 ≠ 重 ObjC oracle 钩一定稳；采集仍须禁 Stalker.transform / `eacbe90` / `eabf0a0` / 深读非法指针。
