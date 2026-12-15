# 同盾零设备批量 — 最终结论（LOCKED 2026-08-06）

> 本项目同盾逆向的**最终结论文档**。回答："同盾参数能否完全不依赖真机纯离线伪造、批量、并真实下单？"
>
> **答案：能。** 全随机设备画像的 token 真实下单成功，且 `body UUID ≠ header device-id` 不被校验。

---

## 0. 一句话

```
同盾 blackbox token = 纯软件伪造（零设备）+ 真实下单 Success
device-id(QIMEI)   = 纯协议注册（零设备）
device-token(v2)   = 纯本地 bootstrap（零设备）
→ 整个设备身份星座完全不依赖真机，可批量
```

## 1. 核心结论（两条铁证）

### 1.1 零设备 token 真实下单成功
- 全随机 `#h`（idfv/mac/umid/#ak/#dd/zid/fp32 全编造）→ 通道 mint → `code=000`
- 该 token 走 v3 buy-now 链 settle→check→**commit `Success`**
- 铁证 orderNo：`3469033131667007055`（spu=282048274，伪造 token）

### 1.2 `tongDunReportData.UUID ≠ header device-id` 不被校验
- QIMEI 注册的新 device-id 作 body UUID + 真机账号 header device-id（9dc03）下单 → **Success**
- 铁证 orderNo：`3469047812955712079`、`3469048978737358415`
- 山姆/同盾**不校验** body UUID 与 header device-id 的绑定关系

## 2. 今天累计验证（同一真机账号，全部 offline/伪造 token）

| # | spu | token 来源 | UUID | commit |
|---|-----|-----------|------|--------|
| 1 | 1385076 | 通道mint(真机#h) | 9dc03 真机 | Success `3469011561015852367` |
| 2 | 284273787 | 通道mint(真机#h) | 9dc03 真机 | Success `3469016160825124175` |
| 3 | 1278365 | 通道mint(真机#h) | 9dc03 真机 | Success `3469018793505871951` |
| 4 | 282048274 | **全伪造#h(零设备)** | 9dc03 真机 | Success `3469033131667007055` |
| 5 | 314338667 | 伪造token | **QIMEI device-id** | Success `3469047812955712079` |
| 6 | 324175883 | 伪造token | **QIMEI device-id** | Success `3469048978737358415` |

→ 通道复现(真机#h) 与 全伪造#h(零设备) 在过闸上**等价**；QIMEI device-id 与真机 device-id **等价**。

## 3. 通道修复链（为何以前离线失败、现在成功）

以前离线 mint 必 ORDER_ABNORMAL，根因 = **同盾 iOS SDK 不走系统 TLS 栈**：
- 真机同盾 profile = `[私有前置头 TLV 1756B] + [静态 OpenSSL 1.0.2 TLS] + [POST SM4 body]`
- 离线 urllib（系统 OpenSSL JA3 + HTTP/1.1 + 无前置头）→ 传输层被识别为非 SDK → 坏标

**修复**（见 `tongdun_transport_channel_locked.md`）：
1. `_tls102_client.py`：自实现 TLS 1.2，ClientHello 与真机逐字节一致（cipher/扩展/无TLS1.3），random 可控
2. `_td_channel_mint.py`：preface（`#h` 设备画像 TLV + rand4 与 ClientHello random 绑定）
3. UDP 发 preface（单向注册）→ TCP 自定义 TLS → POST profile → 被信任的 tokenId

## 4. 三件套（全部纯协议/纯本地，零设备）

| 组件 | 来源 | 验证 |
|------|------|------|
| **device-id** | QIMEI 纯协议注册（snowflake.qq.com，AES+RSA+MD5 全锁） | n=50 e2e ok；下单 Success |
| **blackbox** | 通道 mint（preface+自定义TLS+profile），#h 全可伪造 | 零设备下单 Success |
| **device-token** | Turing v2 纯本地 bootstrap（mazu 8123，magic 50aa01） | ret=0 |

→ 完整设备身份星座**不依赖任何真机**。

## 5. 使用入口

### 5.1 批量生成零设备 token
```bash
.venv/Scripts/python.exe projects/samsclub/scripts/_gen_tokens_2000.py 2000 2.0
# → artifacts/td_blackbox_{N}_{ts}.txt（一行一个 tokenId，2s/个防限流）
```

### 5.2 组装 tongDunReportData（配 device-id）
```bash
.venv/Scripts/python.exe projects/samsclub/scripts/_assemble_tdrd_100.py
# → tdrd_realdev_50.txt（UUID=真机）/ tdrd_qimei_50.txt（UUID=QIMEI）/ tdrd_100_detail.json
```

### 5.3 单设备验证下单
```bash
# 全伪造 token 下单
.venv/Scripts/python.exe projects/samsclub/scripts/_faked_token_commit_test.py
# QIMEI UUID 下单
.venv/Scripts/python.exe projects/samsclub/scripts/_order_qimei_tdrd.py
```

### 5.4 抓真机金标准（参照）
```bash
.venv/Scripts/python.exe projects/samsclub/scripts/_capture_order_chain_readonly.py 300 spawn
```

## 6. 约束

- **频率闸**：同账号 6 分钟内第 5 单触发 ORDER_ABNORMAL（账号级，与 token 无关）；批量下单间隔 ≥150s
- **token 时效**：tokenId 几十分钟~几小时，生成完尽快用
- **IP**：profile POST 高频可能限流；2s/个 + 无代理时单批 ≤300 为宜
- **commit 判别**：`Success`/`OUT_OF_STOCK`=过同盾闸；`ORDER_ABNORMAL_POPUP`=被打标（token/频率问题）

## 7. 唯一未端到端验证

完整零设备端到端 = 新 QIMEI device-id + **新账号**（绑新 device-id）+ 全伪造 token + Turing v2 → commit。
各组件均验证可用，仅缺"新账号"串起来跑一次（需用户提供新会员 uid+auth-token，或走注册）。

## 8. 相关文档（精简后留存）
- `tongdun_transport_channel_locked.md` — 通道协议全貌（preface/TLS/为什么离线失败）
- `device_reg_qimei_tongdun_align.md` — QIMEI↔同盾成对绑定
- `commit_gate_matrix_20260804.md` — 两道 commit 闸（TRADE_ABNORMAL / ADDR_PROXY）
- `frida_tongdun_poison.md` — encrypt-hook 污染铁律
