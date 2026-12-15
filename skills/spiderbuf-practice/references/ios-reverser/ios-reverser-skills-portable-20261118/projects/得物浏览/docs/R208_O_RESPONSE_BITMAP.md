# `/o` 响应风控位图（316 B JSON）— R208 原始证据解码

> 数据源：`artifacts/r208_ios7plus_native_capture/blobs/000162_ssl_R.bin`、`000179_ssl_R.bin`（两次冷启动，**字节完全相同**）。
> 这是 `POST dav.dewu.com/o` 的响应，不是 `/call`（修正历史误记，R208 capture 已确认）。

## 1. 原始 JSON（[RAW]，逐字节）

```json
{"rt":"300","rcbg":"1","ssd":"1","cst":"1","rz":"0","umc":"1","skc":"1","akt":"300","sig":"1","rsmp":"1","hep":"1","ics":"1","rhri":"1","pvc":"1","gpf":"1","tapl":"0","flg":"0","ats":"1","art":"1","fli":"1","ncw":"1","adl":"6","wpc":"1","rpk":"1","rc":"3","th":"1","rfh":"1","redt":"20","rpt":"1","nsb":"1","ro":"1"}
```

- 31 个键，全部为字符串值；长度 316 B（含结尾无换行/无 padding）。
- 两次冷启动（22:07:56 / 22:11:06）该响应 **byte-identical** → 不是一次性 challenge，更像服务端为该设备/会话下发的**策略/特征快照**。
- `/o` 请求本身 54 B 明文：`a=<ms>&b=UUID<device_uuid>`（R208 已记录）。

## 2. 字段清单（按出现顺序）

| 键 | 值 | 备注 |
|---|---|---|
| `rt` | 300 | 数值型字符串（下同：`akt`=300、`redt`=20、`adl`=6、`rc`=3） |
| `rcbg`/`ssd`/`cst`/`umc`/`skc`/`sig`/`rsmp`/`hep`/`ics`/`rhri`/`pvc`/`gpf`/`ats`/`art`/`fli`/`ncw`/`wpc`/`rpk`/`th`/`rfh`/`rpt`/`nsb`/`ro` | 1 | 布尔/开关位（当前全为 1） |
| `rz`/`tapl`/`flg` | 0 | 当前为 0（`flg` 可能对应风控标记） |
| `adl` | 6 | 计数/枚举 |
| `rc` | 3 | 计数/枚举 |
| `redt` | 20 | 可能为延迟/超时（秒？） |

> 语义未证：这些键名未在二进制字符串/文档中找到对应定义；**不猜**。本文件只固定“真实响应内容 + 可复现性”。

## 3. 与 pure_client 的关系

- pure_client 的 `/o` 响应只被 recorded 为 `body_length=316` + `body_sha256`（R209 A/B 批次成功记录里有 body_length/body_sha），**没有把 JSON 内容落盘**；也未解析这些开关。
- 下一步（工厂执行时）：在注册记录中**落盘 `/o` 响应 JSON**，与真机这 31 键做 diff：
  - 全同 → `/o` 策略快照与设备身份解耦；
  - 有差异（如 `flg`/`adl`/`rc`/`redt`）→ 这些位可能反映风控评分/状态，是“设备证明 vs 纯 PC”路线的高价值观测量。
- 该 diff 不消耗额外写入：复用工厂每次新身份注册的 `/o` 响应即可。

## 4. 证据

- blobs：`artifacts/r208_ios7plus_native_capture/blobs/000162_ssl_R.bin`、`000179_ssl_R.bin`（SHA 见该目录 `SHA256SUMS.txt`）
- 事件：`capture_02` 的 `/o` 请求 54 B（明文）与响应 316 B；R208 `CAPTURE_REPORT.md` §5.2
- 相关：`docs/R208_LINEAGE_MATRIX.md`（材料谱系）、`docs/R208_DEVICE_GROUND_TRUTH.md`

## 5. 离线补查：二进制里没有这些键的字面量（[RAW]）

对 `artifacts/unpack/DUApp.decrypted`（266,655,216 B）做子串扫描：

| 键 | 扫描结果 |
|---|---|
| `rcbg` / `rhri` / `rsmp` / `tapl` | **未找到** |
| `umc` / `redt` / `gpf` / `flg` / `ncw` / `rpk` | 仅有巧合子串，上下文非 JSON key，**不是字面量** |

→ 这些键要么由**通用字典解析**消费（键名不落字面量），要么被混淆/由服务端动态下发；**不能**从二进制字符串推断语义。语义保持未知，硬证据只有"原始字节 + 跨运行可复现"。

**正确用法**：把 `/o` 位图当作**黑盒行为签名**做跨运行 / 跨证明方式 diff（`compare_o_bitmap.py`），不要尝试逐键解释。
