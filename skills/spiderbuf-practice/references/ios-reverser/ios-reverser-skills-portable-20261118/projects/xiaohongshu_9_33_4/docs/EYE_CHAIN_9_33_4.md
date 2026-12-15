# 发现页归因 / 首页推荐「小眼睛」链路梳理（9.33.4 / overseas rnote）

> 对象：`projects/xiaohongshu_9_33_4/xhsProject_PY`（Go 包 `xxx` 的纯 Python 移植）
> 版本锚点：**9.33.4 / Build 9334802**，渠道 **overseas（rnote.com）**；Bundle `com.xingin.discover`
> 本文只做静态梳理，**未执行任何真实请求**；所有"成功/失败"描述都是代码语义，不等于线上已验收。

---

## 0. 一句话结论

这条「小眼睛」链路是**按账号执行的四段式归因**：

```text
设备/账号材料
  → ① GET rec.rnote.com/api/sns/v6/homefeed?push_note_id=<note_id>   （把目标笔记推进首页推荐，且要求它排 data[0]）
  → ② 从 homefeed data[0] 取归因字段：track_id_mix_rank / pk_status_info.ubtsecret / track_info / user.userid
  → ③ POSTJSON edith.rnote.com/api/sns/v1/note/metrics_report       （report_type=3，source=explore_feed&homefeed_recommend）
  → ④ POST t2.rnote.com/api/v2/collect                              （把 ③ 之前的 homefeed 归因字段塞进固定 gzip 模板）
```

- **"归因"的载体不是 metrics 响应，而是 ① 的 homefeed 跟踪字段**；③ 只上报浏览指标，④ 才携带 `track_id/ubtsecret/track_info` 完成 T2 归因。
- 代码**没有回读公开"小眼睛"计数**；它只能证明 homefeed 命中第一条、metrics 返回 HTTP 200、T2 收到响应。是否真的让公开浏览数变化，必须另做服务端/页面回读验收（见 §8）。
- 这条链路是 9.33.4 海外 `rnote.com` 的语义；**签名/盾与当前 9.54 项目不同族，不能直接移植**（见 §6）。

---

## 1. 端到端时序（每台设备）

```text
run_note._run_device(index, device, note_id, proxy, full_flow, metrics_per_device, collect_retries)
│
├─ device_json = json.dumps(device, ensure_ascii=False, separators=(",", ":"))
│
├─ [每次 metrics 循环]
│   ├─ ① eye_service.test_homefeed(note_id, device_json, proxy)
│   │     └─ XhsAppRequest
│   │          .set_device_json(device_json)
│   │          .set_base_url("https://rec.rnote.com")
│   │          .set_path("/api/sns/v6/homefeed")
│   │          .set_method("GET")
│   │          .set_body(_homefeed_body(note_id))
│   │          .set_page_current("homefeed")
│   │          .set_proxy("socks5h://"+proxy)
│   │          .do()                       # 5 次重试，每次间隔 1s
│   │
│   ├─ ② run_note.extract_homefeed_tracking(response_body, note_id)
│   │     ├─ code == -100                     → AccountOfflineError（offline）
│   │     ├─ data[0].id != note_id             → NoteRunError（homefeed）
│   │     ├─ data[0].user.userid               → author_id
│   │     ├─ data[0].track_id_mix_rank         → track_id
│   │     ├─ data[0].pk_status_info.ubtsecret  → ubtsecret（pk_status_info 可能是 JSON 字符串）
│   │     └─ data[0].track_info                → track_info（str 原样；object → compact JSON）
│   │
│   ├─ ③ run_note._collect_fields(device, tracking)
│   │     └─ 校验 8 个字段的 UTF-8 字节长度必须与 T2 模板占位符完全一致，否则 stage=tracking 停止
│   │
│   ├─ ④ eye_service.test_metrics_report(note_id, author_id, device_json, proxy)
│   │     └─ POSTJSON https://edith.rnote.com/api/sns/v1/note/metrics_report
│   │           body.report_type=3；trace.source="explore_feed&homefeed_recommend"
│   │           仅 HTTP 200 判成功；不检查响应 JSON 的 code/success
│   │
│   └─ ⑤ eye_service.metrics_report_collect(None, collect_fields, "socks5h://"+proxy)
│         └─ POST https://t2.rnote.com/api/v2/collect
│               gzip(固定 15,818B 模板，8 个等长字段替换)
│               不检查 HTTP 状态、不检查响应体；拿到任意响应即算 collect 完成
│
└─ 重复 metrics_per_device 次（1..10）；每次重新 ①→⑤，不是复用同一 tracking。
```

