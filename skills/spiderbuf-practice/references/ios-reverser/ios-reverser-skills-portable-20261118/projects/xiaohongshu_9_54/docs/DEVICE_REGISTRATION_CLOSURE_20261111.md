# 纯协议设备注册完整闭环（2026-11-11）

状态：**已打通一台全新合成设备的 cfg → register → profile → update_device → activate → prb**。
范围：设备注册/激活，不含手机号登录、短信、账号业务写操作。

## 1. 结果（seed 2026111101）

产物：`artifacts/synth/device_register_2026111101.json`

| 步骤 | 请求 | 结果 | 关键返回 |
|---|---|---|---|
| cfg | `POST as.rnote.com/api/v1/cfg/ios` | **200** | result=0/success=true |
| register | `POST as.rnote.com/api/v1/register/ios` | **200** | `data.g=7f734020913f5746046c9d241123f9725fa2b03847359e4b779559eb` |
| profile | `POST as.rnote.com/api/v1/profile/ios` | **200** | `data.u=000000007b73157edf6e53a09f06f827b71aece5` |
| update_device probe | `POST www.xiaohongshu.com/api/sns/v1/system_service/update_device` | **406** | `Xy-Ter-Str` 128 字符 → token96 |
| update_device retry | 同端点，engine slot | **200** | result=0/success=true |
| activate | `POST edith.xiaohongshu.com/api/sns/v1/user/activate` | **200** | `uid=6af43d35000000000503a803`，user_exists=false |
| prb | `POST as.rnote.com/api/v1/prb/ios` | **200** | result=0/success=true |

设备身份：

- `device_id=2856C2B3-5805-4B7E-B5BF-EA127FFEC359`
- `idfv=07C35C49-C5D7-4850-BE90-678F8712B94B`
- `sid=session.1794391271789794500760`
- 服务端下发 `gid` / `u`，本地不再伪造；`did_hex == u`。
- `xy_did=524df6e005c82dd2c280f550cbdd469a`（本地 oneid 占位，独立于 u）。
- `launch_id` 每 launch 生成；更新/激活/prb 使用同一 launch 值。

## 2. 这次修掉的协议关键点

1. **cfg 零态不带 did/g**：真实零态 cfg 无 `did`、无 `g`；旧 `asrnote.Device.cfg()` 会带本地伪造值。
2. **register 零态不带 u/g**：真实零态 register 无 `u`、无 `g`；register 响应 `data.g` 才是 gid 真源。
3. **profile 只带 g，不带 u**：profile 响应 `data.u` 才是 u/did 真源；旧路径会把本地伪造值发出去。
4. **prb 使用服务端 uid/g/u**：prb 的 `e.uid` 来自 activate。
5. **update_device 的 per-device engine**：406 的 `Xy-Ter-Str` → token96 → `F(token96, device_id)` → engine64 → slot → retry 200。
6. **同一安装材料贯穿**：device_id/idfv/sid/X25519 私钥/salt 在同一注册链中保持；launch_id 为本次 launch 常量。
7. **模板身份替换**：update_device/activate 的 `xy-common-params` 已替换 deviceId/gid/did/sid/launch_id/t/id_token，未把抓包真机 sid 带进新设备。

## 3. 代码

- 新设备注册：`scripts/pure_ops/device_register_closure.py`
- 激活/prb 续链：`scripts/pure_ops/device_activate_closure.py`
- 试运行：`python -m scripts.pure_ops.device_register_closure --seed 2026111101`
- 执行注册：`python -m scripts.pure_ops.device_register_closure --seed 2026111101 --execute`
- 执行激活：`python -m scripts.pure_ops.device_activate_closure --seed 2026111101 --execute`

两个脚本默认 dry-run；同一请求字节不重发，失败即停并保存 state。

## 4. 边界

- 这不等于“设备已完全可信”：env 仍使用 P1（iPhone9,4 / iOS 15.8.8）模板，mua env 仍是 13 键早期快照；`x105`、`x97/x98/x99` 等还没有按真机 33/34 键形态生成。
- 这不等于“账号登录闭环”：activate 只创建匿名设备账号；vfc/check/login 需要真实手机号/短信，另属账号层。
- 本次没有复用表格设备，也没有读取/覆盖任何既有账号会话；只新增了一台合成设备状态。
- 下一步应在这台设备上做登录链验证，并把 env schema 升级到 profile 34 键 / 分层稳定字段，之后再谈批量。

## 2026-11-12 更正（真机零态 2142 实测）

本节推翻/修正上文三处协议顺序与字段语义，以 `docs/GOLDEN_ZERO_CHAIN_20261112.md` 为准：

1. **顺序**：真机是 `cfg → update_device → register ∥ activate → dvf/gch → profile`，不是 `cfg → register → profile → update_device → activate`；profile 的 `e` 已带 `sid`+`uid`，register 的 `e` 只有 `device_id`。
2. **密钥**：`activate.client_public_key_base64` 是 install 级 X25519 公钥（本样本 `d6e974…`），不等于 `mua.k`（`16221a…`）；不能再用 `mua.k` 冒充。
3. **did/u 分离**：`did` 是 32hex 服务端/long-link 值（activate `87c4…`，long-link `be094314…`）；`u` 是 profile 响应 `data.u` 的 40hex 值（`0000000080d0…`）；`did_hex == u` 的写法错误。
4. **MUA env 阶段**：cfg/update/register/activate 的 `x-mini-mua` blob 为早期 13 键族（真机 236 字符），profile 才是 34 键族（599 字符）；旧实现一律用 profile env，导致 blob 492/577，画像不一致。
5. **两套头家族**：as.xiaohongshu 用极简 CFNetwork UA 且无 shield；www/edith 用富头 + shield；update_device 若套极简头会 HTTP 200 + `result=-7`“版本过低”。
6. **新实现**：`scripts/pure_ops/device_golden_chain.py`，seed 2026111214 实测 cfg/update/register/activate/gch/profile/prb 全业务 200（state：`artifacts/synth/device_golden_2026111214.json`）；gch 随机 32B d + vd 200，prb 92B TLV + u 200。
