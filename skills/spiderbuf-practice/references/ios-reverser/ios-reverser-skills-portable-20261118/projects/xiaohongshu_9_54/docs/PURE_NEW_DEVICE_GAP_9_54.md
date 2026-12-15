# 9.54 纯协议「可信新设备」缺口清单（对低版本项目实施考古后）

> 2026-11-09。目标（用户 m10625）：不再依赖真机/浏览器，纯协议生成一台**每次可信的新设备**：
> 本地身份 → as.rnote 注册 → 铸 shield token → activate → vfc/check/login → 点赞/关注。
> 本文对比 `projects/xiaohongshu`（9.38/9.44/9.45 时代）已跑通的实现，列出 9.54 缺什么、对应证据与落地顺序。

## 1. 本轮新证实（A 级）

### 1.1 9.54 secure(AuthEncrypt) = did 派生，与旧版同源
- 公式（旧项目 `scripts/secure_gen.py` 在 9.45.2 钉死，9.54 真机 blob 双向复验一致）：
  ```
  SALT  = "a2901f6db8e7"
  key   = md5(DID + SALT).hexdigest().upper()   # 32 字符 ASCII = AES-256 key
  IV    = b"9f3c8a712e0d65b4"                    # 固定
  ct    = AES-256-CBC(key, IV, PKCS7pad(PT))
  secure= base64url(ct)                          # 无 IV 前缀、去 padding
  ```
- 实证：`md5("A4A86D77-FD4E-42AA-B450-E286166ABF79a2901f6db8e7").upper() == D0D16B69BFB2F5B2B9E737D47C8BDDC5`
  —— 与 9.54 真机 CCCrypt 抓到的 key 完全一致；IV 亦一致（二进制 VA `0x115d492b0`）。
- **意义**：不需要服务器下发密钥；换 did 即换 key。旧经验「`-9109` = secure 的 did 与请求头 deviceId 不一致」同样适用。
- 已落地：`pure/secure.py`（make_key / gen_secure / parse_secure / vfc_pt / check_code_pt / self_test），
  自测 PASS：真机 vfc secure `sHoYhK…`（phone 2192918432）解密 + 重加密逐字节回归。

### 1.2 Xy-Ter-Str = 服务器按 did 铸发的 96B token（旧项目实证，9.54 观察一致）
- 旧流程（`docs/HANDOFF_2026-08-26.md` 增补15）：fresh did **不带 shield** 打 activate → HTTP **406** + 响应头 `Xy-Ter-Str`（128 字符 b64 = 96B token）→ 存 `dev.shield_token` → 带 shield 再打 activate → **200**。token 与 did 强配对。
- 9.54 观察一致：vfc/check_code 的 406 响应头 `xy-ter-str` 恰为 128 字符（本机 = 96B token 的 b64 `tEuHBxpz…`）。
- **缺口**：9.54 的 shield（`"XY"+b64(raw162)`，RC4-KS160 体系）里 96B token 落在哪个字段/派生（x5/x6/x7 尾巴/trailer/v2）尚未闭合——现由 devirt954 攻坚（x7 双变体）。

## 2. 旧项目已跑通、9.54 需要移植的模块

`projects/xiaohongshu/scripts/xhs_device.py`（1450 行）完整链路：
```
cfg → register(gid) → profile(u) → mint shield(406 Xy-Ter-Str) → activate(sid/user_token/id_token)
→ prb → edith_config → device_params → dvf(gch/vat) → user_authority → cold_start
→ warmup_before_vfc → vfc_secure_query → check_code → login_code → like/follow
```
配套：
- `forge97.py`（97 键 TI env 伪造）、`forge_fingerprint.py`（did/u/serial/launch_id 生成）、`ti_env.py`（31 键运行时取值）。
- `warmup_v4`：116 端点预热（浏览环 / metrics / history / **lng protobuf 遥测** / apm），`lng/api/collect` 接受合成设备快照 200/code0。
- 血泪结论：合成设备 VFC 出码失败的根因是**设备画像/行为面**（真机 did + 自有密钥材料发码即中）；`GET` 族 406 的坑是 shield 材料未包含 query。

## 3. 9.54 缺口清单（落地顺序）

| # | 缺口 | 现状 | 补齐动作 |
|---|------|------|----------|
| 1 | 9.54 设备身份/forge | 有阶段一文档（TI env 9.54 新字段 x106/x107/x110/x111/x297 + Lua 证据引擎）与 did/oneid 静态结论 | 写 `pure/forge54.py`：did/idfv/u/launch_id/serial 生成规则 + env97 9.54 版（新字段语义 + Lua riskResult） |
| 2 | as.rnote 9.54 纯注册链 | `oracle/asrnote_corpus.jsonl`（47 req/93 resp）+ 阶段一 LINEAGE/STATIC_ENTRY；d/vd/k/s/e、mua、vd 均已闭合；X25519/AES/zlib 管线有 | 写 `pure/asrnote.py`：cfg/register/profile/prb(/dvf)，自造 X25519 keypair（PEER_PUB 常量 c9b68a… 复用），解析 gid/u/r/t |
| 3 | 铸 shield token + token→shield 映射 | 406 铸发机制明确；9.54 shield 的 x7 双变体/字段校验在攻坚（devirt954）；`pure/shield.py` 已有 KS160/PT 布局 | 待 devirt 结论后把 token 注入 shield 生成；live 判官：activate/vfc 从 406 → 200 |
| 4 | activate 链（sid/user_token/id_token/cookie 埋点） | sid 公式已闭合（`pure/sid.py`）；activate 端点/表单需 9.54 抓包或静态 | 补 activate 实现 + cookie 解析；注意 secure/did 绑定 |
| 5 | 行为面 warmup/telemetry | 旧 `warmup_v4` 116 端点可用，但 9.54 端点/字段可能变化 | 移植 warmup 到 9.54，先 lng protobuf + metrics/history；VFC 出码用它提可信度 |
| 6 | App Attest / DeviceCheck | 旧项目未过闸但基本注册+发码可用；是否需要待判 | 先按「非必需」推进；若 activate 卡 attest 再评估 |

## 4. 现成资产（9.54 项目内）
- `pure/`：signer / s1_local / lane16 / mua / d / vd / cfg / sid / shield / secure（本轮新增）/ xyter。
- `oracle/`：sign_corpus（1636+194 条）、internal_hmac、asrnote_corpus、d_corpus、internal_mua_roundtrip、sign_corpus_20261108。
- `capture/`：全链抓包（含 18:22 登出态 vfc/check/login gold，`artifacts/login_gold/login_chain.json`）。
- `scripts/pure_ops/`：native_request、replay_login_req、pure_login_test、pure_vfc_flow、shield_matrix、shield_field_matrix、diag_resign_sameurl。
- 旧项目可抄：`projects/xiaohongshu/scripts/{xhs_device.py, secure_gen.py, forge97.py, forge_fingerprint.py, ti_env.py, warmup_v2/v4}`。

## 5. 验收判官
- 每步 live：as.rnote cfg/register 200；activate 406→（取 Xy-Ter-Str）→200；vfc_code 200（短信下发）；check_code 200 且 `token=mobile_token:…`；login/code 200 且返回 secure_session/device_password/ssk/id_token；首页 homefeed 200；like/follow code=0。
- 全流程无真机/浏览器/中间态取值；设备材料全部本地生成（PEER_PUB、SALT、IV、RC4 key 均为常量，已在 pure/ 中）。