`run_note.py:191-303` 是编排真源；`eye_service.py:127-251` 是三条业务请求的真源。

---

## 2. 三个业务端点的精确参数

### 2.1 homefeed（发现页/首页推荐）

| 项 | 值 |
|---|---|
| Host / path | `https://rec.rnote.com` + `/api/sns/v6/homefeed` |
| Method | `GET`（`XhsAppRequest` 会把 body dict 排序、`quote_plus` 后拼进 URL/签名 params） |
| 关键 query | `push_note_id=<note_id>`、`oid=homefeed_recommend`、`num=20`、`personalization=1`、`refresh_type=1`、`trace_id=7B352435-833B-4F2B-BE8C-17E34D4EDB22`（固定） |
| 静态模板 | `eye_service._HOMEFEED_QUERY_TEMPLATE`（含 `known_signal`：device_model `iPhone 7`、固定 session_id、reg_time 等） |
| 页面标记 | `set_page_current("homefeed")` → `xy-common-params.x_trace_page_current=homefeed` |
| 成功判据（代码） | HTTP 200；响应 JSON `data[0].id == note_id`；能取到 3 个 tracking 字段 |
| 代码 | `eye_service.py:18-26,118-150`；`run_note.py:73-113` |

注意：`push_note_id` 是**把目标笔记推进推荐流**的杠杆；`data[0]` 检查是硬门——不是第一条就整台设备失败（stage=homefeed），不会继续 metrics/T2。

### 2.2 metrics_report（浏览指标上报）

| 项 | 值 |
|---|---|
| Host / path | `https://edith.rnote.com` + `/api/sns/v1/note/metrics_report` |
| Method | `POSTJSON`（`_compact_sorted` 生成紧凑、按 key 排序的 JSON） |
| `report_type` | **3**（这是"小眼睛"链路的关键值；9.54 真机常规 metrics 是 1，见 §6） |
| `trace.source` | `explore_feed&homefeed_recommend`（固定） |
| `trace.request_id` | `060b8628-b611-47b9-b402-1b9c16b6a0d6`（**固定 UUID，不随机**） |
| `note_id` / `author.user_id` | 目标笔记 / homefeed `data[0].user.userid` |
| `viewer.user_id` | `device.user_id`（账号） |
| 其余 | `note.stay_seconds=0`、`interaction.*=0`、`video.*=0`、`share.encouragement=2`、`note_type=1` |
| 成功判据（代码） | HTTP 200（`response.code`）；**不检查**响应 JSON 的 `code/success`；成功后 `_success_count += 1` |
| 代码 | `eye_service.py:153-221`；`tests/test_eye_service.py:118-179` 逐字段断言 |

### 2.3 T2 collect（归因采集）

| 项 | 值 |
|---|---|
| URL | `https://t2.rnote.com/api/v2/collect` |
| Method / body | `POST`，`Content-Type: application/octet-stream`，`Content-Encoding: gzip`；body = gzip(level=6, mtime=0) |
| 模板 | `_BASE_PAYLOAD`：解压后 **15,818 B**，sha256 `3ffba128c7083129f00acd35a83497c559fc88dba7f536e4d7abfe04a95f3b8c`（测试断言） |
| 替换字段 | `note_id`(24B)、`track_id`(21B)、`ubtsecret`(98B)、`authorid`(24B)、`userid`(24B)、`user_token`(32B)、`did`(36B)、`track_info`(172B) |
| 替换规则 | 只有 `len(placeholder) == len(new)` 才替换；否则**静默跳过** |
| 固定头 | `Host: t2.rnote.com`、UA `discover/9.33.4 (iPhone; iOS 15.8.7; Scale/2.00) ... iPhone9,1`、`X-Ext-XHS-TrackerType: 5`、`charset: utf-8`、`Accept-Encoding: gzip, deflate, br` |
| 成功判据（代码） | **无**；`requests.post` 只要拿到响应就返回文本；503/非 JSON 也算完成 |
| 代码 | `eye_service.py:28-53,224-251`；`run_note.py:20-23,164-188`；`tests/test_eye_service.py:182-243` |

