# 9.33.4「首页推荐归因 · 小眼睛」全量规格 与 9.54 对齐（2026-11-15）

- 源项目：`projects/xiaohongshu_9_33_4/xhsProject_PY`（9.33.4 / 9334802，overseas rnote.com）
- 对齐目标：`projects/xiaohongshu_9_54/scripts/lead/expo_chain933.py`（9.54 / 9540813 线上可用档）
- 真机基准：`artifacts/totalcap_20261110/requests.json`（9.54 真机 homefeed/metrics 25–26 头）
- 说明：9.33.4 的**签名族**（mini_sig/mini_s1/mini_mua/shield）与 9.54 不同，不能复用；可对齐的是**业务语义、字段谱、请求形状、失败分层**。

---

## 1. 项目全量清单（19 个模块 + 6 个数据件）

| 文件 | 行数 | 角色 |
|---|---:|---|
| `xhs_request.py` | 294 | 请求构建：方法/编码/签名材料顺序/头集/公参/UA/重试 |
| `eye_service.py` | 259 | 三段业务：homefeed / metrics_report / T2 collect + `validate_device_data` |
| `run_note.py` | 445 | 编排：device 加载校验、tracking 提取、stage 失败分层、metrics/T2 循环 |
| `device_generator.py` | 753 | 设备注册六步（与 9.54 device_golden_chain 语义对应） |
| `device_fp.py` | 772 | 设备画像/指纹字段 |
| `mini_mua.py` / `mini_sig.py` / `mini_s1.py` / `shield.py` | 293/168/121/288 | 9.33.4 签名族（**9.54 禁用**） |
| `http_client.py` / `models.py` / `errors.py` / `defaults.py` / `database_disabled.py` | 131/117/11/10/54 | HTTP/模型/错误 |
| `demo.py` / `remote_api.py` / `enrich_accounts.py` / `upload_batch.py` | 198/279/273/152 | 批量入口/远程签名服务/账号补全/上传 |
| `数据.json` / `数据_补全.json` / `data_ctrySG.txt` / `expired_accounts.jsonl` | — | 账号与设备资产（含真实会话材料，敏感） |
| `key_tables.bin` | — | shield 表 |

---

## 2. 请求层规格（`xhs_request.py`）

### 2.1 方法/编码

| 方法 | 签名材料 | 实际请求 |
|---|---|---|
| `GET` | `sign_params = path.query + "&" + encode_sorted(body)` | URL 追加同名 query |
| `POST` | `sign_body = raw_body` 或 `encode_sorted(body)`（form） | `Content-Type: application/x-www-form-urlencoded` |
| `POSTJSON` | `sign_body = compact_sorted(json)` | `Content-Type: application/json; charset=utf-8` |
| `PUT/POST` 变体 | 同上 | — |

> `encode_sorted`：key 排序 + `quote_plus`；`_compact_sorted`：键排序、紧凑 JSON。

### 2.2 头集（`_build_headers`，顺序即代码顺序）

```
Host, Connection: Keep-Alive, Referer: https://app.xhs.cn/, User-Agent, Accept: */*,
Accept-Encoding: gzip;q=1.0,compress;q=0.5,
Accept-Language: en-US;q=1, zh-Hans-US;q=0.9, vi-US;q=0.8, ms-US;q=0.7,
Mode: gslb, X-Net-Core: crn, X-raw-ptr: 0, X-B3-TraceId(16hex),
x-xray-traceid(32hex), x-re-post(uuid4), xy-platform-info, xy-common-params,
xy-direction, xy-scene, shield, x-legacy-did, x-legacy-fid,
x-legacy-sid, x-legacy-smid, Authorization: session.<sid>,
[x-mini-mua, x-mini-sig, x-mini-nsig, x-mini-s1, x-mini-gid],
[Content-Type]
```
- `xy-direction` 默认 `100`；`xy-scene` 默认 `point=0&fs=0`。
- `x-launch-id` 若由调用方设置，会进公参 `launch_id`。

### 2.3 公共参数 `xy-common-params`（排序后）

`SUE=1, app_id=ECFAAF02, auto_trans, build, channel=AppStore, data_ctry, deviceId, device_level=1, device_model=phone, did, dlang=zh, fid, gid, holder_ctry, identifier_flag=0, is_mac, lang=zh-Hans, launch_id, mlanguage=zh_cn, nqe_score=82, overseas_channel, platform=iOS, project_id=ECFAAF, teenager, t, tz, uis, version, bundle`
可选：`sid=session.<sid>`、`x_trace_page_current=<page_current>`、`active_ctry`、`device_fingerprint`、`id_token`。

