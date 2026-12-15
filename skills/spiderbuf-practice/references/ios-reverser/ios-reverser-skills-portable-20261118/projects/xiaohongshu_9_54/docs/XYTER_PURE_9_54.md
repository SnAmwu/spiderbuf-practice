# 小红书 9.54 `shield` 请求头纯算交付（XYTER_PURE_9_54）

- 目标版本：小红书 9.54（`CFBundleShortVersionString`=9.54 / build 9540813，bundle `com.xingin.discover`）
- 样本设备：iPhone 7 Plus / iOS 15.8.8（palera1n rootless），项目 `projects/xiaohongshu_9_54`
- 结论等级：**A（逐字节 36/36 + 事件级 42/42 哈希链）**；两个输入项（f2 / trailer）语义未解，按「输入项/会话材料」交付（见 §7 边界）

## 1. 结论

请求头 `shield` 的值是 218 字符串：

```
shield = "XY" + std_base64(raw162)          # 218 = 2 + 216（raw162 无填充）
```

而 `raw162` 可由 162 字节常量表 + 6 个输入字段的 XOR 逐字节生成：

```
raw[0:2]   = 8e fe
raw[i+2]   = PT160[i] XOR KS160[i]   (i=0..159)
```

实现见 `pure/xyter.py`（自包含，不读 capture、不依赖设备）：

```
raw = 8e fe | 常量 | build^K1 | 常量 | device_id^K4 | 常量 | x5^K5 | 常量 |
      x6^K6 | 常量 | x7^K7 | 常量 | sid_digits^Ksid | 常量 | f2 | trailer
```

## 2. raw162 布局（实测，41 条真机样本锚定）

| raw 偏移 | 长度 | 内容 | 来源 |
|---|---|---|---|
| `[0:2)` | 2 | `8e fe`（magic） | 常量 |
| `[2:9)` | 7 | `00 07 55 69 9b 86 a6` | 常量 |
| `[9:16)` | 7 | `"9540813"` XOR `ee917ca5a4c951` | 输入（build 串） |
| `[16]` | 1 | `4d` | 常量 |
| `[17:53)` | 36 | `device_id` XOR `31c4bc67…ea2e` | 输入（设备 UUID 字符串） |
| `[53]` | 1 | `fe` | 常量 |
| `[54:70)` | 16 | `x5` XOR `41d7b2d2…f8cd` | 随机 16B（`arc4random` 类） |
| `[70:72)` | 2 | `4c 57` | 常量 |
| `[72:92)` | 20 | `x6` XOR `9f170814…34dc` | `SHA1(x5‖x7)[:20]`（42/42） |
| `[92:94)` | 2 | `4d 6a` | 常量 |
| `[94:118)` | 24 | `x7` XOR `0ba7cb65…ca3b` | `r7(4B)‖SHA1(const44‖r7)[:20]`（42/42） |
| `[118:120)` | 2 | `fe 44` | 常量 |
| `[120:142)` | 22 | e.sid 的 22 位数字串 XOR `6b691d0c…4c74` | 输入（见 `pure/sid.py`） |
| `[142:144)` | 2 | `c2 34` | 常量 |
| `[144:146)` | 2 | `f2`（逐请求变化） | **输入项**（随机 2B；语义未解，见 §7） |
| `[146:162)` | 16 | `trailer`（同一 launch 恒定、跨 launch 变） | **输入项/会话材料**（默认取实测值，见 §7） |

`const44_ascii`（x7 哈希链的固定前缀，42/42）：

```
RCQFjxiJjREgJtkZaFhBtMAUZe9mZlRB5XelAoxHE9Y=
```

## 3. 哈希链（事件级 A，42/42）

动态窗口 12（`capture/xhs954_xyter12_20261109_030115.jsonl`）：

- 每次 core 调用（`0x10d79752c`）记录 6 输入 + `sp+0x150` 输出 216 字符；
- `x7 = r7(4B random) ‖ SHA1(const44_ascii ‖ r7)`，42/42；
- `x6 = SHA1(x5 ‖ x7)`，42/42；
- `x5` 为 16B 随机；`sid` 22 位数字串（= `e.sid` 的 decimal 部分）；
- 输出即 `shield` 去掉 `"XY"` 前缀后的 216 字符。

静态锚点（详见 `docs/XYTER_9_54.md`）：

