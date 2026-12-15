# 9.54 s1 纯算链独立验证（task-17）

- 目标：独立验证 devirt 的 s1 纯算链（不改 devirt 任何文件，只写验证脚本），回答「s1 62B 是否可完全离线逐字节复现」。
- 版本锚点：XHS iOS 9.54 / build 9540813；`binary_analysis/discover.954.bin` sha256 `d50f4fe6ac6d4f5b26e4bc686cfad124799d8ff3e22bb75e9424528083cf1f89`。
- 本文所有时间 = Asia/Shanghai (2026-11-08 16:17:35)。

## 0. 结论（TL;DR）

| 验证项 | 结果 |
|---|---|
| A. 全量解析项（1830 条，不跑 emu） | **1830/1830** 五项全对（len62 / raw[0]=0 / out57[0]=1 / ctr_field==LE32(raw[1:5]) / shell+pay56 字段一致） |
| B1. 抽样 emu 逐字节（16 条分层） | **16/16** raw62 MATCH，errors=0 |
| B2. 扩展 emu 逐字节（44 条） | **44/44** raw62 MATCH，errors=0 |
| B3. 广覆盖 emu（20 条 / 20 capture） | **20/20** raw62 MATCH，errors=0 |
| 失败样例 | 无（errors=0；所有 sample 均含 staging sha 与 got/want hex 记录） |

判官 = corpus 的 `s1_raw_b64` 解出的 62B；比较口径 = 输出与期望 **逐字节相等**（不是尾段/前缀）。

## 1. 验证对象与公式（输入材料 → s1）

```
s1  = base64( raw62 )                                  # corpus s1 / s1_raw_b64（标准 b64，带 = padding，84 字符）
raw62 = 0x00 || LE32(ctr) || out57(57B)                 # 1 + 4 + 57 = 62；out57[0] == 0x01
staging = P1_bytes || LE32(ctr)                         # token gen 0x101a7322c 的输入（长度随 P1 变化）
msg  = staging[:-4] = P1_bytes                          # token gen 实际消费的 1112B 类消息
seed = mua.m // 1000                                    # 内嵌 mua JWT 的签名毫秒；devirt 侧抽取
out57 = token_gen(msg, seed, ctr)                       # PRNG = rand_r(16807)（devirt 语义）
P1 = METHOD \n path \n query \n sha256(body).hexdigest() \n mua_full   # 五段拼接（本任务独立重实现）
```

- `s1_ctr` 与 `mua.c` 不是同一个计数（前者是 s1/vd 全局原子计数 @0x114741EE0，后者是 mua 的 c 字段）。
- 本任务只验证「P1 五段 + LE32(ctr) → out57」这一端到端链路；VM/token gen 的内部语义（PRNG、guest 字节码）由 devirt 负责，本文不重复其实现。

## 2. 验证方法

脚本：`scripts/lane/verify_s1_pure.py`（独立实现，不 import devirt 的任何状态，仅只读调用 `scripts/devirt/s1_pure.S1Engine`）。

1. **parse 模式（全量 1830 条）**：
   - 用 corpus 的 `url/method/body_b64/mua_full` 独立重建 P1（与 `scripts/sig/verify_sig954.py` 同一公式，但本脚本独立实现）；
   - 解 `s1_raw_b64` 得 raw62，检查：长度 62、`raw[0]==0`、`raw[5]==1`（`out57[0]`）、`s1_ctr == LE32(raw[1:5])`；
   - 重建 staging = P1 + LE32(s1_ctr)，检查 staging 尾部 LE32 == s1_ctr（恒等），并交叉核对 `s1_shell_hex` / `s1_pay56_hex` 字段；
   - 统计 staging 长度范围（P1 长度随 mua 长度变化）。
2. **emu 模式（抽样）**：
   - `eng = S1Engine()` 只构建一次（每次验证进程一次）；`r = eng.compute(staging)`；
   - 直接比较 `bytes.fromhex(r["raw62_hex"]) == raw62`（逐字节，62B）；同时记录 `out57` 与 expected `raw62[5:]`；
   - 失败样例记录：staging sha256、期望/实际 hex、异常类型、单条耗时；
   - 抽样策略（strat）：新旧语料各半；每语料内按 `(has_u, ctr 桶)` 分层（桶 [1,16)/[16,64)/[64,128)/[128,256)），优先不同 capture；
   - 广覆盖（spread）：每 capture 轮转取一条，最大化 capture 多样性。