**T2 的归因字段来自 ① 的 homefeed 响应，不是 ③ 的 metrics 响应**——README 与代码注释都明确这一点（`README.md:84-112`）。

### 2.4 批量入口 `demo.py` 与 `run_note.py` 的差异（重要）

`demo.py` 是另一个"放量"入口，和 `run_note` 不是同一个判官：

| 项 | `run_note.py`（本轮分析主线） | `demo.py` |
|---|---|---|
| 设备源 | `--devices`（默认 `数据_补全.json`，JSON 数组/JSONL） | 直接读 `data_ctrySG.txt`，每行 `序号----号码----短信URL----{JSON}`，取 `parts[3]` |
| 单号动作 | homefeed → **校验 data[0]** → tracking 长度 → metrics → T2 | homefeed（**不校验 data[0]**）→ metrics；**不调用 T2** |
| 并发 | `--concurrency`，默认 1 | 固定 **100 线程** |
| 目标 | `--limit N` 台设备 | 全局 **TARGET=10000** 次 metrics 成功 |
| 过期处理 | stage=offline/homefeed 返回失败 | 匹配 `-1/-100` 写 `expired_accounts.jsonl`；`300011/账号异常` 换号 |
| 硬编码 | 无（除模板） | note_id、author_id、代理均硬编码在源码里（值不在此复述） |

结论：`demo.py` 的"成功"只等于 **homefeed HTTP 200 + metrics HTTP 200**，它既不保证目标笔记在推荐第一条，也不发 T2，因此**不能当作归因/小眼睛已完成的证据**；`run_note --full-flow` 才是完整四段式。`demo.py` 含真实代理凭据与批量参数，属敏感源码，不要直接执行或外传。

---

## 3. 编排层的硬性约束与失败分层

`run_note.run_note_batch` / `_run_device` 的失败 stage：

| stage | 触发 | 是否已发 metrics | 是否已发 T2 |
|---|---|---|---|
| `offline` | homefeed 响应 `code == -100` | 否 | 否 |
| `homefeed` | homefeed 非 200、JSON 错、`data[0].id != note_id`、tracking 字段缺失 | 否 | 否 |
| `tracking` | 8 个字段任一字节长度不等于模板长度 | 否 | 否 |
| `metrics` | metrics 非 200 / 异常 | 否 | 否 |
| `t2` | T2 连续 `collect_retries` 次异常 | 是 | 否（全部失败） |
| `full` / `homefeed` | 成功 | 视模式 | 视模式 |

其它约束（`run_note.py:306-357`）：

- `note_id` 必须 `^[0-9a-fA-F]{24}$`；
- `metrics_per_device` 1..10；`collect_retries > 0`；`delay >= 0`；`concurrency > 0`；
- proxy 必填，接受 `host:port` 或 `user:pass@host:port`，统一转 `socks5h://`；
- 设备文件接受 JSON 数组或 JSONL；每行必须通过 `eye_service.validate_device_data`（`did/hmac/sid/user_id/fingerprint.gid/mua_s/mua_u/user_token` 非空）；
- 默认只做 homefeed 检查；`--full-flow` 才发 metrics/T2。

---

## 4. 请求构建与签名链（9.33.4）

`XhsAppRequest._build_headers`（`xhs_request.py:237-257`）的顺序：

```text
xy_platform_info = platform=iOS&version=9.33.4&build=9334802&deviceId=<did>&bundle=com.xingin.discover
xy_common_params = 30+ 字段（SUE/app_id/build/channel/data_ctry/deviceId/device_level=1/did/fid/gid/
                   holder_ctry/lang/launch_id/nqe_score=82/sid/t/tz/uis/version/bundle/id_token...）
mini_mua  = MiniMuaEngine(u=mua_u,gid,mua_s,version,build).generate_mua()
mini_sig/nsig = MiniSig().sign_request(method, path, mua, params, body)
s1        = encrypt_s1(method, path, params, body, mua, timestamp=now, call_num=1)
shield    = ShileId(build,"iOS").get_sign(path, params, common, platform, body,
                                          hmac, device_id, xy_direction, xy_scene)
headers   = Host/Connection/Referer/UA/Accept/Accept-Encoding/Accept-Language/Mode/X-Net-Core/
            X-raw-ptr/X-B3-TraceId/x-xray-traceid/x-re-post/xy-platform-info/xy-common-params/
            xy-direction/xy-scene/shield/x-legacy-did/x-legacy-fid/x-legacy-sid/x-legacy-smid
            [+Authorization: session.<sid>]
            [+x-mini-mua/sig/nsig/s1/gid]
            [+Content-Type]
```

