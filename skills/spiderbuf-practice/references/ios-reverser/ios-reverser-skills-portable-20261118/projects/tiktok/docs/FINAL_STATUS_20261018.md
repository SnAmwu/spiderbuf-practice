# TikTok 43.8.0 主线最终状态（2026-10-18 深夜快照）

> 单文件总览：已完成 / 证据 / 开放项 / 所需外部条件。详细逐轮记录见 `VM_WHITEBOX_20261018.md`、`TC_WHITEBOX.md`、`TLS_FINGERPRINT.md`。

## 一、目标与达成情况

目标主线：①纯算四神（X-Khronos/X-Gorgon/X-Ladon/X-Argus）不依赖真机出 Argus、直接请求服务端通过；
②并入交付链（lane-B 并入、verify_all 第 6 项、RPC SDK）；③设备注册全链（传输层/网络层/画像/零真机 tc，判据 new_user=1/did≠0）。

| 子目标 | 状态 | 关键证据 |
|---|---|---|
| 纯算四神 e2e（HTTP 200 + status_code=0 + total>0） | ✅ 达成（双端点） | `artifacts/pure_nokh_20261018_190730.json`（follower list，91,670B，total=12）、`pure_nokh_20261018_193127.json`（feed，status_code=0）；配方：kh=frame f12//2（不自铸）+ counter+2 + 自选 rand2/rand3/Y + 请求间隔 ≥25s |
| 交付链 | ✅ | `delivery/pkg/verify_all.py` **6/6**；`DELIVERY_README.md` v1.1（lane-B 服务端复验/边界）；`delivery/tiktok_rpc_sdk_v1.1/`（refresh/sign/sign-live） |
| 传输层指纹 | ✅ | 族 A JA3n md5 `aa50c12a5dfa717d9d6ab34e97de79d5`、**JA4 `t13d1516h1_01e830f895db_0adf69b4533f`**；生成 CH 与真机一致；TLS1.3+h2 连通 TikTok log-boot（404 真实边缘）；`scripts/tk_tls13*.py`/`tk_h2.py`；证据 `artifacts/clienthello_profile_*`、`ja4_summary_*` |
| 零真机 tc 白盒 | ✅ 达成 | `scripts/tc_whitebox_pure.py::tc_encrypt_pure(data, sec)`（Unicorn 仿 r2 代码 + 静态数据页，无设备依赖）；Lead 独立验收 **148/148 逐字节**（`artifacts/tc_pure_acceptance.json`）；服务端接受证据 `register_run_20261018_192902.json`（纯 tc → register HTTP 200 业务 JSON）；算法链：ENV32=Park–Miller(秒) → SHA-512 派生 key/IV → SHA-512(input) → AES T-table |
| 身份画像 | 6/8 | 已验证公式：device_model/resolution/disk_size/memory_size=SHA256(十进制原文)、sl/stz=MD5(原文)；`scripts/tk_identity_gen.py` 联动 body/dsign 一致性 4/4；剩 disk_mount_id/lftu |
| 注册判据 new_user=1/did≠0 | ✅ **达成**（2026-10-18 21:15） | `register_run_20261018_211528.json`：device_id=7697995598969046541 / install_id=7697995728790210318 / **new_user=1**；二次复验 `register_run_20261018_211601.json`：device_id=7697995749058364941 / new_user=1；**根因**：register body 的 `package` 必须用官方 `com.zhiliaoapp.musically`（重打包 id 会返回 did=0），首次请求返回 **307** 区域重定向，跟随并重签四头后注册成功 |

## 一·补、注册闭环细节（2026-10-18 21:15 突破）

- 触发条件：`package=com.zhiliaoapp.musically`（官方 bundle）→ 服务端 **307** 重定向到
  `log16-normal-useast5.tiktokv.us/service/2/device_register/…`（区域路由）；
- 跟随方式：按新 host/query **重签 Gorgon/Ladon/Khronos/Argus**（tc body 不变），POST 后返回 HTTP 200 / 33,654B gzip JSON：
  `device_id / install_id / new_user=1 / device_id_str / install_id_str / tnc_data`，并下发 `install_id`/`ttreq`/`store-*` Set-Cookie；
- 成功链路组件：虚拟身份（iPhone13,2/US，5 哈希一致）+ **零真机 tc**（`tc_encrypt_pure`）+ 四头纯算（Argus 用设备 lane-B 材料）
  + 族 A TLS1.3+HTTP/2 + 官方 package + 307 跟随重签；
- 复跑命令：`python scripts/tk_register_chain.py --run --tc-pure --package com.zhiliaoapp.musically --follow-redirect`；
- 此前 did=0 的解释被修正：不是环境/风控门，而是重打包 bundle id 落到无 did 授予的旧路由（真机 App 自身 did=0 同理）。

## 二、did=0 旧结论的更正（保留历史，作废原因已定位）

- 2026-10-18 21:15 前的三组 did=0 对照（虚拟/合成 cookie/真实身份）以及“真机 App 自身 did=0”，
  **根因现已定位为 register body `package` 用了重打包 bundle id**（`com.zhiliaoapp.musically.224B357WK5`），
  服务端将其路由到无 did 授予的旧链路；改用官方 `com.zhiliaoapp.musically` 并跟随 307 区域重定向后注册成功；
- 因此“越狱/出口/平台证明”假设**不作为当前阻塞项**；直连出口仍被阻断（`egress_direct_probe_*`）只影响直连方案，不影响经 Clash 的成功注册。

## 三、开放/未验证项（不影响已达成判据）

1. `disk_mount_id` / `lftu` 哈希公式（6/8 已解；疑似卷 UUID/文件时间语义）；
2. QUIC 层观测：注册成功后 App 进入可用态，可再抓 UDP/RFC9001 Initial 解密验证（当前未验证）；
3. 网络层「出口与行为」画像：仅做了出口可达性对照（直连阻断、CN 住宅代理不可达 TikTok），未做完整行为画像；
4. tc 纯实现绑定 43.8.0 的 r2 代码/数据页，跨版本需重新 dump（`artifacts/tc_whitebox_r2data/` 11 页 + manifest/sha256）。

## 四、可复现命令速查

```bash
# 交付验收（离线，6/6）
.venv/Scripts/python.exe projects/tiktok/delivery/pkg/verify_all.py
# 纯算四神 e2e（需设备 oracle 取材料；间隔 ≥25s）
set TK_TARGET=follower && .venv/Scripts/python.exe projects/tiktok/scripts/tk_pure_nokh_e2e.py
# 零真机 tc 验收（148/148）
.venv/Scripts/python.exe projects/tiktok/scripts/tk_tc_accept.py
# tc 纯实现单发
.venv/Scripts/python.exe projects/tiktok/scripts/tc_whitebox_pure.py <input_hex> <unix_sec>
# 传输层 CH/JA4 对拍
.venv/Scripts/python.exe projects/tiktok/scripts/tk_tls13_probe.py --ch-only
.venv/Scripts/python.exe projects/tiktok/scripts/tk_ja4.py
# 设备注册（判据 new_user=1/did≠0，已复验两次）
.venv/Scripts/python.exe projects/tiktok/scripts/tk_register_chain.py --run --tc-pure --package com.zhiliaoapp.musically --follow-redirect
```