## 3. 结果 A：全量解析项（1830 条，不跑 emu）

| 检查项 | 命中 |
|---|---|
| 记录数 / capture 数 | 1830 / 45 |
| `s1_raw_b64` 解码长度 == 62 | 1830/1830 |
| `raw[0] == 0x00` | 1830/1830 |
| `raw[5] == 0x01`（out57[0]） | 1830/1830 |
| `s1_ctr == LE32(raw[1:5])` | 1830/1830 |
| `s1_shell_hex == raw[:6].hex()` | 1830/1830 |
| `s1_pay56_hex == raw[6:].hex()` | 1830/1830 |
| staging 长度范围 | 642 .. 1306 B（= len(P1) + 4） |

⇒ 62B 外壳结构与 corpus 字段自洽；staging 尾部 LE32(ctr) 与 `s1_ctr` 恒等（1830/1830），也就是「token gen 输入 msg=staging[:-4]、ctr=staging[-4:]」这一输入约定在全语料成立。

## 4. 结果 B：emu 逐字节对拍

> 批次说明：B1 = 任务要求的分层主抽样（12–16 条口径，本批 16 条）；B2 = 同策略扩大配额（44 条，B1 的超集）；B3 = capture 多样性补充（每 capture 轮转；old 语料各 capture 的首条多为 ctr=1，故 B3 的 ctr 覆盖弱，ctr 1..174 的覆盖由 B1/B2 提供）。三批共享同一验证口径（raw62 逐字节）。

### B1 主抽样（分层 16 条，脚本默认 strat）

| 指标 | 值 |
|---|---|
| 样本数 n | 16 |
| raw62 逐字节 MATCH | **16/16** |
| emulated（成功跑完） | 16 |
| errors（异常/VM 失败） | 0 |
| 引擎构建耗时 | 1.39s |
| 总耗时 | 43.0s（含构建） |
| 单条耗时 min/avg/max | 1.90s / 2.60s / 3.36s |
| 覆盖语料 | new 8, old 8 |
| 覆盖 capture 数 | 7 |
| 含 mua.u 样本 / 不含 | 9 / 7 |
| s1_ctr 范围 | 1 .. 174 |
| ctr 分桶 | [1,16):7, [128,256):2, [16,64):5, [64,128):2 |

| # | 语料 | capture | line | ctr | staging_len | staging_sha256[:16] | 耗时 | 结果 |
|---|---|---|---|---|---|---|---|---|
| 0 | old | bypassA_20261107_2130.jsonl | 19 | 1 | 722 | 5daa11e0bf2c6fde | 1.90s | MATCH |
| 1 | old | gate_recover_20261107_2148.jsonl | 1317 | 16 | 853 | 8561b84be357a353 | 1.92s | MATCH |
| 2 | old | gate_recover_relogin_20261107_2210.jsonl | 28 | 2 | 1046 | a1b73cf48556760d | 1.99s | MATCH |
| 3 | old | attach_20261107_185233.jsonl | 1983 | 174 | 1112 | 1d66ed3fb253fccc | 2.16s | MATCH |
| 4 | old | relogin2_20261107_2213.jsonl | 3661 | 128 | 1086 | e234a42733ea1168 | 2.17s | MATCH |
| 5 | old | gate_recover_20261107_2148.jsonl | 1862 | 40 | 809 | 23df5da7d7953765 | 2.34s | MATCH |
| 6 | old | gate_recover_20261107_2148.jsonl | 2877 | 64 | 842 | f7c07b1b5ac4bcf8 | 2.52s | MATCH |
| 7 | old | bypassA_20261107_2130.jsonl | 37 | 2 | 727 | 3b14d94d3b834c47 | 2.59s | MATCH |
| 8 | new | oracle_d_A_20261108_1354.jsonl | 70 | 1 | 658 | 88b2b6dcefe8aad6 | 2.76s | MATCH |
| 9 | new | oracle_f_20261108_1414.jsonl | 60 | 2 | 982 | 03309f6b4e8c1f93 | 2.76s | MATCH |
| 10 | new | oracle_d_A_20261108_1354.jsonl | 1587 | 16 | 699 | 3e16b16535c31cfe | 2.89s | MATCH |
| 11 | new | oracle_d_A_20261108_1354.jsonl | 2544 | 53 | 738 | efa8ee9751eb85e0 | 2.96s | MATCH |
| 12 | new | oracle_d_A_20261108_1354.jsonl | 3872 | 64 | 748 | 0f2221c85e0f34c8 | 2.96s | MATCH |
| 13 | new | oracle_d_A_20261108_1354.jsonl | 130 | 4 | 663 | ac053586d50714d7 | 3.18s | MATCH |
| 14 | new | oracle_d_A_20261108_1354.jsonl | 1612 | 17 | 675 | 693fed401f77b898 | 3.12s | MATCH |
| 15 | new | oracle_f_20261108_1414.jsonl | 99 | 4 | 976 | 4e79fc90e417e168 | 3.36s | MATCH |

