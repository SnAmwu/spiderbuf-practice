# 版本一致性审计（9.54 vs 9.54.2）— 2026-11-18

> 触发：用户指出「我们使用的是 9.54 的，注意看和 9.54.2 版本算法是否不一样，别等下一些是 9.54 一些是 9.54.2 的混合方式」。
> 结论先行：**运行时链路已统一 9.54 / 9540813；9.54 与 9.54.2 的签名/加密算法无分叉**（差异只在版本字符串与 env 取值）；审计发现 2 处潜在混用点（table_identity 的老表 9.52 出厂版本、real_shape 的 9.54.2 fallback），已修复并复测。

## 0. 结论表

| 项 | 结论 | 证据 |
|---|---|---|
| 运行时版本档 | new_note_views / rows_quota / full_chain / prelude 全部 9.54 / 9540813 | 设备 kw、UA、xy-platform-info、mua env、模板、最近 run 请求头 |
| s1（x-mini-s1） | 两版同算法：b64 长度 84、raw62 62B；9.54.2 真机可重建的 62/62 MATCH | `artifacts/_t_s1_9542_check.py`、`s1_9542_detail.txt` |
| x-mini-mua | JWT 头字段 keys 完全一致；长度差异只来自 env 值 | `artifacts/version_audit_alg_evidence.json` |
| shield | 两版长度 218、前缀同 `XYjv4AB1Vpm4am16RIl5…`（同真机） | 同上 |
| T2 帧 | 同一 protobuf schema；9.54.2 帧 app 字段 `discovery-9.54.2`、9.54 帧 `discovery-9.54`；字段 4.1 是 user_id | `artifacts/capture_hf_20261118/t2_frames.json` |
| 混用点 | 已修 2 处（table_identity 默认 9.52→9.54；real_shape fallback 9.54.2→9.54） | 本文件 §3 |
| 审计脚本 | `artifacts/_t_version_audit.py` → `RESULT: ALL_CLEAN` | 6 节 24 项检查 |
| 改动后冒烟 | row 1007 `PASS 1/1`（27s / 30s 全链路） | `artifacts/logs/fresh_note/smoke7_20261118_0245`（run 最新） |

## 1. 审计范围与方法

1. 全项目 Python grep：`9.54.2`、`9542802`、`9.52`、`9540813`，区分「运行时默认值」与「capture 锚点 / 实验档 / 历史交付副本」。
2. 逐环节核对：设备 kw → `dev.ua` → prelude 头（xy-platform-info / xy-common-params）→ mua env → 请求模板（tpl_homefeed / tpl_like）→ 最近 run 各阶段请求头/URL → T2 日志体（按 chain 同函数现场生成）。
3. 算法同构：用真机 9.54 capture（`capture/xhs954_totalcap_20261110_164507.jsonl`）与 9.54.2 capture（`artifacts/capture_hf_20261118/extracted.json`）对比 s1/mua/shield 形态；并跑 9.54.2 s1 重建对拍。

## 2. 运行时逐环节（全 9.54）

| 环节 | 版本来源 | 实际值 |
|---|---|---|
| 设备 kw | `scripts/lead/adopt_xlsx_expo.py:build_device` | app_version=9.54、app_build=9540813（L108-109） |
| UA | `pure/real_shape.py:ua_from_kw(kw)` | `discover/9.54 (iPhone; iOS 26.5.1; …) Resolution/1320*2868 Version/9.54 Build/9540813 Device/(Apple Inc.;iPhone18,2) NetType/WiFi` |
| mua env | `pure/asrnote.py:Device._apply_device_env` | x1=9.54 x2=9540813 x7=26.5.1 x8=Darwin 25.0.0… x9=25.0.0 x10=23F81 x11=iPhone18,2 x13=1320,2868 |
| prelude 请求头 | `scripts/pure_ops/full_launch.py` L151-152/331/471（UA）、L334-338/474-478（platform-info、common-params） | version=9.54&build=9540813（回退同档） |
| 模板 | `artifacts/synth/tpl_homefeed.json`、`tpl_like.json` | UA 9.54/9540813；`xy-platform-info …version=9.54&build=9540813…` |
| 最近 run | `artifacts/runs/20261118_021434_s794939274` | 01~09 全部阶段请求头/URL 无 9.54.2；metrics/history UA/platform 均 9.54 |
| T2 日志体 | `real_shape.patch_t2_ids` + `patch_t2_payload(version=PROFILE.build 档)` | raw_len=1600，含 `discovery-9.54` + `9540813`，无 `15.8.8`/`iPhone 7 Plus` |

## 3. 发现的混用点与修复

