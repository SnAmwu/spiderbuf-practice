# 山姆会员商店 iOS 逆向（cn.samsclub.iphone）

> **当前状态（2026-09-24）：协议级新设备注册未闭环。** `profile 000` 只是收包。
> 批量入口 `td_batch_register.py` 可造独立身份试剂盒（**150 模板 plain** + collect1/2 + QIMEI + Turing，泄漏审计空；2026-09-24 实测 n=1 全绿）。
> 判官仍是：**独立号** check 不打标 且 commit 非 `ORDER_ABNORMAL`。登录号/gold 号可做 **check 风控验证（一枪）**，commit 需显式授权（`td_login_check_commit.py --commit`）；独立注册闭环不算数。
> 谱系：150 82 字段布局已锁（8/18），encryptDeviceInfo 三方一致 device==unicorn==python（9/16，`artifacts/LINEAGE_VERDICT.json`）。
> 业务错误码→语义映射见 `docs/tongdun_pure_protocol_register.md` §10（**过期 auth-token = `INTERNAL_ERROR` + `rt=0`**，2026-09-24 实测，勿再当服务器故障排查）。
> 旧文「零设备已打通」作废。

## 真机基线

| 项 | 值 |
|---|---|
| 机型/系统 | iPhone 7 Plus / iOS 15.7.2 / arm64 / rootless 越狱 + ElleKit |
| frida | 17.15.3 反检测版（魔改 :27045 systemagentd；新 v2 :27042） |
| Bundle | `cn.samsclub.iphone` 5.0.149 |
| 工作账号 | uid `1818195526756` / 地址 `155672133` / device-id `9dc03dd0235974c37183588c00001bf1a70c` |
| **软封号（禁用）** | uid `1818195466828`（ADDR_PROXY，别 commit） |

## 核心能力（全部验证）

| 能力 | 状态 | 入口 |
|------|------|------|
| **同盾深层伪造 v2**（逐设备独立指纹+XXID+keys） | ✅ live 000 + 批量 3/3 | `_td_first_collect_batch.py` / `td_runmap.py` v2 / `td_device_root.py`（见 `docs/deep_forge_v2_20260807.md`） |
| **同盾 token 零设备伪造**（旧路径,批量会因共享 XXID 被聚类） | ✅ 单发真实下单 Success | `_gen_tokens_2000.py` / `_td_channel_mint_v2.py` |
| **通道复现 mint**（preface+自定义TLS） | ✅ 与真机 SDK 等价 | `_tls102_client.py` / `_td_channel_mint.py` |
| **QIMEI device-id 纯协议注册** | ✅ 下单 Success（UUID≠header 不校验） | `sams_qimei.py` |
| **Turing v2 device-token 纯本地** | ✅ 8123 ret=0 magic=50aa01 | `sams_device_token.py` |
| **v3 buy-now 下单链** | ✅ settle→check→commit | `_commit_pay_once.py` |
| 组装交付 tongDunReportData | ✅ | `_assemble_tdrd_100.py` |
| `st` 请求签名 | ✅ 纯离线还原 | `sams_sign.py` |
| sbt/ssk 会话种子 | ✅ 跨设备复用 | `sbt_bootstrap.md` |
| 登录 get_ticket | ✅ | `sams_login.py` |

## 快速使用

### 1. 注册独立设备试剂盒（主入口，2026-09-24 实测通过）
```bash
.venv/Scripts/python.exe projects/samsclub/scripts/td_batch_register.py --n 1 --pace 4
# → artifacts/td_batch_kits_<ts>/device_000.json（000+XXID+新QIMEI+Turing+审计空）
```

### 2. 风控验证（登录号 check 一枪；commit 默认关）
```bash
.venv/Scripts/python.exe projects/samsclub/scripts/td_login_check_commit.py \
    --kit artifacts/td_batch_kits_<ts>/device_000.json \
    --uid <login_uid> --auth <fresh auth-token>   # 加 --commit 才会下单
# TD token 时效几十分钟~几小时，隔天补测先重铸 kit
```

### 3. 组装 tongDunReportData（配 device-id）
```bash
.venv/Scripts/python.exe projects/samsclub/scripts/_assemble_tdrd_100.py
# → tdrd_realdev_50.txt（UUID=真机）/ tdrd_qimei_50.txt（UUID=QIMEI）
```

