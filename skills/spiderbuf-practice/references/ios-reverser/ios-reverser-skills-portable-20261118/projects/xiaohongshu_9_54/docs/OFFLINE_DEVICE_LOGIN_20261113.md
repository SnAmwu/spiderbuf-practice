# 设备注册补齐 + 登录/注册全链（离线闭合）— 2026-11-13

> 本轮前提：**网络不可用**。未发任何线上请求、未用短信、未动真机/App/Keychain。
> 只做离线构造、状态桥接、逐字节复核与 dry-run 计划；live 阶段待网络恢复后由 `--execute` 显式开启。

## 1. 设备侧补齐

### 1.1 金链状态补写 `token96` / `engine64`

`scripts/pure_ops/device_golden_chain.py` 在 406 挑战后、重试前落盘：

- `token96`：`Xy-Ter-Str`（128 字符 b64 → 96B）；
- `engine`：`F(token96, device_id36)` 的 64B 结果；
- `update_device_ter` / `activate_ter`：原始挑战头，便于离线重算；
- 即使重试失败也先 `_save()`，避免“只留 406、下次重跑又烧一次首启”。

历史状态 `artifacts/synth/device_golden_2026111214.json` 没有 engine，但保存了 406 响应头，因此可离线恢复，不需要重发请求。

### 1.2 桥接：`device_login_bridge.py`

`scripts/pure_ops/device_login_bridge.py` 把完成设备注册的状态转换为 `login_ready_*.json`：

| 输出 | 来源/规则 |
|---|---|
| `engine` | 优先 state.engine；否则从 steps 里的 406 `xy-ter-str` 解码 token96 → `engine_from_token` |
| `dev.table.private_key/public_key` | `install_priv_hex/install_pub_hex`（activate 用的 install 级 X25519） |
| `dev.gid/u/sid/uid/did32` | 顶层注册/激活结果 |
| `dev.ua` | 置空：golden 链留下的是 as.\* 的 CFNetwork UA，不能覆盖 edith/www 登录模板的 rich UA |
| `device_session` | activate 返回的 sid/uid/secure_session/user_token/ssk/did 基线 |
| `phone/sms_url` | `artifacts/accounts/accounts_1000.jsonl` 指定 idx |

生成（历史状态离线桥接）：

```bash
python scripts/pure_ops/device_login_bridge.py \
  --state artifacts/synth/device_golden_2026111214.json \
  --account-idx 711 \
  --out artifacts/synth/login_ready_2026111214.json
```

新跑金链时可直接一步导出（成功后才写）：

```bash
python scripts/pure_ops/device_golden_chain.py --execute \
  --seed 20261113 --ready-out artifacts/synth/login_ready_20261113.json --account-idx 711
```

### 1.3 离线验收门：`verify_device_ready.py`

`scripts/pure_ops/verify_device_ready.py` 只用保存的线上真值复核，不发包：

```bash
python scripts/pure_ops/verify_device_ready.py \
  --source artifacts/synth/device_golden_2026111214.json \
  --ready artifacts/synth/login_ready_2026111214.json
```

本次结果 **20/20 PASS**（报告 `artifacts/synth/verify_device_ready_2026111214.json`）：

- `engine == F(token96, device_id)`：用 `emu954` 重新计算，与桥接值一致；
- `update_device_retry`、`activate` 的 122 字符 shield **槽位与整串逐字节一致**（v1 时间戳从 shield 自身解码后重建）；
- 首条 `update_device` boot shield：slot 全 0、device_id 匹配；
- install 公钥 == X25519(install 私钥)；
- gid 56 hex / did32 32 hex / u 40 hex / uid 24 hex / sid `session.<digits>` / activate secure_session、user_token 形状；
- `secure` vfc 明文加解密往返一致。

结论：**设备注册产物在离线条件下可判定为完整、可复算、可交接**；不是“只剩一个 engine 字段没存”。

## 2. 登录/注册全链

### 2.1 阶段与产物

`scripts/pure_ops/account_chain.py`（默认离线 plan，网络阶段必须 `--execute`）：

```text
vfc_code (GET, secure+verification_channel=1)
  -> 短信码
  -> check_code (GET, secure) -> mobile_token
  -> login/code (POST form)          # 已有账号
     或 user/register (POST form)    # 新手机号
        -> 重新 vfc/check
        -> login/code                # 注册响应 session 不可用，必须再登录
  -> user/me/authority (只读验证)
```

请求构造统一收口在 `synth_login_flow.py` 的 `prepare_vfc / prepare_check / prepare_login / prepare_register`；
`stage_*` 与 `account_chain` 共用同一套构造，避免两份实现漂移。

响应归一化 `parse_session` / `persist_session` 提取：

`code/success/msg/session/sid/secure_session/user_token/device_password/userid/uid/red_id/nickname/id_token/ssk/bind_phone/user_exists/register_time`。

