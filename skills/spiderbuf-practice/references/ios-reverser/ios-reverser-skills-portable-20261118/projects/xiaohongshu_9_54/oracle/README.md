# oracle/ — 9.54 纯算对拍语料（Lead 生成，只读）

本目录把已落盘的 9.54 capture 转成**纯算任务共享的对拍语料**：每条记录 = 一次 TITiny 签名事件的
完整**输入材料** + **目标输出**（五头现场值）。四个纯算任务（lane954 / xvm954 / mua954 / devirt954）
的 verify 脚本都读这份语料做逐字节对拍。

> 重要：语料只用于**验收**。最终 `pure/` 模块不得 import 本目录、不得读取 capture、不得硬编码任何
> 样本字段（mua.k/s/n/u/m、gid、s1、sig/nsig 均为运行时输入或输出）。不依赖真机/中间态/oracle 是
> 本任务的硬交付标准（用户 m01363 约束）。

## 0. 文件

| 文件 | 内容 |
|---|---|
| `sign_corpus.jsonl` | 1636 条有效签名事件（8.9MB），一行一个 JSON 对象 |
| `sign_corpus_truncated.jsonl` | 38 条被排除事件（仅 url 被动态侧截断到 1200 字符，无法验 P1） |
| `sign_corpus_stats.json` | 生成统计：文件数、命中数、host/path 分布、逐 capture 计数、分母口径 |
| 生成脚本 | `../scripts/lead/build_oracle.py`（Lead 维护；如需重建运行即可） |

## 1. 生成口径（可复核）

- 来源：`projects/xiaohongshu_9_54/capture/*.jsonl`（87 个窗口，43 个含 sign 事件）。
- 扫描全部 TITiny `[sign]` 事件（`verify_capture.py` 同源解析），**不重新抓包、不连设备**。
- 排除规则：`len(url) >= 1200`（动态侧落盘截断）或 mua 缺失/解析失败 → 进 `sign_corpus_truncated.jsonl`。
- 有效记录 1636/1636 通过 Lead 的 sig/nsig 尾部复算：
  `sig[32:64]==sha256(P1)[32:]`、`nsig[32:64]==HMAC(nk,P2)[16:32]`（公式见下）。
- 分母规则：报告必须写 `n/1636`，并声明 38 条 url 截断被排除；不要把这些算失败。

## 2. 记录 schema

```jsonc
{
  "capture": "xhs954_gate_recover_20261107_2148.jsonl",  // 来源窗口
  "line": 1234, "ms": 1794059006931,                     // 行号与设备毫秒时间戳
  "method": "POST", "url": "https://host/path?query...", // 原始 URL（query 为原始百分号编码）
  "host": "...", "path": "...", "query": "...",           // 已切分字段
  "body_type": "str|null",
  "body_b64": "...", "body_len": 0, "body_sha256": "...", // 请求 body 原文（b64 保存，避免编码损失）

  "mua_full": "eyJ...In0.<blob>...",                       // 原始 x-mini-mua 头值（P1 必须用原值，含尾部 '.'）
  "mua_jwt": { "a": "...", "c": 1, "i": 2, "k": "...", "m": "...", "n": "...",
               "o": "...", "p": "i", "s": "...", "u": "...", "v": "2.2.42" },
  "mua_blob_b64": "...", "mua_blob_len": 464,              // 第二段密文（mua 信封任务目标）
  "mua_k": "...", "mua_s": "...", "mua_u": "...", "mua_n": "...", "mua_m": "...",
  "mua_c": 1, "mua_o": "...", "mua_v": "2.2.42", "mua_i": 2, "mua_a": "ECFAAF02", "mua_p": "i",

  "sig": "<64hex>", "nsig": "<64hex>", "gid": "<56hex>",
  "sig_lane16_hex": "<32hex>",     // = sig[:32]，sig 前 16B lane 的目标
  "nsig_lane16_hex": "<32hex>",    // = nsig[:32]，nsig 前 16B lane 的目标

  "s1": "<b64url>",
  "s1_raw_b64": "...",             // 62B raw（base64 保存）
  "s1_shell_hex": "00ae00000001",  // 前 6B 外壳；ctr = LE_u16(raw[0:2])//256
  "s1_pay56_b64": "...", "s1_pay56_hex": "...",  // 56B pay（XVM 任务目标）
  "s1_ctr": 174,

  "day": 20764,                    // = int(mua_m)//86400000
  "verify": { "sig_tail_ok": true, "nsig_tail_ok": true },
  "headers": { "x-mini-sig": "...", "x-mini-nsig": "...", "x-mini-gid": "...",
               "x-mini-s1": "...", "x-mini-mua": "..." }
}
```

## 3. 已 A 级验证的公式（端到端判官，不再重复推导）