### 4.1 mini-mua（`mini_mua.py`）

- 纯 Python X25519（Montgomery ladder），服务端公钥固定：
  `c9b68adc9a607bd108c7b7bba0dd6b5a9eba716fb6027b52c861b838cae63637`；
  共享密钥 `[:16]` = AES key，`[16:]` = IV。
- 指纹 JSON：`x0/x1/x2/x10/x11/x13/x20/x21/x4/x50/x6/x7/x8/x81/x87/x88/x89/x9/x97/x98/x99...`
  （`x4=1764938739405`、`x7=15.8.4` 固定；`x97` 由 `generate_x97()` 生成，`x99=crc32(x97)`）。
- Go 兼容 JSON：键排序、`&<>` → `\u0026\u003c\u003e`、浮点科学计数阈值。
- `zlib.compress(level=9)` 后把 `78 da` 改成 `78 9c`，AES-CBC/PKCS7，urlsafe_b64 无 padding。
- header：`a=ECFAAF02,c,i=2,k=公钥hex,m=ms,n=nonce,o=b64url(HMAC(tokenKey,n+signature)[:16]),p=i,s=mua_s,u=mua_u,v=2.2.13`；
  token = `b64url(header) + "." + signature + "."`。

### 4.2 mini-sig（`mini_sig.py`）

- `KEY1 = 029e212aad7ba2892807b2ef9d878ecf5303aeabee4da2664ef8a05a0a48c60f`
  ——**与 9.54 项目的 ROOT_KEY 完全相同**（跨版本锚点）。
- `generate_nsig(raw)`：4 个 4×4 GF(2^8) 矩阵（poly `0x1B`）+ 8 层变换；输出 `mask(16B) + raw[16:32]`。
- `get_sig`：`sha256("{method}\n{path}\n{params}\n{key}\n{mua}")` → `generate_nsig(...).hex()`。
- `get_nsig`：
  ```
  day   = time_ms // 1000 // 86400
  key2  = HMAC_SHA256(KEY1, "EPOC" + LE32(day))
  h_nonc= HMAC_SHA256(key2, "NONC" + nonce)
  text  = "{method}\n{path}\n{params}\n{key}\n{mua}\n{time_ms}\n{nonce}\nS2"
  nsig  = generate_nsig(HMAC_SHA256(h_nonc, text)).hex()
  ```
- `sign_request`：POST → `params=""`、`key=sha256(body).hexdigest()`；GET → `params=url_params`、`key=sha256("").hexdigest()`。

> 与 9.54 的差异：9.54 的 P1 同样是 `method\npath\nquery\nsha256(body)\nmua`，但 lane 是 **16×129 GF(2) 仿射**、nsig 前像是 **HMAC(nk,P1)**（没有 m/nonce/S2 尾）；不能把本项目的 `generate_nsig` 当作 9.54 的 lane16。

### 4.3 mini-s1（`mini_s1.py`）

- 输入：`sha256("{method}\n{path}\n{query}\n{bodyhash}\n{mua}" + LE32(call_num))`。
- VMP 变换：8 个 big-endian uint32 按 `WR` 重排；4 个 8B 块各用 `_key_type0..3` 生成 key，按 `DO_SWAP`/`NIBBLE_SUB` 做 nibble 替换与异或。
- 44B 明文 = `timestamp LE32 + field2(4B) + 00 00 + transformed(32B) + BKO_TAIL(2B)`。
- AES-128-CBC，key `b"xiaohongshu20247"`，IV `6e2052fb01f05fd238ad54534bd00831`，PKCS7。
- 62B raw = `00 + call_bytes(LE32) + 01 + ciphertext(48B) + crc1(BE32, zlib.crc32(plain)) + crc2(BE32, zlib.crc32(01+cipher+ crc1))`，标准 base64。

### 4.4 shield（`shield.py`）

