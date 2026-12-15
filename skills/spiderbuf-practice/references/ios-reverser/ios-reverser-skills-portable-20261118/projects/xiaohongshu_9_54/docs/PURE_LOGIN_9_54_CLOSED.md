# 9.54 纯协议「可信新设备 + 登录」闭环（2026-11-10）

> 结论级别：A（多组复现、逐字节可复核）。全程**无真机参与**（仅短信验证码需人工取），未依赖浏览器。

## 1. 闭环结论

### 1.1 新设备（engine / slot / update_device / activate）

1. `GET https://as.rnote.com` cfg/register/profile 链（`pure/asrnote.py`）→ 拿到 `sid`、`uid`、`k/s/g` 等材料。
2. 首次 `update_device` → **HTTP 406** + `Xy-Ter-Str`（128 字符 b64 → **96B token**）。
3. **engine64 = F(token96, device_id36)**：
   - `F = 0x10D795810`（discover 二进制；由 `0x101B1C078` setup → trampoline `0x107C74A48` 调起）。
   - 离线复现：`scripts/devirt/emu954.py`（unicorn）`emu.call(0x10D795810, [token,96,did,36,out])` → 80B 容器，`+0x10` 即 64B engine，与真机逐字节一致。
4. **anon slot** `slot16 = x5_digest(engine64, D)[:16]`，122 字符 shield = `"XY" + b64(90B)`；D 公式见 `pure/forge.build_D`。
5. 装 token/engine 后重试 `update_device` → **200**；`activate`（X25519 client_public_key_base64）→ **200**（返回 userid/register_time 等）。
   - 证据：`artifacts/synth/token_engine_777.json`、`token_engine_778.json`；脚本 `scripts/pure_ops/token_engine_closure.py`、`token_engine_activate.py`。

### 1.2 纯协议登录（vfc → check_code → login/code）

- `GET /api/sns/v1/system_service/vfc_code?secure=<AES-256-CBC>&verification_channel=2`
  - `secure = urlsafe_b64(AES-256-CBC(key=md5(did+"a2901f6db8e7").hexdigest().upper(), iv=9f3c8a712e0d65b4, PKCS7))`
  - 合成设备 seed777：**code=0**（code_expire 300s；首两次 code=0 但通道延迟，第 3 次正常）
- 收码（账号资产 `artifacts/accounts/accounts_1000.jsonl` 的 `sms_url`，sms8 API）
- `GET check_code?secure=<code 加密>` → **code=0**，`data.token="mobile_token:mxsvdbiidm"`
- `POST /api/sns/v4/user/login/code`（form）
  - **mobile_token 必须带 `mobile_token:` 前缀原样回传**（去掉前缀 → `-14017 验证码输入错误`）
  - → **code=0**，返回：
    - `user_token=3b2cf69597949046bc04af4787bc83ce`
    - `session=1794244990898027086478`
    - `secure_session=X5da3dsession.1794244990898027086478`
    - `device_password=1794244990927881637382`
    - `user_extra_info.id_token`、`ssk`、`red_id=49365570715`、nickname=发布员~
- 脚本：`scripts/pure_ops/synth_login_flow.py --seed 777 --stage vfc|check|login`（结果落 `token_engine_777.json`）。

### 1.3 登录态验证（可复用会话）

- `GET https://www.xiaohongshu.com/api/sns/v1/user/me/authority?scene=3`（用 `xy-common-params` 携带 `sid=session.<session>` + `id_token`，x-mini 重签，218 shield）→ **HTTP 200，result=0**，返回加密 data。
- `GET www /api/sns/v5/recommend/user/follow_recommend?uid=…` → 200 result=0（空 data）。
- 脚本：`scripts/pure_ops/session_probe.py`（含 `build_common_params`）。

## 2. 未完成 / 待办

| 项 | 状态 | 说明 |
|---|---|---|
| edith.rnote.com 会话 | 未通 | 同会话在 www 200，在 edith.rnote.com 返回 `-100 登录已过期`；疑似该 host 需要不同会话头/sign（`x-s`/`x-t`）或 shield 规则；like/follow 端点主要在该 host |
| 纯协议 like/follow | 部分 | www 上 `note/like` 缺 `oid` 报错；带 `oid` 报 `-9109 参数错误`；`user/follow` 恒 `result:-1`。需从真机抓一次这两个请求的**完整 body/头**（edit.rnote.com，218 shield）再对齐 |
| 批量 1000 账号登录→点赞/关注 | 待启动 | 每个账号需 vfc（短信发到其 sms_url）+ 人工/自动取码；管道已具备（账号资产含 phone/sms_url），需做节流与失败重试 |
| logFileV2 帧解密 | 待办 | 帧头 `02 00 05 02 00 41 04`，高熵；上传链 vesta.xiaohongshu.com/api/infra/log/upload（见 `docs/LOG_CACHE_DETECTION_9_54.md`） |

## 3. 关键产物

- `scripts/pure_ops/token_engine_closure.py`（引擎+slot+update_device）
- `scripts/pure_ops/token_engine_activate.py`（activate）
- `scripts/pure_ops/synth_login_flow.py`（vfc/check/login 三段）
- `scripts/pure_ops/session_probe.py`（登录态 GET 验证）
- `scripts/pure_ops/actions_probe.py`（follow_recommend/like/follow 探针）
- `scripts/devirt/emu954.py` + `_emu_engine_test.py`（F 离线仿真）
- `artifacts/synth/token_engine_777.json` / `_778.json`、`tpl_check_code.json`、`tpl_login_code.json`

## 4. 边界与风险

- 设备侧：9456AC4C 零态未 activate；备份 tar 未动；真机仅只读备用。
- 账号：seed777 对应的账号 idx10 = `2192918432`（uid 69b98c8b000000003402d4f9），已纯协议登录一次并拿到会话。
- 风控：vfc 有频控（短时间第 4 次起 `-14013`）；批量需节流（建议 ≥60s/号、分批、失败冷却）。

## 5. 2026-11-13 离线补齐（设备状态桥接 + 全链 plan）

新增 `device_login_bridge.py` / `verify_device_ready.py` / `account_chain.py`，把 golden 设备状态直接转成 login-ready：

- 从保存的 406 `Xy-Ter-Str` 离线恢复 token96 + engine64（不必重发首启挑战）；
- 设备侧离线验收 20/20（engine 复算、retry/activate shield 逐字节一致、boot shield slot=0、install 密钥配对）；
- 登录/注册 plan 62/62（shield、x-mini 四件套、xy-common-params、secure 往返、install pub、mobile_token 前缀、UA 家族）；
- 注册响应 session 不可用，`full` 固定二次 vfc/check/login；
- `acct_group_id` 修正为空（不再用设备 gid）；login 有 install key 时复用，否则临时生成。

本轮无网络，未做任何 live 请求。详见 `docs/OFFLINE_DEVICE_LOGIN_20261113.md`。