```text
P1  = METHOD + "\n" + path + "\n" + query + "\n" + sha256(body).hexdigest() + "\n" + mua_full
sig[32:64] == sha256(P1).hexdigest()[32:64]                     # 已验：1636/1636
day = int(mua.m) // 86400000
ek  = HMAC-SHA256(ROOT_KEY, "EPOC" + LE32(day))
    ROOT_KEY = hex 029e212aad7ba2892807b2ef9d878ecf5303aeabee4da2664ef8a05a0a48c60f
nk  = HMAC-SHA256(ek, "NONC" + nonce_ascii)                    # nonce = mua.n（32 hex 字符，ASCII 参与）
P2  = P1 + "\n" + mua.m + "\n" + nonce_ascii + "\nS2"
nsig[32:64] == HMAC-SHA256(nk, P2).hex()[32:64]                # 已验：1636/1636
```

注意：
- **query 用原始百分号编码**（不要 unquote；unquote 会失配）。
- **mua_full 用原始头值**（含尾部 `.`；解码/仅第一段都会 0 命中）。
- `ROOT_KEY` 按 hex 字节使用；nonce 用 ASCII hex 字符串参与 HMAC（`bytes.fromhex` 会 0 命中）。

## 4. 各任务的对拍入口（建议契约）

| 任务 | 输入（从记录取） | 目标（从记录取） |
|---|---|---|
| task-5 lane954 | `method/path/query/body_b64/mua_full`（P1 材料）+ 会话内部材料 | `sig_lane16_hex`、`nsig_lane16_hex` |
| task-6 xvm954 | `mua_*`、`s1_ctr`、请求材料、随机源现场值 | `s1_pay56_hex`（及 shell+ctr 拼出的完整 raw / b64） |
| task-7 mua954 | `mua_jwt` 除 k/s 外字段、`body/headers/env` 材料、设备/会话材料 | `mua_k`、`mua_s`、`mua_blob_b64`；as.rnote 的 `d/vd` 另见 capture |
| task-8 devirt954 | trace/相位验证用：`method/url/payload` + 头目标 | 内部函数 I/O 与 `sig/nsig/s1` 全链 |

> 纯算生成器最终只接受**显式入参**（如 env_json、请求材料、随机源值）；语料用于证明生成器在
> 1636 组非样例输入上逐字节正确，以及 ≥3 组任意输入外推。

## 5. 分布摘要（详见 stats）

- hosts：edith.rnote.com 944、edith.xiaohongshu.com 245、www.rnote.com 93、mediacloud.rnote.com 51、
  as.rnote.com 47、gslb.rnote.com 42、rec.rnote.com 37、其他（见 stats）。
- 窗口：`gate_recover` 95、`relogin3` 89、`probe5` 108、`probe6` 97、`zero` 105、`second_plain` 110、
  `restore_verify_final` 108 等（逐文件计数见 `sign_corpus_stats.json` → `per_capture`）。
- `mua_blob_len` 随环境材料变化（示例 464；全量分布可自行统计，不得当作固定长度）。
- `as.rnote.com` 47 条：覆盖 cfg/register/profile/prb/dvf 及 relogin/relaunch 窗口，用于设备注册链对拍。

## 6. 内部调试样本（非交付依赖，只用于核对内部函数语义）

| 文件 | 内容 | 用途 |
|---|---|---|
| `internal_hmac.jsonl` | 1008 条内部 HMAC-SHA256 站点样本：`d16_zero`（S1–S5 共 523 条，含 key/msg/out32）+ `probe6_d22`（485 条；其中 S4 97 条 msg+out 全量、S5 97 条 msg 1072+ 字节但 out 未抓） | 核对 `0x1035ca544` 的 ABI/材料链（S1 EPOC→ek、S2 NONC→nk、S3 TOKN→tk、S4 tk 密文、S5 nk 原像）与 unicorn 仿真 shim |
| `asrnote_corpus.jsonl` | 140 条 as.rnote 链记录：47 条请求（cfg 12/register 11/profile 13/prb 11，含 `d`/`vd`/`e`/五头）+ 93 条 h2 `_R` 响应帧 | mua/d/vd 任务的材料与对拍；实测 register `d` 494–576B、profile `d` 4891–5280B（均 16 倍数附近波动）、prb `d` 92B、cfg 无 d；`vd` decode 后统一 **62B**（6B 外壳 `00 1f 00 00 00 01` 类 + 56B pay，结构与 s1 同族） |

> 生成脚本：`../scripts/lead/export_internal_oracle.py`、`../scripts/lead/export_asrnote.py`。
> 这两个文件是**逆向观察数据**，不是最终交付的运行时依赖；`pure/` 模块不得 import。

## 7. 纪律

- 语料只读；不要修改本目录内容（需要新增字段请在 `build_oracle.py` 加并通知 Lead 重建）。
- 报告命中率必须写：`n/1636`、排除项（38 条 url 截断）、以及是否按 host/端点分层统计。
- 出现失败先按 skill 的 S-05/S-12（编码/容器/顺序）排查，不要把语料口径当算法失败。
- 任何“需要设备现场值”的缺口，报 Lead 的最小动态清单，统一由 Lead 评估是否取（本轮尚未排设备窗口）。
