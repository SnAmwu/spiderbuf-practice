# 算法第三轮：cfg#3 配置表 + 21 新 key + Gorgon 新样本（task-51）

> 材料：`dynamic/nextprobe23/{config_wide/(4×64KB hex, extracted.txt, key_candidates.txt, candidate_16B.txt), crlf_samples/, values/gorgon_values.txt}`、181 抓包、92 key 空间。
> 产出：`devirt/sign_core/algo_bruteforce3/results.json`；脚本 `scripts/vm_algo3_task51.py`。纯离线。

## 0. 结论摘要

| # | 项目 | 结果 |
|---|---|---|
| 1 | **cfg#3 配置表完整结构定位** | 4 个 64KB 窗口；**cfg#3 = `cfg_3_common_key.hex`**（anchor=common_key）：模板序列偏移 `X-Gorgon@25436, X-Khronos, %u, sign_key@25476, common_key@25492, X-Cylons@25508, X-Medusa, %u-%s-%s@25540, X-Helios@25556, iOS(≈25572)`；**8×16B key 表紧接 iOS 后 @25628 起、stride 48B**：`04b29480… / 7dc22b2c… / e98d2f00… / f0036511… / 73e41d52… / 45ca7e17… / f866b105… / cede084a…`（与 probe4 8-key 表顺序一致） |
| 2 | **21 新 16B key（cfg#3）** | 21 个唯一 32hex（含前 8 key + `30c8cb0f…/593fa435…/acf6ca90…/fd8d1a41…/167774bf…/fa4c0a5b…/d577baf7…/3b16b507…/5a0f2750…/bc7f790f…/0f33476d…` 等；`d5026c8c…/2e8ab122…` 在 3 个 dump 重复=固定 key）；key 表与模板字段：8 个主 key 在 `iOS` 后 48B stride，其余 key 在相邻表项/重复区 |
| 3 | **21 新 key 扩展空间重跑** | keys_total=**92**（40 旧变体 + 21 新 × 4 变体 raw16/ascii32/md5/sha256，去重叠）；消息模板 **575 + 拼接流小写样式**（x-argus+x-khronos、url+khronos lower、全字段 lower concat 等）；Gorgon 20B（8 摘要算法）→ **0 命中**；Helios 36B（6 摘要算法 + AES-GCM 3 种 36B 布局 ×92 key=3312 组）→ **0 命中** |
| 4 | **Gorgon 新样本结构验证** | `8404e00c28009039fc820eaf36c06c14774ca706d536e0cacb91`（52hex）：pos0=0x84/pos1=0x04/pos2=0xE0（∈181 flags 集 {0,32,…,224}）/pos4=0x28（∈{0x28,0x00}）/pos5=0x00/**tail20 熵 4.222（181 均值 4.242）**→ **fits=True，完全符合抓包结构统计**；并入 182 样本统计 |

## 1. cfg#3 配置表解析（`config` 字段）
- 文件：`cfg_3_common_key.hex`（64KB；另 3 个窗口为 sign_key/common_key/%u-%s-%s anchor 副本）。
- 模板字段序列与偏移（cfg#3 窗口内）：`X-Gorgon@25436` → `X-Khronos` → `%u` → `sign_key@25476` → `common_key@25492` → `X-Cylons@25508` → `X-Medusa` → `%u-%s-%s@25540` → `X-Helios@25556` → `iOS`（≈25572）。
- **8×16B key 表**：`iOS` 后 `@25628` 起，每 48B 一个 32hex ASCII（32 字符 + 16B 对齐/间隔），顺序：
  0 `04b29480233f4def5c875875b6bdc3b1`、1 `7dc22b2c6a992f0232345df41303f5ea`、2 `e98d2f001da5678b39482efbdf5770dc`、3 `f0036511a681da731501008a14354fa3`、4 `73e41d5295b696cc41657fef7bba312e`、5 `45ca7e170e474edadd7d40972a193ace`、6 `f866b105da86ad7edbaf9846a68fdbab`、7 `cede084aa3812c79e4614ee74ba582dd`。
  → 与 probe4 运行期 8-key 表**顺序完全一致**（cfg 表 = 这 8 个 + 邻近 13 个 key 条目）。
- 21 个唯一 32hex key（cfg#3，含重复项去重）：前 8 同上，另 13：
  `30c8cb0fcd3ea4c95cfd5170df341924`、`593fa435c8460ab2ac0b86b32e28de66`、`acf6ca909d36d3c37e2d0fe0995c4ebd`、`fd8d1a41d3c56026d47f1f8ba146eb99`、`167774bf518c11948aa0784351ccf5a9`、`fa4c0a5bbd8dcedf5ee28719c5bb1df1`、`d577baf77507bcdc348a7198c9b46c40`、`3b16b50720c5a3c4ec2f17ddaa147ecb`、`5a0f2750fddd2b6b9b11e7e76930d3cc`、`bc7f790ffabafb6c55622d1b4bf56718`、`0f33476daaa371d8141c3f03f1f7dd06`、`d5026c8c87548131832e0a6aaea7dfda`、`2e8ab1223d07836ad4fc65fc581b4808`。
- **sign_key/common_key 值**：窗口内只有名称 + 相邻 32hex key 表；无独立值字段可见（值为运行期指针/表项）→ key→模板对应关系按「8 主 key 对应 iOS 后 8 表项」+「其余 13 个为邻近/重复表项」记录（`key_to_field` 字段）。

## 2. 新 key 空间重跑（92 keys）
- key 空间：旧 40 变体 + 21 新 32hex × 4 变体（raw16/ascii32/md5(raw)/sha256(raw)）= 92 keys。
- 消息模板：原 575 + 拼接流小写样式（`x-argus<argus>x-khronos<khronos>`、`url.lower()+khronos`、全字段 lower concat 等）。
- **Gorgon 20B**：8 摘要算法（SHA1、SHA1(key‖msg)、SHA1(msg‖key)、HMAC-SHA1、SHA256 截 20B×3 种拼接）→ **首样本 0 命中**（无需 181 校验）。
- **Helios 36B**：6 摘要算法（HMAC-SHA256/SHA1、SHA256、SHA256(key‖msg)、HMAC/SHA384 截 36）→ **0**；**AES-GCM**（36B 布局 first12/4+12+8+12/last12，92 keys → **3312 组**）→ **0**。
- ⇒ 21 个新 key + cfg#3 模板样式仍未命中；Gorgon/Helios 的 key/消息/算法不在当前可见空间。

## 3. Gorgon 新样本结构（并入统计）
- 新样本 `8404e00c28009039fc820eaf36c06c14774ca706d536e0cacb91`（52 hex）逐字段对照 181 抓包统计：
  | 字段 | 抓包（181） | 新样本 | 判定 |
  |---|---|---|---|
  | pos0/pos1 | 恒 84/04 | 84/04 | ✅ |
  | pos2 | {0,32,64,96,128,160,192,224}（3-bit flags） | 0xE0(224) | ✅ |
  | pos4 | {0x28(143), 0x00(38)} | 0x28 | ✅ |
  | pos5 | 恒 0x00 | 0x00 | ✅ |
  | tail20 熵 | mean 4.242 | 4.222 | ✅ 同分布 |
- **fits=True**：新样本完全符合结构；已纳入 182 样本统计（`gorgon_stats`）。

## 4. 剩余动态输入清单（probe24）
| 优先级 | 需求 | 说明 |
|---|---|---|
| P0 | Gorgon/Helios **值写入 PC** | watchpoint 抓生成函数、真实 key 与消息（含拼接流真实样式） |
| P0 | **cfg#3 key 表使用点** | hook 0x10cd93a08/0x10cde5ed0 等表读取者，抓 sign_key/common_key/8-key 表项的**实际用途与实参** |
| P1 | Medusa 加密 key/nonce | 生成函数处抓加密前后 buffer（前 16B 结构头已知可校验） |
| P1 | 拼接流完整样式 | probe23 只取到 x-argus/x-gorgon 片段；需完整请求头拼接流（含 x-tython/x-medusa/x-helios 顺序） |
| P1 | 白盒/VM 候选 | 若 8-key 表用于白盒/VM（非直接 HMAC key），需按 CFF 路径取中间值 |
| P2 | 21 key 的语义 | 确认 13 个邻近 key 是否为 sign_key/common_key 的实际值/派生来源 |

## 5. 复现
```powershell
.\.venv\Scripts\python.exe projects/soda_music/scripts/vm_algo3_task51.py
# 输出 devirt/sign_core/algo_bruteforce3/results.json
```

## 6. 否证/未解
- 否证：92 key（含 21 新）× 575+拼接流模板 × 8/6 摘要算法，Gorgon/Helios 仍 0 命中；Helios AES-GCM 3312 组 0 命中。
- 已证：新 Gorgon 样本结构完全符合 181 统计（flags/pos4/pos5/tail20 分布）。
- 未解：Gorgon/Helios 真实算法与 key；cfg#3 8×16B key 表在签名中的实际使用点；Medusa 加密参数；拼接流完整样式。