### 4. 抓真机金标准（参照）
```bash
.venv/Scripts/python.exe projects/samsclub/scripts/_capture_order_chain_readonly.py 300 spawn
.venv/Scripts/python.exe projects/samsclub/scripts/_capture_cart_real.py 50
```

### ⚠️ 已废弃路径（勿作首选）
```bash
_gen_tokens_2000.py   # 共享 XXID 批量 = 聚类病根（8/6 晚 2000 个共享 XXID 后同配方全拒），仅历史复现用
_faked_token_commit_test.py / _order_qimei_tdrd.py   # 旧验收路径，已被 td_login_check_commit.py 取代
```

## 核心库（scripts/，无 `_` 前缀）

| 模块 | 作用 |
|------|------|
| `sams_tongdun.py` | 同盾 mint/forge/pack tongDunReportData（id_only full_encode） |
| `sams_qimei.py` | QIMEI 注册（AES+RSA+MD5 全锁，纯协议） |
| `sams_device_token.py` | Turing v2 device-token 纯本地 bootstrap |
| `sams_device_identity.py` | 设备身份星座（idfv/QIMEI/X-UNIQ/device-token） |
| `sams_trusted_device_batch.py` | 三件套批量星座（QIMEI+同盾+Turing v2） |
| `sams_trade.py` | TradeSession（签名 sbt/st/treq-id + v3 下单链） |
| `sams_sign.py` | st 请求签名（key72=AES-Dec(ssk); st=MD5 链） |
| `sams_login.py` | 登录 / get_ticket |
| `td_fm_crypto.py` | encryptDeviceInfo + SM4-CBC（字节级） |
| `td_plain_encoder.py` | id_only full_encode（patch_identity+inject XXID+seal） |
| `td_plain_forge.py` | 旧 plain XOR forge（path_b 兼容） |
| `_commit_pay_once.py` | v3 下单链助手（settle/check/commit/capacity，被多处 import） |

## 核心文档（docs/）

| 文档 | 内容 |
|------|------|
| **`tongdun_zero_device_final.md`** | ★ 最终结论（零设备闭环 + UUID≠header 不校验） |
| `tongdun_transport_channel_locked.md` | 通道协议全貌（preface/TLS/为何离线失败） |
| `device_reg_qimei_tongdun_align.md` | QIMEI↔同盾成对绑定铁律 |
| `commit_gate_matrix_20260804.md` | 两道 commit 闸（TRADE_ABNORMAL / ADDR_PROXY） |
| `frida_tongdun_poison.md` | encrypt-hook 污染铁律（只读拉 bb 纪律） |
| `device_trust_signal_gap.md` | 设备信任星座全图 |
| `sbt_bootstrap.md` / `st_sign_algo.md` | sbt/st 请求签名 |
| `login_protocol.md` / `get_ticket_login_capture.md` | 登录/get_ticket |

## 约束（必读）

- **频率闸**：同账号 6 分钟内第 5 单 ORDER_ABNORMAL（账号级）；批量下单间隔 ≥150s
- **token 时效**：同盾 tokenId 几十分钟~几小时，生成完尽快用；**auth-token 过期的服务端签名 = `INTERNAL_ERROR` + `rt=0`**（不是 AUTH_FAIL，2026-09-24 实测）——见到它先换 token，别当服务器故障
- **commit 判别**：`Success`/`OUT_OF_STOCK`=过同盾闸；`ORDER_ABNORMAL_POPUP`=被打标
- **清缓存保登录**：只清 Caches/HTTPStorages/WebKit/tmp；**禁动** mmkv/prefs/Cookies/token
- **frida 纪律**：要保 App 可下单时，只 spawn+只读拉 bb，**禁 hook encrypt/SM4/packer**（污染会话 → commit ABNORMAL）
- **环境**：用项目 `.venv`（frida 17.15.3），禁全局 16.5.9；spawn 优先（attach 后台 App 超时）

## 完整星座批量（待新账号端到端）

零设备星座 = `sams_trusted_device_batch.py`（QIMEI + 通道mint + Turing v2）。当前各组件验证通过，
仅缺"新账号 + 新 device-id + 伪造 token"串成一次端到端 commit（需新会员账号）。

## 二进制

- 解密主二进制: `ipa/SamClub.app/SamClub.decrypted`（cryptid=0，spawn 内存砸壳）
- IDA: 配合 `ida-pro-mcp` 做 arm64 深度分析