`persist_session` 只在 `code=0 且有 session` 时把 `dev.sid` 提升为登录会话，同时保留 `sessions.{vfc|check|login|register}` 原始块，避免把注册响应误当初次登录。

### 2.2 密钥选择（证据）

- 777 成功样本：login 用的是**新生成的 X25519**，与 activate 的 install 公钥不同，仍 `code=0` → 服务端不强制 login key == activate key。
- 表设备登录（`table_login_smoke`）：activate 与 login 复用表内同一把 install key，同样 `code=0`。
- 因此本轮策略：**状态里有 install key 就复用（画像自治、贴近真机 Keychain 常驻），没有才临时生成**；`login_key_source` 写入响应记录。

`acct_group_id` 按 777 真机样本保持**空值**，不再用设备 gid 冒充（设备 gid ≠ 账号组 id）。

### 2.3 离线 plan 结果

```bash
python -m scripts.pure_ops.account_chain \
  --state artifacts/synth/login_ready_2026111214.json \
  --account-idx 711 --stage plan
```

**62/62 PASS**，报告 `artifacts/synth/account_plan_2026111214.json`：

- 四个请求均带 122 字符 shield、`x-mini-sig/nsig/s1/mua`、`x-mini-gid`；
- `xy-common-params` 的 `deviceId/gid/did/sid` 与设备状态逐项一致；
- UA 为 rich CRN 家族（不是 as.\* 的 CFNetwork UA）；
- vfc/check 的 `secure` 解密回原文（phone/type=login/zone），check 的 code 正确；
- login/register 的 `client_public_key_base64` 为 32B，且与 install 公钥一致；`mobile_token` 保留 `mobile_token:` 前缀；idfv/phone 与状态一致；
- 未持久化 plan 递增的 MUA/s1 计数器（deepcopy 后构造），不污染真实状态。

另用历史状态 `device_register_2026111205.json` 走桥接 + plan：60/60 PASS，说明桥接不依赖单一金链样本。

### 2.4 编排分支离线仿真

用临时状态副本 + mock `send/poll_sms/session_probe`（不建 socket）跑 `account_chain.full`：

- 已有账号：`vfc -> check(exists=true) -> login/code -> session`，3 请求，session 正确提升，`key=install`；
- 新号：`vfc -> check(exists=false) -> user/register -> vfc -> check(exists=true) -> login/code`，6 请求，register 会话不冒充 login，最终 session/userid 来自二次登录；
- 两条分支均返回 0，临时状态已删除，真实 ready 状态未被改写。

### 2.5 注册后必须二次登录（证据）

`docs/TRUSTED_DEVICE_20261112.md` §2.3 实测：`user/register` 返回 `code=0` 的 session 直接打 `user/me` 是 `-1 viewerUserId is empty`，内容接口 `-100`；activate 返回的是匿名会话，也不是登录内容会话。
因此 `account_chain.full` 对新号固定执行：

```text
register -> (等待，避免 vfc 频控) -> 新 vfc -> 新短信码 -> check -> login/code -> user/me
```

不对 register 响应 session 做任何“可用”推断。

## 3. 变更文件

- `scripts/pure_ops/device_golden_chain.py`：406 后先落盘 token96/engine；activate 挑战同样保存。
- `scripts/pure_ops/device_login_bridge.py`：新增；离线恢复 engine、生成 login-ready 状态。
- `scripts/pure_ops/verify_device_ready.py`：新增；20 项离线验收门。
- `scripts/pure_ops/synth_login_flow.py`：`prepare_*` 拆分、`--state`、session 归一化、UA family 保护、acct_group_id 修正、install key 复用。
- `scripts/pure_ops/account_chain.py`：新增；plan/vfc/check/login/register/session/full。
- `scripts/pure_ops/session_probe.py`：`--state`、归一化 session 读取、UA family 保护。
- `scripts/lead/register_new_account.py`：改用 `prepare_register`，不再把 register 响应冒充 login 会话。

## 4. 边界与待办

- **本轮没有 live e2e**：网络不可用，未请求 vfc/check/login/register，未消耗短信，未触发风控计数。
- 待网络恢复后按顺序执行（单设备单账号、不重试同字节）：
  1. `--stage plan` 复核；
  2. `--stage vfc --execute`，人工/短信池取码；
  3. `--stage check --execute --code ...`；
  4. `--stage login --execute`；
  5. `--stage session --execute`；
  6. 新号才走 `--stage full --execute`（含二次 vfc/check/login）。
- 未验证：register→二次 login 的真实线上返回；vfc 频控窗口（`-14013`）；账号侧 `user_posted` 等内容权限（历史表账号多数 300011，属账号级，不是设备链）。
- 判官仍是服务端语义：login `code=0` 且 `user/me/authority` 200/result=0；计划通过不等于线上通过。
