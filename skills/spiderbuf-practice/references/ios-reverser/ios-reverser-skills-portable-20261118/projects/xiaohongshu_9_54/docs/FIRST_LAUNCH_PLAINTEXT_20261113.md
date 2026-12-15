# 真机首启明文闭环（第 1、2 项）— 2026-11-13

来源：`artifacts/final_full_20261113/events.jsonl`（12,701 events；另有 `final_firstlaunch_20261112/` 同型样本）
条件：清 data/group/keychain 后，真机同一次首启内人工点“同意”；只挂**安全 hook**
`hooks/_safe_capture2.js` = `_mua_globals_only.js` + `_reqhdr_writes.js`（不 hook env、不 hook 0x1035cc790、不挂全量网络层）。
判官：首启 as.rnote 链完整出现 + 明文可重加密回原密文。

## 1. 第 1 项：MUA/body env 明文已闭合（新首启样本）

同一 launch 捕获 MUA globals（salt/priv/k/shared），再解 `x-mini-mua` 与 body `d`：

### 1.1 x-mini-mua env

| 阶段 | MUA `c` | env 键数 | blob 长度 | 解密 | 重加密回原 blob |
|---|---:|---:|---:|---|---|
| cfg | 27 | 13 | 214 | OK | 逐字节一致 |
| update_device | 29 | 13 | 214 | OK | 逐字节一致 |
| register | 31 | 13 | 214 | OK | 逐字节一致 |
| activate | 37 | 13 | 214 | OK | 逐字节一致 |
| profile | 66 | 34 | 598 | OK | 逐字节一致 |

产物：`artifacts/final_full_20261113/mua_env/env_*.json`、`mua_decrypt_report.json`；`artifacts/final_firstlaunch_20261112/mua_env2/` 为同型 235/598 样本。

13 键键集与 `pure/env_templates/mua_env_954.json` 完全一致；34 键键集与
`mua_env_954_profile.json` 完全一致。值差异为真机运行时（x21/x4/x46/x81/x82/x83/x97/x98/x99 等），不是 schema 差异。

对比 golden 2142（只能看长度）：真机 236/599；本次首启早期 blob 214、profile 598（同型前一轮 235/598）。差异来自 env 值/压缩，结构、阶段、键集一致。

### 1.2 body `d` env（register/profile）

| 请求 | d b64 长度 | env 键数 | plaintext 长度 | 解密 | 重加密回原 d |
|---|---:|---:|---:|---|---|
| register | 683 | 29 | 849 | OK | 逐字节一致 |
| profile | 7104 | 99 | 10306 | OK | 逐字节一致 |

- register 29 键与 `register_env_954.json` 完全同键集；golden 2142 register `d` 也正好是 683 b64。
- profile 99 键：含 `x80`、`x81`，比模板少 `x32/x33`（本次首启未带这两个可选键）；golden 2142 profile `d` 7083，本次 7104，差 21 b64，属值/可选键差异。
- 产物：`artifacts/final_full_20261113/mua_env/` 与 `artifacts/final_firstlaunch_20261112/mua_env2/` 的 body d 明文。

结论：第 1 项对**本次真机首启**已闭合——MUA env（13/34 键）与 body d env（29/99 键）都有明文，且用捕获的 shared 能逐字节重加密回原密文。golden 2142 的 priv 仍无法追溯，但同一 App/同一首启语义的明文样本已拿到。

## 2. 第 2 项：update_device / activate 请求头（协议层）已闭合

`_reqhdr_writes.js` 在 `NSMutableURLRequest` 写入点抓到头/体；本次首启：

| 端点 | Method | 头数 | body len |
|---|---|---:|---:|
| update_device | POST | 25（含 shield） | 83 |
| activate | POST | 25（含 shield） | 260 |
| cfg | POST | 7 | 126 |
| register | POST | 7 | 986 |
| gch | POST | 4 | 489 |
| profile | POST | 8 | 7542 |
| prb | POST | 8 | 608 |

update_device 关键头：`User-Agent`（富 UA）、`Content-Type` 表单、`x-legacy-did`、`x-legacy-fid=`、`xy-platform-info`、`xy-common-params`（gid/did 空）、`xy-scene=point=85594&fs=1`、`xy-business-params=preferred_content_language=zh_cn`、`X-Net-Core=crn`、`Mode=gslb`、`X-raw-ptr=0`、`X-Ext-XHS-TrackerType=1`、`X-EXT-XHS-ClientClientAccept`、`X-B3-TraceId`、`x-xray-traceid`、`x-mini-mua/nsig/sig/s1`、**`shield`（122 字符，XYjv4AB1…）**。
activate 同套 24 头，body =
`after_register=0&client_public_key_base64=…&did_cur_value=&extra_data=%7B%22systemFontSize%22%3A17%7D&idfa=000…&idfv=…&install_first_open=1&source=0`。

与 2026-09-09 fixture 对比：

- update：25（含 shield）vs 24；缺 `Content-Length`（可由 body 83B 补）；多 `Transfer-Encoding`、`X-EXT-XHS-ClientClientAccept`。
- activate：25（含 shield）vs 25；缺 `Content-Length`（body 260B）、`x-mini-gid`（register/activate 并发，gid 尚未返回）；多 `Transfer-Encoding`、`X-EXT-XHS-ClientClientAccept`。
- `Mode` 本次为 `gslb`，09-09 fixture 为 `rawIp`；两种都出现过，属连接策略变化。
- activate 本次没有 `x-mini-gid`：register 与 activate 并发，gid 尚未返回；09-09 fixture 的 activate 带 gid 是不同 launch 时序。

**边界**：`shield` 不在 `NSMutableURLRequest` 上，已用 `_shield_hook.js` 在 `XYSSHandle reqAuthorityWithHeaders:request:bodyData:` 返回值抓到（update/activate 各 1 个，122 字符），因此 wire 头已闭合。`Content-Length` 未在 URLRequest 上显式出现，但 body 长度确定；activate 的 `x-mini-gid` 缺失是本次并发时序，不是 hook 缺口。

产物：
- `artifacts/final_firstlaunch_20261112/headers_by_url/update_device.json`
- `artifacts/final_firstlaunch_20261112/headers_by_url/activate.json`
- `artifacts/final_firstlaunch_20261112/headers_by_url/first_launch_all.json`
- 解析：`scripts/pure_ops/extract_req_headers.py`
- MUA 解密：`scripts/pure_ops/decrypt_firstlaunch_mua.py`

## 3. 过程教训（已落地）

1. `_env_cc790.js` 单独加载即被 `coreservd` SIGKILL（app crash `07:39`）；永久移除，不再挂 0x1035cc790。
2. `_mua_env_attach.js` 的 env hook 在首启 env 构建时会停住（只出 env_in len=61）；改为只读 globals 后稳定。
3. `zero_capture.py` 的 300s 保活期内，必须保持设备解锁、App 前台；auto-lock/切后台会让点击无效。
4. `_reqhdr_writes` 的 `btoa` 在 QJS 不存在；已移除 b64，仅保留 body text/len。
5. pointer 会复用，按 req 指针分组会混请求；按 URL+时间窗口合并才能还原 update/activate 全头。

## 4. 最终状态

- 第 1 项：**本次真机首启的 MUA/body env 明文闭合**（13/34、29/99 键；重加密逐字节一致）。
- 第 2 项：**wire 头闭合**；update/activate 各 25 头（含 122 字符 shield），仅 Content-Length 需由 body 长度补，activate 的 x-mini-gid 属并发时序。
- 尚未做：golden 2142 回溯解密（无 priv，物理不可能）、did 复用锚点。
