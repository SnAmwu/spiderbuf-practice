# 小眼睛链路 9.54 侧补齐实现（参考 9.33.4）— 2026-11-14

> 依据：`projects/xiaohongshu_9_33_4/docs/EYE_CHAIN_9_33_4.md` 的业务语义 + 9.54 历史抓包的实测格式。
> 全部离线，不发请求；设备当前 9.54.2 / 9542802，静态基线 9540813。
> 自测：`python scripts/lead/eye_selftest.py` → **ALL_PASS（17/17）**。

## 0. 本次交付

| 文件 | 作用 |
|---|---|
| `pure/eye.py` | 业务层：T2 帧解析/组装、gzip(iOS 头)、homefeed tracking 提取、metrics rt=3 body、等长槽替换、自检 |
| `scripts/lead/eye_fill.py` | CLI：用一份已捕获的 9.54 T2 体为模板，按新 homefeed/账号值重建 T2（单帧/多帧批） |
| `scripts/lead/eye_selftest.py` | 17 项离线断言（帧/长度/残留/gzip/metrics 27 路径/等长门） |
| `artifacts/device_inject/t2_raw_sid*.bin` | 从 chainC 抓包解出的 9.54 原生 T2 原始体（1/8/10/17/24 帧等 64 份） |
| `artifacts/device_inject/homefeed_chainC.json` | chainC 的 homefeed 200 全量响应（10 条 item） |

## 1. 实现的链路语义（与 9.33.4 对照）

| 段 | 9.33.4 | 本次 9.54 实现 | 状态 |
|---|---|---|---|
| ① homefeed | `rec.rnote.com/api/sns/v6/homefeed?push_note_id=…` | 解析任意 9.54 homefeed 响应；`push_note_id` 仅构造层，未发线上 | 解析✅ / 线上注入❌（无抓包） |
| ② tracking | `data[0]` 硬门 + 三件套 | `extract_tracking()`：支持指定 note_id，不强制 index=0；返回 note/track/ubt/track_info/author + 长度 | ✅ |
| ③ metrics | rt=3 + `explore_feed&homefeed_recommend` | `build_metrics_body()`：27 叶子结构与 9.54 真机 rt=3 **逐路径/逐值一致** | ✅（组装） |
| ④ T2 | 11 帧 / 15,818B 固定模板 + 8 槽等长替换 | `build_t2_for_note()`：以 9.54 原生帧为模板做等长替换；单帧/10 帧批实测通过 | ✅（离线） |

## 2. 关键实测（本轮复算）

### 2.1 T2 帧格式

```
帧 = varint(L) + 5f4cf2bb + payload     # L = 4 + len(payload)
```

- 单帧样本：`t2_raw_sid59.bin`，1,596B / 1 帧（chainC 抓包解出）；
- 10 帧批：`t2_raw_sid63.bin`，14,723B / 10 帧；
- 8 帧批（含 256B track_info）：sid79，11,710B；
- 24 帧批：sid37，29,188B；
- iOS gzip 头实测：`1f8b0800000000000213`（XFL=2, OS=19），与 Python 默认 `…00ff` 不同，已按 iOS 头实现。

### 2.2 槽位（模板实测存在性）

| 槽 | 长度 | 单帧模板出现次数 | 说明 |
|---|---:|---:|---|
| note_id | 24 | 1 | 目标笔记 |
| track_id | 21 | 2 | 同一 feed 会话内多笔记相同 |
| ubtsecret | 98 | 1 | `pk_status_info` 内字段 |
| track_info | 172（或 256） | 1 | **必须支持 256B 变体**，否则等长门静默失败 |
| author_id | 24 | 1 | 作者 userid |
| did | 36 | 1 | UUID 形态 |
| did32 | 32 | 1 | 32 hex 形态（`be094314…`） |
| viewer user_id | 24 | 1 | metrics viewer |

### 2.3 自测结果（ALL_PASS 17/17）

- tracking：item0/item1 的 note/track/ubt/track_info/author 与抓包一致；
- 单帧重建：长度 1,596 不变、magic=1、**残留旧值 0**、gzip 头正确、可解压回原长；
- 10 帧批重建：长度 14,723 不变、magic=10、残留 0；
- metrics rt=3：与真机样本 **27 个叶子路径 + 值全部一致**；
- 等长门：新旧长度不等时显式抛错（修正 9.33.4「静默跳过」的坑）。

## 3. 用法

```bash
# 1) 离线重建单帧 T2（note A → note B）
python scripts/lead/eye_fill.py \
  --template artifacts/device_inject/t2_raw_sid59.bin \
  --old-homefeed artifacts/device_inject/homefeed_chainC.json --old-note 6add468b000000002a028a51 \
  --new-homefeed artifacts/device_inject/homefeed_chainC.json --new-note 6aeebdb20000000007038a59 \
  --old-account "did=F4B9EDB1-7DE7-4683-B16D-607747007197,did32=be0943146005d8b0c35ba44998690bbb,user_id=6af0e97c000000000e03b400" \
  --new-account "did=282CE53E-13B7-43BD-A3DC-C549648D3115,did32=be0943146005d8b0c35ba44998690bbb,user_id=6af0e97c000000000e03b400" \
  --out artifacts/device_inject/t2_filled_item1.bin \
  --metrics-out artifacts/device_inject/metrics_item1.json

# 2) 自测
python scripts/lead/eye_selftest.py
```

输出：`*.bin`（原始帧）、`*.bin.gz`（iOS gzip）、`*.report.json`（替换计数/自检/哈希）、`metrics_*.json`（rt=3 body）。

## 4. 仍然只能线上补的（不在本次离线范围）

| 缺口 | 原因 | 最小实验 |
|---|---|---|
| `push_note_id` 线上行为 | 9.54 全部抓包 0 条；本实现只做 query 构造 | 单次 `GET homefeed?push_note_id=<24hex>`，记录完整 `data[]` 与目标 index；首轮不加 `insert_note_type` |
| 「小眼睛」view_count 判官 | 现有 `view_count` 全 0 / `-1`；页面判官只读 likedCount | 作者号/创作者中心读观看量，T2 前/后各一次 |
| 9.54.2 的 metrics 与成功 homefeed tracking | 9.54.2 窗口 metrics 命中 0、homefeed 仅 63B 错误体 | 9.54.2 只读浏览一条笔记，抓 homefeed 200 + metrics + T2 |
| T2 是否真的计入浏览 | 只证明 HTTP `code=0 Success` | “发 T2 / 不发 T2” 两格对照，判官用 view_count |
| T2 protobuf 字段号/嵌套谱系 | 帧内是等长字节替换，未解码 schema | 单字段差分实验后再升级证据等级 |

## 5. 边界

- 本实现只做**业务组装**；homefeed/metrics 的签名必须用 9.54 自己的 `pure/signer.py`（9.33.4 的 `mini_sig/mini_s1/shield` 不同族，禁止混用）；T2 无签名，可跨版本复用帧格式。
- 所有“可执行候选”必须把 UA/build/帧内版本串统一到 9.54.2/9542802；9540813 的帧只作格式参考。
- 模板里的 `discovery-9.54`/`9540813` 常量不在 8 个替换槽内，若要用于 9.54.2 线上，需另做版本串重建（长度不同，不能等长替换）。
