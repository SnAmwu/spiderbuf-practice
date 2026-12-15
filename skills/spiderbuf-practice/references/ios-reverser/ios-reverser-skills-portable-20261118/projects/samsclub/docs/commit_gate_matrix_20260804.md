# commit 闸门矩阵（2026-08-04 续）

## 一句话

**当前 uid=`1818195466828` 已进入「代下单」地址履历软封**：连 **真机 live blackbox** 也无法 commit。  
同盾 forge 的 box 质量问题**已被证伪为当前主阻塞**（popup 文案从「当前交易存在异常」切到「请勿以代下单…」）。

## 矩阵（本会话 + 历史）

| # | blackbox 源 | addressId | 地址实际 geo | settle/check | commit | popup |
|---|-------------|-----------|--------------|--------------|--------|-------|
| S0 | **真机** `4IPV17857756858148IsnR2iJ0` | **155658097**（当时仍是上海嘉里华庭） | SH 31.213234,121.436343 | OK | **Success** orderNo `3464937009193309911` | — |
| F1 | 本地 forge（旧 template / UUID-only） | 155658097 等 | SH | OK | ORDER_ABNORMAL | **当前交易存在异常**（box 风险） |
| F2 | 本地 forge live_order plain + UUID/model + **ts16/ts10 refresh** | 155658097 | list 已改 TJ；body 仍用该 id | OK | ORDER_ABNORMAL | **代下单** |
| F3 | 本地 forge + ts | 155846659（上海嘉里华庭 home） | SH | OK | ORDER_ABNORMAL | **代下单** |
| F4 | **真机** `5IPV1785783647743DPMX6hlq9`（本会话 spawn 现拉） | **155846659** home 嘉里华庭 | SH 31.213234 / city 310100 | OK | ORDER_ABNORMAL | **代下单** |
| F5 | **真机** 同上 | **155658097**（list=天津；header 仍 SH geo） | 冲突 | OK | ORDER_ABNORMAL | **代下单** |

### 文案判定（两档）

- **TRADE_ABNORMAL**「当前交易存在异常」→ **同盾 box 质量/来源**（历史 forge 失败主型；S0 对照已证明 live box 可过）
- **ADDR_PROXY**「请勿以代下单方式共享使用您的会员卡账号…常用收件地址或最近订单地址」→ **地址履历 / 账号代下单风控**（**本会话 F2–F5 全是这档**）

## 同盾 forge 进展（仍有效，但被地址闸盖住）

1. 默认 template → `live_order_td_plain_20260804_014121.bin`（成功单同源 plain）
2. XOR 原地 patch：全部 UUID 槽 + 同长 model + **ts16（17…ms）+ 近期 ts10**
3. profile.json → **持续 code=000**（例 tokenId `dIPV1785782902652os3FJ503a`）
4. settle/check **无同盾窗**（`isHasTongDunWindow=false`）
5. seed/blob **禁止 scramble**（→ code=014）已锁定
6. 完整 81 字段 OLLVM encoder（Path B）**未完成**；当前 commit 主阻塞已不在此

代码：
- [`scripts/td_plain_forge.py`](../scripts/td_plain_forge.py)
- [`scripts/sams_tongdun.py`](../scripts/sams_tongdun.py) `forge_device_plain` / `fetch_long_blackbox`
- 探针：`artifacts/commit_live_ts_forge_once_result.json`

## 地址现状（uid 1818195466828）

| addressId | list 现状 | 备注 |
|-----------|-----------|------|
| **155846659** | 上海市长宁区 嘉里华庭1期 @31.213234,121.436343 | 当前 home；**purchaseCount=0**；无成功履历 id |
| **155658097** | **已被改成天津市南开区** 仁恒海河广场 | 历史 Success 物流仍记 SH；**modify → THREAD_ERROR**（明文/EWithi 密文皆然） |

- PII 加解密：`AES-CBC key=tencent_smmember iv=tencent_memberiv`（与 BIND 同钥）✅
- `add` 新地址：同样 **THREAD_ERROR**（账号地址写接口异常/限流）
- `getHomeAddress` body 需 `isOpenPosition=1` + uid + lat/lng
- 另一抓包账号 `1818195313457`：**auth 已 AUTH_FAIL**，home 曾为北京双旗杆，不可用

## 对「纯本地 batch ≥20」的含义

| 层 | 状态 | 说明 |
|----|------|------|
| L0 设备身份 QIMEI/sbt/st | ✅ | 纯协议 |
| L0 同盾 profile tokenId | ✅ code=000 | 浅 forge 够 profile；commit 质量仍待干净账号复验 |
| L1 会话 auth-token | ⚠️ 单账号种子 | 当前号地址软封 |
| L5 交易链 settle/check | ✅ | |
| **L5 commitPay** | ❌ 本号 | **ADDR_PROXY 账号/地址闸**，不是 box |
| 批量 ≥20 | 🚫 被本号挡住 | 需 **多会员号 + 各号自有常用地址履历** 或等本号履历恢复 |

### 推荐下一跳（按 ROI）

1. **换/备干净会员会话**（有历史收货地址、能在 App 内正常下单的 uid+auth-token+addressId）  
   → 先 **live bb 单次**确认 commit Success，再切 forge box A/B。
2. **本号自救（低优先）**：真机 App 内用「嘉里华庭」完成一笔真实收货履历；或等服务端写地址接口解 THREAD_ERROR 后再绑定。  
   **不要**再对本号高频 commit（已连续 ADDR_PROXY，继续打只会加码）。
3. **同盾 Path B encoder**：仍是中长期「纯本地 box」目标；但在账号闸解开前 **无法用 commit 验收**。
4. **禁止**：scramble seed/blob；对本号 forge/live 混打 commit；清 mmkv/登录态。

## 产物索引

| 文件 | 含义 |
|------|------|
| `artifacts/commitPay_live_bb_contrast_result.json` | S0 Success |
| `artifacts/commit_live_ts_forge_once_result.json` | forge+ts → 代下单 |
| `artifacts/commit_live_bb_sh_home_once_result.json` | live bb + 155846659 → 代下单 |
| `artifacts/commit_live_bb_histid_once_result.json` | live bb + 155658097 → 代下单 |
| `artifacts/live_contrast_params.json` | 本会话现拉 live bb + SH geo + device-token |
| `artifacts/restore_155658097_encrypted_once.json` | EWithi modify 仍 THREAD_ERROR |
| `docs/commitPay_device_binding.md` | 早期 box 闸结论（仍成立，但是上一层） |

## 更新 `commitPay_device_binding.md` 的补丁结论

原结论「commit 强门 = 真机 blackbox」在 **S0 时点成立**。  
**S0 之后**本号叠加了 **ADDR_PROXY 第二闸**；现在即使 live box 也过不了。两闸串联：

```
box 质量过关?  --否--> TRADE_ABNORMAL（交易异常）
       |
      是
       v
地址履历/账号代下单过关? --否--> ADDR_PROXY（代下单）
       |
      是
       v
    Success + prepay
```
