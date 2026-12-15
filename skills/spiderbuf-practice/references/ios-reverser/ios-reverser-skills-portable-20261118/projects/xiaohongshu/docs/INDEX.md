# docs 索引（2026-10-21 整理后）

> 只保留「当前仍可作为依据」的文档。历史/已过时/与产物矛盾的全部移到
> [`archive/2026-10-21-cleanup/moved/docs/`](../archive/2026-10-21-cleanup/moved/docs/)（可用 restore.ps1 还原）。
> 结论冲突时，以 `AUDIT_20261021.md` 与可核验产物为准。

## 必读（按顺序）

| 文档 | 内容 | 可信度 |
|---|---|---|
| [`AUDIT_20261021.md`](AUDIT_20261021.md) | **项目体检报告**：已完成/未完成、证据强度、文档带偏点、资产与工程问题 | 高（以产物核对） |
| [`PROJECT_DEEP_REVIEW_20260916.md`](PROJECT_DEEP_REVIEW_20260916.md) | 9/16 自评：注册/登录/资料/webapp/国际号 | 中（webapp/7814 项无产物） |
| [`DEVICE_REG_AUDIT_20260917.md`](DEVICE_REG_AUDIT_20260917.md) | 设备注册九维审计，卡点与排除最诚实 | 高 |
| [`DEVICE_ENROLLMENT_AUDIT_20260919.md`](DEVICE_ENROLLMENT_AUDIT_20260919.md) | warmup v3 全量修复 + homefeed -100 现象定性 | 高 |
| [`HANDOFF_2026-08-26.md`](HANDOFF_2026-08-26.md) | 8 月长战役交接；**盾 token 终局在「增补 15」**（406 头铸发） | 中（文内前后翻案） |

## 当前阶段（9/16–9/23）

| 文档 | 内容 |
|---|---|
| [`DVF_CHALLENGE_ALGO.md`](DVF_CHALLENGE_ALGO.md) | 国际链/DVF 攻坚流水（74KB，含 SUPERSEDED 段落） |
| [`INTL_CHAIN_WHITEBOX_20260917.md`](INTL_CHAIN_WHITEBOX_20260917.md) | 国际号链路白盒与终局（-13002/-14006/216） |
| [`IPA_944_DIFF_20260902.md`](IPA_944_DIFF_20260902.md) | 9.44 二进制与版本差异 |
| [`X106_ANALYSIS.md`](X106_ANALYSIS.md) | x106 字段与作用分析 |
| [`REGISTER_WHITEBOX_20260903.md`](REGISTER_WHITEBOX_20260903.md) | 注册请求体/字段白盒 |
| [`VFC_CHAIN_WHITEBOX_20260903.md`](VFC_CHAIN_WHITEBOX_20260903.md) | VFC/secure 链路白盒 |
| [`ATTEST_ORACLE_NIGHT_20260903.md`](ATTEST_ORACLE_NIGHT_20260903.md) | 真机 Attest oracle 实验（诚实标注挑战未清） |
| [`CODE_REVIEW_20260918.md`](CODE_REVIEW_20260918.md) | 9/18 全量代码审查与两项修复 |
| [`QUIC_RESPONSE_HOOK_PLAN.md`](QUIC_RESPONSE_HOOK_PLAN.md) | QUIC 响应侧 hook 计划（明确是计划，未实测） |

## 9/22–9/23 收口三篇

| 文档 | 内容 |
|---|---|
| [`reg_chain_lineage_20260922.md`](reg_chain_lineage_20260922.md) | 注册谱系：Keychain/UDS 取证 |
| [`LIKE_FOLLOW_JUDGEMENT_20260923.md`](LIKE_FOLLOW_JUDGEMENT_20260923.md) | 点赞/关注判因矩阵与自登录收口路径 |
| [`LINEAGE_CLOSURE_20260923.md`](LINEAGE_CLOSURE_20260923.md) | 谱系闭合推进（发码环+纯算自登录） |
| [`SYNTH_DEVICE_DETECTION_20260923.md`](SYNTH_DEVICE_DETECTION_20260923.md) | 合成设备检测深挖 + env97/lng/warmup v4 修复 |

## 已归档（不在 docs/）

- 7–8 月旧文档：HANDOFF_07-15/07-27、PROGRESS、analysis、apple_login_progress、FIELD_ANALYSIS、field_spec、REGISTER、shield、mua_cipher、s1_* 三篇、D_CIPHER_HANDOFF、LOGIN_ANALYSIS。
- 被推翻/误导：`FINAL_STATUS.md`（E2E 断言与产物相反）、`login_flow.md`（正文无登录请求）、`SCRIPT_INDEX.md`（清理后失效）、`PROJECT_OVERVIEW_20260905.md`（已被本索引取代）。
- 中间版本：盾 token 三篇（SHIELD_TOKEN_SOURCE / TOKEN_SOURCE / XYSS_TOKEN_ALGO）、PROFILE_MOD_WHITEBOX、LOGIN_SMS_STATIC、SMS_LOGIN_PURE、VFC_14000_WALL。

> 归档位置：`archive/2026-10-21-cleanup/moved/docs/`；还原命令见该目录上级 README。