- `key_tables.bin`（zlib）→ `EK0_TABLES`（16×256B）+ `G_FUNCS`（10 组，每组 base + 4×256 个 uint32）。
- `custom_md5`：标准 MD5 结构，`S_DET/G_DET/T_DET` 变体，且在轮 39/43 与 40–42 交换寄存器。
- `expand_key(device_id[:16])`：用 EK0/G_FUNCS 生成 176B 等价 AES-256 key schedule（`lru_cache`）。
- `derive_hmac_key(base64decode(hmac), device_id)`：AES-CBC 解密（前一块做 IV 链）→ 明文 `[16:80]` 作为 `hmac_key`。
- `signed_data = path + params + xy_common_params + xy_direction + xy_platform_info + xy_scene + body`；
  `body = custom_hmac_md5(hmac_key, signed_data)`。
- payload = `BE32(counter=2) + appid(ECFAAF02) + BE32(counter) + BE32(len(build)) + BE32(len(did)) + BE32(len(body)) + build + did + body`；
  RC4 key `b"std::abort();"`；返回 `"XY" + b64(16B header + rc4(payload))`。
- `hmac` 为空时走匿名分支：`body = 15×00 + 0x0b`、`counter=1`。

---

## 5. 支撑链：设备注册与账号数据

### 5.1 六步注册（`device_generator.DeviceRegistrar._register_local_ios_device`）

| 步 | 方法 / 端点 | 关键入参/出参 |
|---|---|---|
| 0 | `generate_credential()` → `GET edith/api/sns/v1/system/device_type` | 头：`xy-platform-info` 用 version **8.88/build 8880226**、`mode: rawIp`；读响应头 **`Xy-Ter-Str` = hmac**；did=UUIDv4 |
| 1 | `update_device()` → `POST /api/sns/v1/system_service/update_device` | raw body `idfa=000...&idfv=<idfv>` |
| 2 | `onboarding_ug_info()` → `POST /api/sns/v1/onboarding/uginfo` | `{"source":0}` |
| 3 | `register_ios_device()` → `POST as.rnote.com/api/v1/register/ios` | body `{a:ECFAAF02, d:AES(register_fp), e:{device_id:did}, k:ECDH pub, p:i, s:mua_s, v:2.2.13, vd:REGISTER_VD}`；响应 `data.g` = **gid** |
| 4 | `generate_session()` → `POST edith/api/sns/v1/user/activate` | `{after_register:0,idfa:zero,idfv,install_first_open:1,source:0}`；响应 `data.session/userid/user_token/did_cur_value` |
| 5 | `request_ios_profile()` → `POST as.rnote.com/api/v1/profile/ios` | `{..., e:{device_id,sid,uid}, g:gid}`；响应 `data.u` = **mua_u** |
| 6 | `device_params_info()` → `POST /api/sns/v1/system_service/device_params_info` | `device_info_history`（idfv/gid+d/device_id/ip/idfa/user_id）+ `did_cur_*`；上传计数 1 |

`encrypt_device_info_d`（`device_generator.py:132-149`）：`zlib(level=9) → 78da 改 789c → AES-CBC/PKCS7 → urlsafe_b64 去 padding`。`REGISTER_VD`/`PROFILE_VD` 是固定常量（代码内）。

### 5.2 指纹（`device_fp.py`）

- 12 种 iPhone（iPhone15,4 ~ iPhone18,3），iOS 17.x/18.x/26.x 组合；`build_to_kernel(ios_build, chip_suffix)` 生成 Darwin 版本/内核串。
- `register_json`：x10~x85（硬件、系统、网络、屏幕等约 30+ 字段）。
- `profile_json`：x0~x99（100+ 字段，含网络/IPv6、电池、亮度、音量、函数地址、系统文件、dylib 样本等）；`DEFAULT_X105` 是固定 base64 大 blob，`DEFAULT_X114` 为空。
- 这些是 9.33.4 的画像字段；9.54 的 env 字段集不同（见 9.54 的 `pure/env_templates` 与真机 totalcap）。

### 5.3 账号数据与补全

- `数据.json`：**1001 行 JSONL** 原始账号；全部 `channels=overseas`、`data_ctry=AE`、holder 以 US/CA 为主。
- `数据_补全.json`：**450 条**完整 device_info（449 条 `data_ctry=AE` + 1 条 CN；holder 全 US）。
- `expired_accounts.jsonl`：6 行。
- `data_ctrySG.txt`：账号/取码源文件（含手机号与 SMS API token，敏感）。
- `enrich_accounts.py`：远程 `/device/register` 拿完整设备字段 → 保留 `idfv/did/hmac/gid/mua_s/mua_u/xy_did/hardware`，用账号覆盖 `sid/user_id/data_ctry/holder_ctry/fingerprint.id_token/user_token`；原子写盘 + 断点续跑 + 源文件保护。