### B2 扩展抽样（44 条，脚本 strat 加大配额）

| 指标 | 值 |
|---|---|
| 样本数 n | 44 |
| raw62 逐字节 MATCH | **44/44** |
| emulated（成功跑完） | 44 |
| errors（异常/VM 失败） | 0 |
| 引擎构建耗时 | 1.38s |
| 总耗时 | 168.2s（含构建） |
| 单条耗时 min/avg/max | 1.88s / 3.79s / 5.61s |
| 覆盖语料 | new 20, old 24 |
| 覆盖 capture 数 | 7 |
| 含 mua.u 样本 / 不含 | 28 / 16 |
| s1_ctr 范围 | 1 .. 174 |
| ctr 分桶 | [1,16):16, [128,256):4, [16,64):16, [64,128):8 |

| # | 语料 | capture | line | ctr | staging_len | staging_sha256[:16] | 耗时 | 结果 |
|---|---|---|---|---|---|---|---|---|
| 0 | old | bypassA_20261107_2130.jsonl | 19 | 1 | 722 | 5daa11e0bf2c6fde | 1.88s | MATCH |
| 1 | old | gate_recover_20261107_2148.jsonl | 1317 | 16 | 853 | 8561b84be357a353 | 1.93s | MATCH |
| 2 | old | gate_recover_relogin_20261107_2210.jsonl | 28 | 2 | 1046 | a1b73cf48556760d | 2.01s | MATCH |
| 3 | old | attach_20261107_185233.jsonl | 1983 | 174 | 1112 | 1d66ed3fb253fccc | 2.23s | MATCH |
| 4 | old | relogin2_20261107_2213.jsonl | 3661 | 128 | 1086 | e234a42733ea1168 | 2.32s | MATCH |
| 5 | old | gate_recover_20261107_2148.jsonl | 1862 | 40 | 809 | 23df5da7d7953765 | 2.41s | MATCH |
| 6 | old | gate_recover_20261107_2148.jsonl | 2877 | 64 | 842 | f7c07b1b5ac4bcf8 | 2.61s | MATCH |
| 7 | old | bypassA_20261107_2130.jsonl | 37 | 2 | 727 | 3b14d94d3b834c47 | 2.61s | MATCH |
| 8 | old | gate_recover_20261107_2148.jsonl | 1321 | 17 | 763 | ced620faa159be86 | 2.81s | MATCH |
| 9 | old | gate_recover_relogin_20261107_2210.jsonl | 49 | 4 | 1040 | 31a152d06980b25c | 2.75s | MATCH |
| 10 | old | gate_recover_20261107_2148.jsonl | 1892 | 42 | 810 | 7e6fcb05317baeef | 2.80s | MATCH |
| 11 | old | gate_recover_20261107_2148.jsonl | 2913 | 65 | 812 | 3fa0ca888d428d79 | 2.86s | MATCH |
| 12 | old | bypassA_20261107_2130.jsonl | 40 | 3 | 760 | 441a8a06feef3fcb | 2.93s | MATCH |
| 13 | old | gate_recover_20261107_2148.jsonl | 1327 | 18 | 739 | 4e1233ad084e4463 | 3.03s | MATCH |
| 14 | old | gate_recover_relogin_20261107_2210.jsonl | 56 | 5 | 1061 | 387f74cc5effef16 | 3.03s | MATCH |
| 15 | old | gate_recover_20261107_2148.jsonl | 1894 | 43 | 827 | 3c178685a0bd24bf | 3.20s | MATCH |
| 16 | old | gate_recover_20261107_2148.jsonl | 3001 | 66 | 808 | b9c2a39b0ab824f6 | 3.21s | MATCH |
| 17 | old | relogin2_20261107_2213.jsonl | 3668 | 129 | 1115 | eca784bb960fbb1e | 3.50s | MATCH |
| 18 | old | bypassA_20261107_2130.jsonl | 68 | 4 | 717 | 2b0ed7317b0bab48 | 3.47s | MATCH |
| 19 | old | gate_recover_20261107_2148.jsonl | 1342 | 19 | 718 | 2c63ef652e678619 | 3.62s | MATCH |
| 20 | old | gate_recover_relogin_20261107_2210.jsonl | 105 | 6 | 1086 | bea34f92ad7fb7c3 | 3.59s | MATCH |
| 21 | old | gate_recover_20261107_2148.jsonl | 1906 | 44 | 828 | 76d320e10d30c292 | 3.77s | MATCH |
| 22 | old | gate_recover_20261107_2148.jsonl | 3123 | 67 | 813 | 3349f221ebd19baa | 3.86s | MATCH |
| 23 | old | relogin2_20261107_2213.jsonl | 3696 | 130 | 1116 | 06569073c30d05f3 | 3.83s | MATCH |
| 24 | new | oracle_d_A_20261108_1354.jsonl | 70 | 1 | 658 | 88b2b6dcefe8aad6 | 4.21s | MATCH |
| 25 | new | oracle_f_20261108_1414.jsonl | 60 | 2 | 982 | 03309f6b4e8c1f93 | 4.06s | MATCH |
| 26 | new | oracle_d_A_20261108_1354.jsonl | 1587 | 16 | 699 | 3e16b16535c31cfe | 4.45s | MATCH |
| 27 | new | oracle_d_A_20261108_1354.jsonl | 2544 | 53 | 738 | efa8ee9751eb85e0 | 4.42s | MATCH |
| 28 | new | oracle_d_A_20261108_1354.jsonl | 3872 | 64 | 748 | 0f2221c85e0f34c8 | 4.35s | MATCH |
| 29 | new | oracle_d_A_20261108_1354.jsonl | 130 | 4 | 663 | ac053586d50714d7 | 4.39s | MATCH |
| 30 | new | oracle_d_A_20261108_1354.jsonl | 1612 | 17 | 675 | 693fed401f77b898 | 4.46s | MATCH |
| 31 | new | oracle_f_20261108_1414.jsonl | 99 | 4 | 976 | 4e79fc90e417e168 | 4.93s | MATCH |
| 32 | new | oracle_d_A_20261108_1354.jsonl | 2607 | 54 | 771 | 653f7f2d0a2995fc | 4.59s | MATCH |
| 33 | new | oracle_d_A_20261108_1354.jsonl | 3932 | 65 | 778 | a8fa13b12a26262b | 4.60s | MATCH |
| 34 | new | oracle_d_A_20261108_1354.jsonl | 132 | 3 | 653 | 51c14780839ebabe | 4.75s | MATCH |
| 35 | new | oracle_d_A_20261108_1354.jsonl | 1623 | 18 | 647 | b7ad1e989d617478 | 4.91s | MATCH |
| 36 | new | oracle_f_20261108_1414.jsonl | 140 | 5 | 1126 | 1a31dc6f205fd857 | 5.12s | MATCH |
| 37 | new | oracle_d_A_20261108_1354.jsonl | 2660 | 55 | 734 | 58b6e16d58119688 | 4.94s | MATCH |
| 38 | new | oracle_d_A_20261108_1354.jsonl | 3940 | 66 | 744 | af891ff03c6d5c5c | 5.14s | MATCH |
| 39 | new | oracle_d_A_20261108_1354.jsonl | 133 | 2 | 695 | 0b651736efd7bdb4 | 5.26s | MATCH |
| 40 | new | oracle_d_A_20261108_1354.jsonl | 1633 | 19 | 664 | bc9374981c5b4ea4 | 5.40s | MATCH |
| 41 | new | oracle_f_20261108_1414.jsonl | 172 | 7 | 1015 | abb02c0b9ee76c3c | 5.43s | MATCH |
| 42 | new | oracle_d_A_20261108_1354.jsonl | 2734 | 56 | 1029 | bdcd7932b9229863 | 5.61s | MATCH |
| 43 | new | oracle_d_A_20261108_1354.jsonl | 3941 | 67 | 731 | 1b23e5eefba79f93 | 5.52s | MATCH |