- `+[XYSSHandle reqAuthorityWithHeaders:request:bodyData:]` 真身 `0x10d77a288`（Swift 实现；thunk `0x10006eacc` → 跳转表 `0x107c74a0c`）；
- core `0x10d79752c`：`w0=2`、`w2=0xECFAAF02`、`w3=enum`、`x1/x4..x7/[sp]`=6 个 `std::string*`、`x8`=输出 std::string*（真机 `sp+0x150`）；
- 结果拼前缀 `"XY"`（`0x111bb7980`，lazy 解密 `0x101b21144–0x101b21194`，XOR 键 `0x69/0x59/0x72`）后 `addValue:forHTTPHeaderField:@"shield"`（`0x10d79d1b0`，selref 0x11342c1c8）。

## 4. 复现与验收

```bash
# 自测（无需设备/数据）
.venv/Scripts/python.exe pure/xyter.py

# 独立验收：对 41 条真机样本逐字节重建（36 通过；idx34-38 为 core↔ra 配对异常行）
.venv/Scripts/python.exe scripts/lead/verify_xyter_pure.py
# → xyter pure verification: 36/41 match
# → RESULT OK (expected 36, known 5 bad-pairing rows are idx34-38)
```

生成 API（`pure/xyter.py`）：

```python
from pure import xyter
shield = xyter.build_shield(device_id=..., sid_digits=b"1794116898542080655725")
# 或显式指定 x5/x6/x7/f2/trailer 复现某条真机样本
raw = xyter.build_raw(device_id=..., sid_digits=..., x5=..., x6=..., x7=..., f2=..., trailer=...)
d = xyter.decode_shield(shield)   # 校验/反解
```

## 5. 证据清单（sha256）

| 文件 | 大小 | sha256 |
|---|---|---|
| `capture/xhs954_xyter12_20261109_030115.jsonl` | 160,680B | `7cf627167dc039780be780d10e6867e84b49f946d4a8a91194c08e14c6e3645a` |
| `artifacts/xyter/c12_cores_20261109_030115.jsonl` | 54,517B | `10c0ad4de3bc066613d0ed4b62bc88f333c16c042b8f67fae10faa6644155d91` |
| `artifacts/xyter/ra218_samples_20261109_0226.jsonl`（86 条 218 头） | 59,325B | `ce81a7f5…`（见 devirt 产物） |
| `pure/xyter.py` | 7,599B | `93596db8…`（见 `artifacts/hashes_final_20261108.md`） |
| `scripts/lead/verify_xyter_pure.py` | 2,395B | `5e3305aa…` |
| `artifacts/lead/xyter_gen_table.json` | 1,689B | `4afc30c6…` |
| `artifacts/devirt954/xyter_ks160.json` | — | 见 devirt §22.5 |

## 6. 跨会话对照（86 条样本 vs 41 条样本）

- 常量区（raw[0:143] 的非输入位）跨会话逐字节一致 → 常量表稳定；
- `f2`（raw[144:146)）逐请求变化，分布均匀、与 ts/r7/各摘要切片均无相关（devirt 1267 候选 0 命中）→ 随机 2B；
- `trailer`（raw[146:162)）同一 launch 内 36/36 恒定、跨 launch 变（02:26 窗与 03:01 窗首字节/第 154 字节不同）→ 会话材料。

## 7. 边界与未解（字段级）

1. **`f2`（raw[144:146)，2B）**：逐请求随机，写入指令未定位；按输入项处理（生成器可随机）。
2. **`trailer`（raw[146:162)，16B）**：同 launch 恒定、跨 launch 变；写入点未定位，按「会话材料输入项」处理（默认取 03:01 窗实测值）。若服务端对该段有校验，需再用真实 launch 的 trailer 替换 —— 目前无服务端拒绝证据（未做线上验证，见 §8）。
3. `x5` 的随机源、`r7` 的随机源均为本地随机（与 s1 token gen 的 `rand_r` 无共享）。
4. `shield` 头只加在 edith/fe-resource 等业务请求上；`as.rnote.com` 注册链不加（窗口 12 负证据：prb 有 sign 无 ra）。
5. 服务端是否验证 raw 的 `f2/trailer` 字节未知；本交付按「客户端可生成、逐字节等同真机样本」验收。

## 8. 判定口径

- 纯算（①本地生成）：raw162 全部字节由输入 + 常量 + XOR 生成，不依赖设备材料/中间态/oracle；
- 输入项：`device_id`（②设备态）、`sid_digits`（②/③）、`x5/r7/f2`（本地随机）、`trailer`（会话材料）；
- 逐字节验收：41 条真机样本 **36/36** 通过（5 条为 core↔ra 配对异常，x5 段本身错位，已由 devirt 与 Lead 双向确认）。