### 5.4 远程签名服务（`remote_api.py`）

- Base：`https://xhsserver.xhsapp.app`
- `POST /xhsserver/api/app/xhs/device/register` `{channels,proxy}` → 完整设备字段（严格校验 30+ 字段）
- `POST /xhsserver/api/app/xhs/sign/ios` `{device_info,path,method,query,body,xy_common_params,xy_platform_info,xy_direction,xy_scene,version,build}` → 5 个签名头
- 非 200 / `code != 0` / `success != true` 一律抛错；响应可能回显设备/账号凭据（代码注释明确）。
- **这是集中式第三方服务，会把完整 device_info（含 session/token）发出去**；只应在信任该服务时使用。

---

## 6. 与 9.54 项目对照（可复用 vs 禁止混用）

| 维度 | 本导入项目（9.33.4 / rnote） | `projects/xiaohongshu_9_54`（9.54 / xiaohongshu） | 结论 |
|---|---|---|---|
| 请求 P1 | `method\npath\nparams\nbodyhash\nmua` | 同形（`method\npath\nquery\nsha256(body)\nmua`） | P1 结构可借鉴 |
| sig lane | 4×4 GF(2^8) 矩阵 + 8 层（`generate_nsig`） | 16×129 GF(2) 仿射 lane16 | **不同，禁止混用** |
| nsig 前像 | `HMAC(KEY1,EPOC(day)) → HMAC(·,NONC(nonce)) → HMAC(·, P1+m+nonce+S2)` | `S5=HMAC(nk,P1)`（无 m/nonce/S2 尾） | **不同** |
| KEY1 | `029e212a…` | `ROOT_KEY=029e212a…` | 相同（唯一稳定锚点） |
| mua | X25519 + 固定服务端公钥 + AES，v2.2.13 | token96+engine64 + mua v2.2.42 | **不同** |
| s1 | 固定 AES key `xiaohongshu20247` + VMP + 双 CRC | XVM 本地全模拟（`pure/s1_local`） | **不同** |
| shield | 自定义 MD5 + RC4 `std::abort();`，变长 `XY+b64` | 218 固定，PT160 + x5=H(engine64,D) | **不同** |
| 注册 | 6 步：device_type→update→uginfo→register/ios→activate→profile/ios→device_params | as.rnote/as.xiaohongshu 链 + 406 Xy-Ter-Str/engine64/218 shield | 语义可参考，算法不可复用 |
| 业务写 | 本支线是 homefeed/metrics/T2（小眼睛） | like/follow（无 T2） | 互补 |
| metrics | `report_type=3`、`source=explore_feed&homefeed_recommend`、固定 request_id | 真机常规 `report_type=1`、`source=""`、随机 request_id | **字段语义不同** |
| homefeed | 带 `push_note_id`，要求 data[0] 命中 | 常规推荐，无 push_note_id | 本项目的特有杠杆 |
| T2 | `t2.rnote.com/api/v2/collect` + 固定 gzip 模板 | 9.54 未见该链路 | 需在 9.54 上重新取证 |
| host | `rnote.com` | `xiaohongshu.com`（也见过 as.xiaohongshu.com） | 域名/渠道不同 |

**结论**：把本项目当作「小眼睛业务链路的协议语义参考 + 9.33.4 海外实现样本」，不要把它当作 9.54 的签名库；9.54 的签名头/盾/引擎必须继续使用 `projects/xiaohongshu_9_54/pure/` 与真机 totalcap 结论。

---

## 7. 代码里的“脆弱点/未验证点”（按重要性）