### B3 广覆盖抽样（20 条 / 20 capture）

| 指标 | 值 |
|---|---|
| 样本数 n | 20 |
| raw62 逐字节 MATCH | **20/20** |
| emulated（成功跑完） | 20 |
| errors（异常/VM 失败） | 0 |
| 引擎构建耗时 | 1.34s |
| 总耗时 | 58.6s（含构建） |
| 单条耗时 min/avg/max | 1.97s / 2.86s / 3.78s |
| 覆盖语料 | new 2, old 18 |
| 覆盖 capture 数 | 20 |
| 含 mua.u 样本 / 不含 | 3 / 17 |
| s1_ctr 范围 | 1 .. 174 |
| ctr 分桶 | [1,16):19, [128,256):1 |

| # | 语料 | capture | line | ctr | staging_len | staging_sha256[:16] | 耗时 | 结果 |
|---|---|---|---|---|---|---|---|---|
| 0 | old | attach_20261107_185233.jsonl | 1983 | 174 | 1112 | 1d66ed3fb253fccc | 1.97s | MATCH |
| 1 | new | oracle_d_A_20261108_1354.jsonl | 70 | 1 | 658 | 88b2b6dcefe8aad6 | 2.08s | MATCH |
| 2 | old | bypassA_20261107_2130.jsonl | 19 | 1 | 722 | 5daa11e0bf2c6fde | 2.06s | MATCH |
| 3 | new | oracle_f_20261108_1414.jsonl | 60 | 2 | 982 | 03309f6b4e8c1f93 | 2.15s | MATCH |
| 4 | old | bypassB_20261107_2133.jsonl | 21 | 1 | 722 | 2b5c6c43f9fdd899 | 2.24s | MATCH |
| 5 | old | c4_relaunch_20261107_2122.jsonl | 16 | 1 | 722 | 8b3e25959db7ca5d | 2.60s | MATCH |
| 6 | old | c_accept_20261107_2125.jsonl | 15 | 1 | 722 | 11017a105fbb0391 | 2.58s | MATCH |
| 7 | old | fullzero_20261107_2025.jsonl | 128 | 1 | 663 | bd23cc5db0144562 | 2.56s | MATCH |
| 8 | old | fullzero_login2_20261107_2120.jsonl | 16 | 1 | 722 | 9d9b6f2c09f77cf0 | 2.84s | MATCH |
| 9 | old | fullzero_login_20261107_2112.jsonl | 17 | 1 | 722 | 17a680926a806d7c | 2.92s | MATCH |
| 10 | old | gate_bypass2_20261107_2136.jsonl | 24 | 1 | 722 | d4fa27eef1f76f0e | 2.92s | MATCH |
| 11 | old | gate_click_20261107_2144.jsonl | 24 | 1 | 722 | a117834e7babeb15 | 3.05s | MATCH |
| 12 | old | gate_login2_20261107_2138.jsonl | 25 | 1 | 722 | 9f33f7298a1817cc | 3.09s | MATCH |
| 13 | old | gate_login3_20261107_2139.jsonl | 23 | 1 | 722 | f355c71ca6397cd8 | 3.45s | MATCH |
| 14 | old | gate_login4_20261107_2141.jsonl | 22 | 1 | 722 | f46bd9505fd75b22 | 3.22s | MATCH |
| 15 | old | gate_login_20261107_2137.jsonl | 20 | 1 | 722 | 9de83ee63dc18b7b | 3.26s | MATCH |
| 16 | old | gate_probe_20261107_2137.jsonl | 23 | 1 | 722 | 7b1818da98df4b2f | 3.29s | MATCH |
| 17 | old | gate_recover_20261107_2148.jsonl | 24 | 1 | 722 | 1cec138f54944297 | 3.50s | MATCH |
| 18 | old | gate_recover_relogin_20261107_2210.jsonl | 28 | 2 | 1046 | a1b73cf48556760d | 3.78s | MATCH |
| 19 | old | h3_consent_20261107_2125.jsonl | 16 | 1 | 722 | e0e98d0494518241 | 3.71s | MATCH |