### 2.4 UA

```
discover/{version} ({model_name}; iOS {ios_version}; Scale/{scale}) Resolution/{w}*{h} Version/{version} Build/{build} Device/(Apple Inc.;{device_model}) NetType/WiFi
```

### 2.5 重试

`MAX_RETRY=5`，每次失败 sleep 1s（含网络层）。

---

## 3. 三段业务规格（`eye_service.py`）

### 3.1 homefeed（①）

| 项 | 规格 |
|---|---|
| Host/Path | `https://rec.rnote.com` + `/api/sns/v6/homefeed` |
| Method | `GET`（query 由 `_HOMEFEED_QUERY_TEMPLATE` 解析后排序编码） |
| 关键 query | `num=20, oid=homefeed_recommend, personalization=1, push_note_id=<note>, refresh_type=1, trace_id=7B352435-833B-4F2B-BE8C-17E34D4EDB22`（固定）, `last_card_position=4`, `unread_begin_note_id/unread_end_note_id/unread_note_count=6`, `use_jpeg=1, user_action=0`, `known_signal=<大 JSON>` |
| page_current | `homefeed`（→ `xy-common-params.x_trace_page_current=homefeed`） |
| 成功判据 | HTTP 200（不看 body code） |
| 解析 | 硬门：`data[0].id == note`；取 `track_id_mix_rank`、`pk_status_info.ubtsecret`、`track_info`、`user.userid`；`-100` → AccountOffline |

### 3.2 metrics_report（②）

| 项 | 规格 |
|---|---|
| Host/Path | `https://edith.rnote.com` + `/api/sns/v1/note/metrics_report` |
| Method | `POSTJSON` |
| body（27 叶） | `report_type=3`、`note_type=1`、`note_id`、`author.user_id`（homefeed 来）、`viewer.user_id`（账号 user_id）、`trace.source="explore_feed&homefeed_recommend"`、**`trace.request_id="060b8628-b611-47b9-b402-1b9c16b6a0d6"`（固定）**、`trace.homefeed_track_id=""`、`note.stay_seconds=0`、`interaction` 全 0、`share.encouragement=2`、`video` 全 0、`live` 空 |
| page_current | `note_detail` |
| 成功判据 | HTTP 200（**不看** body code/success） |

### 3.3 T2 collect（③）

| 项 | 规格 |
|---|---|
| URL | `https://t2.rnote.com/api/v2/collect` |
| Method/Body | `POST`，`gzip.compresslevel=6, mtime=0`；解压后 **15,818B 固定模板**（多帧） |
| 8 个等长槽 | `note_id`(24) `track_id`(21) `ubtsecret`(98) `authorid`(24) `userid`(24) `user_token`(32) `did`(36) `track_info`(172) |
| 替换规则 | **仅当 `len(old)==len(new)` 才替换，否则静默跳过** |
| 头 | `Connection, Content-Encoding: gzip, Host: t2.rnote.com, User-Agent(9.33.4), Accept-Language: zh-CN,zh-Hans;q=0.9, Accept: */*, Content-Type: application/octet-stream, charset: utf-8, X-Ext-XHS-TrackerType: 5` |
| 成功判据 | **无**（拿到响应即算完成） |

---

## 4. 编排层（`run_note.py`）

- `validate_device_data` 必需 8 项：`did, hmac, sid, user_id, fingerprint.gid, fingerprint.mua_s, fingerprint.mua_u, fingerprint.user_token`。
- `_collect_fields`：`note_id/track_id/ubtsecret/authorid` 来自 homefeed；`userid = device.user_id`；`user_token = fingerprint.user_token`；`did = device.did`；**逐字段字节长度必须等于模板槽长**，不等 → `stage=tracking` 停（不发 metrics/T2）。
- `_run_device` 失败分层：`offline`（homefeed -100）→ `homefeed` → `tracking` → `metrics` → `t2` → `full`。
- `metrics_per_device` 1..10，每轮**重新取 tracking**（不复用）。
- `collect_retries` 默认 3；`delay` 默认 1s；`concurrency` 默认 1。
- proxy：`host:port` 或 `user:pass@host:port`，统一 `socks5h://`。

---