1. **T2 固定模板 + 等长替换**：`track_info` 必须 172B、`ubtsecret` 98B、`track_id` 21B；服务端 tracking 格式一变，`run_note` 在 `tracking` 阶段直接停，metrics/T2 都不会发。直接调 `metrics_report_collect` 更危险：长度不等时**静默跳过**，可能把模板里的旧值发出去。
2. **T2 不判状态**：`metrics_report_collect` 不检查 HTTP/JSON；`t2_responses` 只表示"收到响应"（README 自述）。503 也算完成。
3. **metrics 不判业务 code**：只看 HTTP 200；响应 `{"code":-xxx}` 仍计成功。
4. **静态 `known_signal`**：`device_model=iPhone 7`、固定 session_id/reg_time、固定 `trace_id`、固定 `request_id`；与每台设备的真实 fingerprint/UA 可能不一致（T2 头固定 iPhone9,1/iOS15.8.7，而 xhs_request 默认 iPhone18,2/iOS26.5.1）。
5. **没有公开计数回读**：代码不查 note detail 的 `likes/views` 或 `小眼睛` 字段；"归因成功"只等于 homefeed 第一条 + metrics 200 + T2 有响应。
6. **集中式远程签名**：`xhsserver.xhsapp.app` 会接收完整 device_info（含会话/token）；供应链/隐私风险。
7. **账号数据敏感**：`数据_补全.json`/`data_ctrySG.txt` 含 session/token/手机号/取码 token；迁移已保留但禁止外传。
8. **包名不一致**：源码目录 `xhsProject_PY`，tests/docs 导入 `xxx_python`；已加根级 shim，CLI 建议用 `python -m xhsProject_PY.run_note`。
9. **版本锚点自身不一致**：请求签名用 `9.33.4/9334802`，`generate_credential()` 的 `xy-platform-info` 却写 `version=8.88&build=8880226`；`ProfileBuilder` 用 `app_version="9.30.1"/app_build="9301801"`；T2 UA 是 `9.33.4 / iOS 15.8.7 / iPhone9,1`；mua `v=2.2.13`。这些可能被服务端用作版本/设备一致性交叉校验，是潜在失败点（源码原样保留，未修改）。
10. **静态画像字段固定**：mua 指纹 `x4=1764938739405`、`x7=15.8.4`、`x97` 模板等并不随 `device_info.hardware.ios_version` 全量变化；`DEFAULT_X105` 是固定 blob。多设备批量时画像相似度高。

---

## 8. 如果要把它移植到 9.54（建议的实验顺序）

1. **先取证，别先改代码**：在 9.54 真机上抓三件事——① 带 `push_note_id` 的 homefeed 请求/响应；② `metrics_report` 的 `report_type`/`trace.source`/`request_id`；③ 是否存在 `t2.rnote.com`/`t2.xiaohongshu.com` 的 collect 请求。用 `projects/xiaohongshu_9_54/hooks/xhs954_totalcap.js` 的方法（请求/响应全量、签名入参/出参、shield 授权点）抓。
2. **判官先行**：定义"小眼睛"变化的可证伪标准（note detail / user info 的公开计数、T2 服务端回执语义、账号侧 view 记录），不能只以 HTTP 200 判成功。
3. **字段谱系**：把 `note_id / author_id / track_id / ubtsecret / track_info / user_id / user_token / did / gid / sid` 按 ①本地/②设备/③服务端 分类，逐字段写来源与生命周期（参考 9.54 的 `docs/TOTALCAP_9_54_20261110.md` §5 表）。
4. **签名不混用**：9.54 继续用 `pure/signer.py`/`pure/forge.py`/`engine64`；本项目的 `mini_sig/mini_s1/mini_mua/shield` 只作为 9.33.4 实现样本。
5. **若 9.54 没有 T2**：先确认 9.54 的归因是否迁到别的端点（如 `t2.xiaohongshu.com`、`edith` 内的 collect、或 metrics 的其它 report_type），不要假设 T2 仍存在。

---

## 9. 证据与状态

- 源项目自带分析：`docs/SOURCE_ANALYSIS.md`（原文，含架构/模块/算法总览）。
- 迁移清单：`artifacts/MIGRATION_MANIFEST.md`（37 文件、9,784,838B、hash 全一致）。
- 源码 golden vectors（未执行，仅代码内断言）：
  - `KEY1=029e212a…`；
  - `generate_nsig(sha256("fixed-raw-input"))=e7b7d6ee…`；
  - GET/POST sig/nsig 向量（`tests/test_signing.py:29-65`）；
  - s1 向量（`tests/test_signing.py:71-92`）；
  - mua 固定私钥向量与完整头（`tests/test_signing.py:95-151`）；
  - shield 空 hmac/有 hmac 向量（`tests/test_signing.py:154-179`）；
  - T2 模板 15,818B / sha256（`tests/test_eye_service.py:195-199`）。
- **本轮未执行**：第三方源码、mock tests、任何真实请求。以上均为静态阅读结论；线上可用性/计数变化未验证。