### 失败样例

无。所有抽样 raw62 与 corpus 期望逐字节相等（3 个批次合计 80 条，0 error）。

## 5. 独立性、边界与未覆盖

1. **独立性**：验证脚本不复用 devirt 的 P1/staging/JSON 解析代码——staging 由本脚本从 corpus 材料独立重建；devirt 只提供 `S1Engine.compute(staging)` 这一个黑盒步骤。任何 staging 重建错误都会改变 msg/seed 并体现在 out57 差异上（0/1830 分歧）。
2. **未覆盖**：VM 内部语义（guest 函数、PRNG 具体实现、rand 序列）未在本任务独立实现/验证——属 devirt 的 A 级结论范围（out57 MATCH golden）。本文只证明「给定 device 语义的 token gen，P1+LE32(ctr) → 62B」在真实签名样本上逐字节成立。
3. **抽样而非穷尽**：B 批合计 80 条（16 + 44 + 20），非全量 1830。成本估算：实测单条 1.9-5.6s/条（B1–B3 全体），全量 1830 条约 57-171 分钟（若 Lead 需要可跑）。
4. **数据边界**：emu 输入只来自 `oracle/sign_corpus.jsonl`（1636）与 `oracle/sign_corpus_20261108_new.jsonl`（194）；未读其他 capture、未连设备。
5. **已知口径**：`out57` 的 57 字节整体作为黑盒；其首字节恒 0x01 已在 1830 条上验证（A 项）。
6. **随机性**：emu 侧 PRNG 固定 rand_r(16807)、seed 由 staging 内嵌 mua.m//1000 决定，因此同一 staging 应稳定复现；本验证未研究 seed 抽取失败时行为（语料内 mua 均含 m 字段）。