## 5. 9.33.4 ↔ 9.54 的映射（哪些能抄、哪些不能）

| 维度 | 9.33.4 | 9.54（本项目） | 处理 |
|---|---|---|---|
| 签名族 | mini_sig/mini_s1/mini_mua/shield | lane16/s1_local/mua/shield 218 | **不可复用**，按各自实现 |
| UA/build | 9.33.4/9334802 | 9.54/9540813（线上可用档） | 跟随账号设备档 |
| 域名 | rnote.com | xiaohongshu.com | 按 9.54 |
| homefeed 归因 | `push_note_id` + 固定 `trace_id` | 同语义 | **可抄** |
| metrics | rt=3 + 固定 request_id + source | 同语义 | **可抄**（request_id 已有 fixed 档） |
| T2 | 8 槽 + `X-Ext-XHS-TrackerType: 5` + gzip6 | 9 槽（多 did32） | 槽位以 9.54 帧为准；头/算法可抄 |
| T2 trace 配对 | 模板天然配对（同一固定 trace_id） | 模板来自旧会话 → **必须替换 f11.f108** | **本轮修复** |
| 头集 | 含 Authorization/x-legacy-sid/smid/x-re-post | **真机 9.54 不发**这些 | 按真机，不抄 |
| 公参 page_current | homefeed/note_detail | 真机 9.54 无该键 | 按真机，不抄 |

---

## 6. 三方对齐表（9.33.4 规格 / 9.54 真机 / 我们的 chain933）

| 项 | 9.33.4 | 9.54 真机实测 | chain933 对齐前 | 本轮处理 |
|---|---|---|---|---|
| homefeed Referer | 有 | **有** `https://app.xhs.cn/` | **缺** | ✅ 运行时补 |
| homefeed 5 个 x-mini | 有 | 有 | 有（prep） | — |
| homefeed shield | 有 | 有（218） | 有（prep） | — |
| metrics x-mini | 5 个 | **4 个（无 s1）** | 5 个（含 s1） | ✅ 删除 s1 |
| metrics Content-Type | `application/json; charset=utf-8` | **`application/json`** | 带 charset | ✅ 改 |
| metrics request_id | 固定 UUID | 随机 UUID | 支持 fixed/random | ✅ 已有 |
| T2 槽 | 8 | 9（含 did32） | 9 | — |
| **T2 trace_id(f108)** | 模板自带配对 | 帧内=本次 homefeed trace | **未替换（旧会话值）** | ✅ `--traceid match` |
| **T2 时间戳** | 不替换（模板旧） | 帧内为当时时间 | **11-10 旧值** | ✅ `--refresh-ts` 刷新 f1007/f7 |
| T2 头 `X-Ext-XHS-TrackerType: 5` | 有 | 真机 T2 无签、头少 | 有 | — |
| T2 判定 | 无 | 无 | 无（只记 transport） | — |
| 失败分层 | 5 段 | — | problems 列表 | 对齐中 |

---

## 7. 本轮代码变更（`expo_chain933.py` + `pure/t2fix.py`）

1. **homefeed 补 `Referer`**（真机与 9.33.4 都有）。
2. **metrics 去 `x-mini-s1`、`Content-Type` 改 `application/json`**（对齐真机 4 头）。
3. **T2 `f11.f108` 替换为本次 homefeed 的 trace_id**（`--traceid match`，默认开）。
4. **T2 时间刷新**（`pure/t2fix.py`）：`f1007`(epoch ms)、`f7.f11`(µs)、`f7.f33`(ms) 改为当前，帧长不变（实测 1,596B→1,596B）。
5. 保留 `--reqid fixed|random`、`--t2-mode single|multi`，便于单变量矩阵。

---

## 8. 仍未知 / 需后台判官的项

1. **T2 是否真的驱动小眼睛**：T2 无业务回执，只能靠作者后台读数。
2. **账号信任**：9.33.4 用的是**真实账号材料**（`数据_补全.json`），我们是合成设备新号；若服务端按账号质量过滤浏览，协议再对也不计。
3. **rt=1 曝光是否必需**：9.33.4 不发 rt=1；9.54 真机一次浏览发 rt1→rt3→rt2。
4. **多帧批内容**：当前多帧批用 chainC 的他人笔记；更保真是用本次 homefeed 的 10 条 item 逐帧填槽。

> 判官口径不变：作者后台（创作者中心）的「观看/曝光」读数，不由 HTTP 200 代替。