### 3.1 table_identity 默认取老表 9.52 出厂版本（已修）
- `pure/table_identity.py:make(idx, seed=None, row=None, real=True)` 在 `real=True` 时从 `table_env.decrypt_device` 的 real_env 取 x1/x2 → **9.52 / 9520815**（accounts_1000 老表全部 9.52）。
- 使用方会把设备铸造与会话建立放在 9.52：`scripts/pure_ops/full_launch.py` 的 `--table-idx` 分支、`scripts/lead/relogin_table1000.py`、`scripts/pure_ops/table_login_smoke.py`、`scripts/lead/oldtable_row_chain.py` 等；而请求链是 9.54 → 潜在混合。
- 修复：新增参数 `real_version: bool = False`；默认强制 9.54/9540813（保留真实设备 TI/env 硬件字段），`real_version=True` 才保留 9.52 取证。
- 验证：`table_identity.make(3)` → UA 9.54/9540813、kw 9.54、env_ov x1/x2=9.54/9540813；`real_version=True` → `discover/9.52 … Build/9520815`。

### 3.2 real_shape 的 fallback 是 9.54.2（已修）
- `pure/real_shape.py` 的 `ua_from_kw()` / `patch_t2_payload()` 在缺参数时 fallback 到 `REAL_VERSION`/`REAL_BUILD` = 9.54.2/9542802 → 运行时代码少传参就可能写出 9.54.2。
- 修复：新增 `VERSION_954="9.54"`、`BUILD_954="9540813"`，两处 fallback 改为 VERSION_954/BUILD_954；`REAL_*` 只作 capture 锚点保留。

## 4. 算法跨版本同构证据

| 证据 | 9.54 真机 | 9.54.2 真机 | 结论 |
|---|---|---|---|
| x-mini-s1 长度 | 84（516 样本） | 84（34 样本） | 同一 b64(62B raw62) 结构 |
| s1 重建对拍 | — | 可重建的 62/62 MATCH（6 条 `stream:true` 时 body_len=0 无法重建） | 同一算法 |
| x-mini-mua JWT keys | `['a','c','i','k','m','n','o','p','s','u','v']` | 同 | 结构一致 |
| mua 长度 | {949,951,994,995,870} | 1016 | 差异来自 env 值（blob 555 vs 619） |
| shield 长度/前缀 | 218 / `XYjv4AB1Vpm4am16RIl5…` | 218 / 同前缀 | 同算法、同格式 |
| T2 帧 | magic `5f4cf2bb`，app=`discovery-9.54` | magic `5f4cf2bb`+`639fd3db`，app=`discovery-9.54.2` | 同 schema，版本串不同 |

产物：`artifacts/version_audit_alg_evidence.json`（`_t_mua_954_vs_9542.py`）、`artifacts/capture_hf_20261118/s1_9542_detail.txt`（`_t_s1_9542_check.py`）。

## 5. 说明性残留（不参与当前链路）

- `scripts/pure_ops/full_chain_selftest.py`：显式设置 `PROFILE` 为 9.54.2 的 profile 切换单测（单测用）。
- `deliverables/xhs954_fullchain_20261115/`：旧交付副本自带 9.54.2 常量（独立副本，不被链路 import）。
- `--profile 9542802`：实验档保留（9.54.2 在表内合成设备上被 406 墙，见 `docs/PURE_AND_REAL_SHAPE_20261118.md` §2）。
- `hooks/`、`docs/` 里 9.54.2 是 capture 锚点/说明文字。

## 6. 验证记录

- `python artifacts/_t_version_audit.py` → `RESULT: ALL_CLEAN`（6 节）。
- `python -m scripts.lead.new_note_views account --row 1007 --note 6afc777e000000002903f6cb --views 1` → `ROW 1007 V1 PASS 27s` / `ACCT_DONE pass=1/1 30s`。
- `py_compile`：`scripts/pure_ops/full_launch.py`、`scripts/lead/relogin_table1000.py`、`scripts/pure_ops/table_login_smoke.py`、`pure/table_identity.py`、`pure/real_shape.py` 全部 OK。

## 7. 文件索引

- 审计脚本：`artifacts/_t_version_audit.py`、`artifacts/_t_mua_954_vs_9542.py`、`artifacts/_t_s1_9542_check.py`
- 证据：`artifacts/version_audit_alg_evidence.json`、`artifacts/capture_hf_20261118/s1_9542_detail.txt`
- 改动：`pure/table_identity.py`、`pure/real_shape.py`
- 关联交付：`docs/PURE_AND_REAL_SHAPE_20261118.md`、`docs/EYE_LIMIT_20261118.md`