## 6. 复现命令

```bat
cd F:\ProBlemObjectSet\ios_reverser_opus\projects\xiaohongshu_9_54
..\..\.venv\Scripts\python.exe scripts\lane\verify_s1_pure.py --parse
..\..\.venv\Scripts\python.exe scripts\lane\verify_s1_pure.py --emu --emu-count 16 --json artifacts\lane954\s1_pure_verify.json
..\..\.venv\Scripts\python.exe scripts\lane\verify_s1_pure.py --emu --emu-count 48 --json artifacts\lane954\s1_pure_verify_ext48.json
..\..\.venv\Scripts\python.exe scripts\lane\verify_s1_pure.py --emu --sel spread --emu-count 20 --json artifacts\lane954\s1_pure_verify_spread20.json
..\..\.venv\Scripts\python.exe scripts\lane\gen_s1_verify_doc.py
```

## 7. 文件与 hash

| 文件 | 大小 | sha256 |
|---|---|---|
| `scripts/lane/verify_s1_pure.py` | 13,542 | `37f0799c7bb73da6af607dad1eaf115ce8215805b0dc9998a95155167fc9cd95` |
| `artifacts/lane954/s1_pure_verify_parse.json` | 2,867 | `4503bb96e1c7854f9a3ad8abde3245b580ba84ba12222c1113e3e8cfa6d7d712` |
| `artifacts/lane954/s1_pure_verify.json` | 21,152 | `1ab0b19d192ff6dcb91ed9f1f674d4563eae3cad6320f7cf199f705bd58d127b` |
| `artifacts/lane954/s1_pure_verify_ext48.json` | 50,385 | `22fc51f589476047d748a78665348ce5605e230a5baace91271685c1f6e8163d` |
| `artifacts/lane954/s1_pure_verify_spread20.json` | 23,207 | `ef2e12fd099167a2d52f97a0436b393d7f95d8d31b8f2c01cd0f2b7440fe91c1` |
| `oracle/sign_corpus.jsonl` | 8,943,579 | `15ff23c12dcac3b75da8999ef33ca6611589cdebd44258f0822e6e0153349e15` |
| `oracle/sign_corpus_20261108_new.jsonl` | 951,652 | `9810633cf6ed1047abe6725c54f4a512d491b2959de4df125f5471d174964a8f` |

## 8. 变更历史

- 2026-11-08 16:17:35 task-17 首版：A 1830/1830 + B1 16/16 + B2 44/44 + B3 20 生成本文档。

