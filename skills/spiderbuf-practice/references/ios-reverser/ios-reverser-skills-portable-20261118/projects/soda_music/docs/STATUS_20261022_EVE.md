# 状态快照 2026-10-22 晚（21.3.0 动态取证）

## 版本与设备
- iPhone X / iOS 16.7.15，设备在线：SSH relay 2222、modded Frida 27045、device 7892→PC OneLite 代理（实测 200）。
- App 已被用户更新 **21.3.0**（bundle `9EBF8E49…`，数据容器 `0BF39460…`，BuildInfo release/v21.3.0），登录态保留。
- 新 binary：`ipa/SchubertAppStore_21.3.0`（377,687,120B，cryptid=1 仅首 0x1000，其余明文可读）。

## 21.3.0 重锚定（task-112 完成）
- 两个稳定 delta：**App +0xE385C、MSSDK +0xE5000**。
- 关键地址：B1 invoke 0x10CE9E218；MSSDK block 0x10CEA4F90；注册 0x10CEA4D7C；CFF 0x10CE61958/0x10CE2A11C；候选 0x10CEB54D8→0x10CEB60B0；XOR 0x10CD43B1C；ObjC setValue 0x10974C82C / setAll 0x10974C580 / addValue 0x10974C8FC / allHTTPHeaderFields 0x10974C52C；filter engine withoutLock 0x109794B68 / runFilters 0x109756F50；header copy 0x109754F64；serialize 0x10D3AB64C；vtable slot 0x112400FB8；flag 0x116062610。
- 21.3.0 全量映射：`docs/RECON_2130_20261021.md`、`devirt/sign_core/recon2130/recon_2130_final.json`。

## 21.3.0 协议复核
- 新抓包 `capture/soda_20261022_171028_np47_live`：46 TLS sessions、164 flows、api5-lq 59、200×157；头结构与 21.1.0 一致。
- `X-Argus == base64(LE32 X-Khronos)` 40/40 复核通过；新样本 `artifacts/b1_samples_2130/samples.json`（56 条）。
- License/TicketGuard 头实测：`bd-ticket-guard-client-data` 解出 `{"req_content":"ticket,path,timestamp","req_sign_ree":"…"}`；`bd-ticket-guard-server-cert-sn=533240336124694022040808462028007165443034493949`；REE 公钥完整。

## 本轮（round 24-25）关键结论
1. **三头不在 ObjC headers**：probe60 实测 52 个头名（无 x-gorgon/x-helios/x-medusa）→ TTNet/MSSDK 在 C++ map 层注入。
2. **B1 invoke 角色澄清**：args 实测含 `event_v3[][params][server_sec_ts]=…`（AppLog 事件参数）、TicketGuard 公钥 b64（`pub.BI3Y…`）等 → **B1 是 MSSDK 安全/日志加解密工具**，不是三头生成器；20+ 次/请求调用为逐项处理。
3. **signv5 静态地图**（task-120）：`http_reqsign` 0x10CD980B0、`signv5_ctrl` 0x10CDB24B8、`signpath_count` 0x10CDB2694、`enable_sign_verify` 0x10CE78A08、X-Pluto 0x10CD53F88、X-Neptune 0x10CDF5328、X-S 0x10CD53E10；流水线伪代码见 `docs/SIGNV5_2130_20261022.md`。
4. **动态对拍**：三头请求窗口内 `cff_a/cff_b/0x10CEB54D8/0x10CEB60B0` 均 0 次调用；SSL 写前 B1 74–89ms、http_reqsign ~663ms；B1/CFF arg dump 未命中三头值 → 生成点仍未定位。
5. 21.3.0 XOR 字符串批量解密：731 条（`devirt/sign_core/xor_decrypt_2130/xd_scan.json`），三头明文仍 0 命中。
6. 工具：SSL 三头明文 oracle（`SSL_write` 全模块导出 hook）、短串解码 emulator（`_emu_b1_helpers.py`，解出 post/Content-Type/POST/GET）、CFString/ObjC/C++ map 读取。

## 剩余缺口（B1 三头）
x-gorgon 26B/52hex、x-helios 36B/48b64、x-medusa 942B。现有证据指向 MSSDK VM/CFF 或 TTNet 内部签名插件；纯算需 VM 级逆向或原生生成。

## G0 传输指纹 21.3.0 复核（本轮新增）
- `capture_tls_hello_frida.py --duration 25`（21.3.0 spawn）→ **68 个 ClientHello**，输出 `artifacts/pure_client/clienthello_frida/20261022_184014`。
- JA3 与 21.1.0 pure_client profile 完全一致：`ba372925a8746de2e0d87b7966c1cd7d`（api5-lq 等）、`403ffd0e335122bee66c33c31a8eacb6`、`a62e65a940dcb337f3273e58324f14fd`、`3f4ea7e22ea2b0d68588f84a573471bd`；ALPN 均为 `['h2','http/1.1']`。
- ⇒ **传输层指纹（G0）在 21.3.0 仍成立**，pure_client tls_profile 无需变更。

## B2'/B3 在 21.3.0 的实测证据（capture 20261022_171134）
- `/passport/*` 与 `/service/2/device_register/` 全部 **200**，且请求携带完整 TicketGuard 头（bd-ticket-guard-client-cert=`pub.BI3Y…`、ree-public-key、client-data、x-tt-token）→ 服务端在 21.3.0 下接受该设备/密钥链。
- `bd-ticket-guard-client-data` 解出 JSON：`{"req_content":"ticket,path,timestamp","req_sign_ree":"YeLq…=","timestamp":1792660231,"ree_opt_ab_group":"ios_release_4010","ts_sign_ree":"ts.1.69f53c84…"}` → 与 pure_client 的 req_sign_ree 结构一致；`req_content` 为字段清单描述（ticket,path,timestamp）。
- 21.3.0 新增/存在的 MSSDK 端：`mssdk.bytedance.com /ri/report`、`/sdi/get_token`、`/pilvinen/v1/sseelfk/haku`（均 200）。
- 本次抓包未包含 ticket_guard/get_client_cert 与 `bd-ticket-guard-server-cert` 响应头（一次性注册早于本窗口）→ 服务端证书/attest 策略仍需单独 A/B 实验窗口。

## 约束/状态
- 未发任何真实点赞请求；未动登录/缓存/代理；playback 每次实验后已 kill。
- 本轮结束已 kill app；设备与 relay 保持在线。
