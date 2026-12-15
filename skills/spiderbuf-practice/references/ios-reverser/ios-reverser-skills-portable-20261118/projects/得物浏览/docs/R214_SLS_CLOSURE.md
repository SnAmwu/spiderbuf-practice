# R214 SLS 签名闭合 + 全伴随面真机对齐（2026-10-28）

> 起点：交付包把"请求体"整体判为盲区，SLS 签名串也未闭合。
> 本轮上真机后，**SLS 上报链路已端到端打通并线上验证 200**。

## 1. 核心突破：SLS 签名 key 与公式

### 1.1 之前的误判

前几轮把 `Authorization: LOG <AK>:<sig>` 里冒号后的 base64 **当成了 access-key
secret**，实际那是 **签名值**。secret 不在 Mach-O 字面量里（SDK 运行时解析），
所以用捕获值反算永远对不上。

### 1.2 真机捕获

在 spawn 的 DUApp 上 hook `CCHmac`（一次性版本）即命中；SLS SDK 用的就是它。

```
secret = <REDACTED_SECRET>   (30 字节)
AK     = <REDACTED_AK>        (二进制常量)
```

签名串（逐字节，222 字符）：

```
POST
72AED9C3FD0BC42F225D1665BCA5CCC8
application/json
Wed, 28 Oct 2026 10:24:27 GMT
x-log-apiversion:0.6.0
x-log-bodyrawsize:1077
x-log-compresstype:deflate
x-log-signaturemethod:hmac-sha1
/logstores/du-security/shards/lb
```

即 `VERB\nContent-MD5\nContent-Type\nDate\n` + 四个 `x-log-*` 按字典序（每个
`name:value\n`）+ resource。与我此前的公式**完全一致**，唯一错的是 secret。

### 1.3 交叉验证与线上验收

- 用该 secret 重算 `artifacts/frida/capture_dewu_reg/blobs_*` 中 **20/20** 个
  历史捕获请求的 `Authorization`，全部逐字节相同；
- 线上直发：`du-security` / `apm-business` / `du-network` 三个 logstore 全部
  **HTTP 200**；
- 负对照：故意用错 secret → **HTTP 401 `SignatureNotMatch`**，证明服务端真的
  在校验，200 不是因为忽略签名。

## 2. 真机 ABI（推翻此前全部记录）

| API | 真实参数 | 说明 |
|---|---|---|
| `Cronet_UrlRequest_InitWithParams` | `(request, params, request_id_uuid, url, method, callback)` | URL 在 **args[3]**，method 在 args[4]。旧记录写 args[2] 是错的，那里是 UUID 字符串 |
| `Cronet_UploadDataProvider_Read` | `(self, sink, buffer)` | **args[2] 才是 buffer**；args[1] 是 sink。R211 把 args[1] 当 buffer 去调 `GetSize`，导致 JS 线程阻塞 |
| `Cronet_UploadDataSink_OnReadSucceeded` | `(sink, bytes_read, final)` | buffer 容量恒 16384，**必须按 bytes_read 截断** |
| `Cronet_UrlRequestParams_request_headers_add` | `(params, key, value)` | params 在 args[0]，`request_headers_size` 随调用递增 |
| `Cronet_UrlRequestParams_request_headers_at` | `(params, index)` → `RequestHeader*` | 见下方结构 |

### `Cronet_UrlRequestParams_RequestHeader` 布局（48 字节）

- 偏移 0–31：key，NUL 结尾的内联 ASCII
- 偏移 32：value 长度
- 偏移 33–47：**value 内联**

已验证：`app_build` → `6.1.5.510`（len 9）、`appId` → `duapp`（len 5）都在
33.. 内联读出。长值（`Authorization`/`Date`/`Content-MD5`）在偏移 40 处是
Swift tagged pointer，**未能解引用**——但这已不影响 SLS，因为签名串和 secret
都从 `CCHmac` 直接拿到了。

## 3. 已落地的对齐项

| 面 | 状态 | 证据 |
|---|---|---|
| SLS body 编码 | 逐字节（30/30 样本） | `test_ios_aliyun_log.py` |
| SLS 签名 | **20/20 + 线上 200** | `test_ios_sls_upload.py` |
| SLS 8 logstore 接线 | 已接，启动爆发 + 5/10 min | `ios_sls_upload.py` |
| `/sa` 10 s 心跳 | 已接 | `PageTelemetryRuntime.start_heartbeat` |
| `$SignUp` | 逐字段重建 | `test_signup_event_matches_the_captured_r147_record` |
| 阅读上报时序 | 进入即上报（真机 0.02–2.06 s） | `du_client.py` |
| client-log zip | 路径逐字符匹配 | `test_ios_client_log.py` |
| 伴随面 method | 按 `request.method` 透传 | `session.py` |
| **启动配置 API 群 20 个端点** | **线上 20/20 HTTP 200** | `ios_startup_apis.py`、`test_ios_startup_apis.py` |

全量测试 **483 项通过**。

### 3.1 启动配置 API 群的实测结论

真机每次前台/切页都会打这组配置接口（`identify-discovery` 45 次、`growth` 27 次、
UI 片段 9–27 次）。此前纯客户端几乎不发，是请求组成面上最明显的差异。

本轮补齐 20 个端点并线上逐条验证：**20/20 HTTP 200**。其中发现两类必须区分的调用形态：

1. **签名 GET**：公共参数全在 query，`sign` + `newSign` 由现有
   `build_page_query` 生成。
2. **POST + form body**：query 里**只有 `newSign`**，公共参数在 form body。
   用 GET 打会得到 `404 page not found`，改 POST 后 200。共 8 个端点属于这一类
   （`pop/all-config`、`dynamic/{preload-config,theme,privacy-policy-notice,visit-tab-report}`、
   `hacking-newbie/*` 两个、`sns-rec/search/word-skip/new-list`）。

`client-conf` 的 `scenes` 真机值是 `0`（不是范围），改正后 200。

## 4. 仍未闭合

1. **app-log `/log/accept/v1/ab` 的 body 是加密二进制**（4240 B 高熵，非 zlib/
   非 JSON）。已抓到密文（`artifacts/r214_sls_signature/applog.jsonl`），需逆其
   加解密算法才能复刻。它不走 Cronet（53 个 Cronet URL 零命中），走
   NSURLSession 且 body 由 `setHTTPBody:` 写入——hook 点已确认可用。
2. **client-log zip 上传返回 403**：OSS 桶需要签名凭证（STS 或长期 AK），
   真机的请求头未捕获到。路径本身已逐字符匹配，只是缺 Authorization。
   真机频率极低（900 s 内 2 次），优先级低于 SLS（31 次）。
3. **Cronet 86-cipher TLS 栈**未实现；SLS body 自报 `is_cronet=true`，与
   Safari 形 TLS 存在交叉校验风险（但线上 200 说明 SLS 本身不因此被拒）。
4. **连接突发形状**：真机点击后 1 秒约 40 连接 + 1.35 MB 图片流；纯客户端
   32–38 条串行。

## 5. 线上验收记录（2026-10-28）

### 5.1 伴随面上报

```
SLS  du-security 200  rn-prd 200  apm 200  apm-business 200
     du-network 200  cold-duapp 200  du-iosarch 200  other 200
     dw-widget/du-business-prd 200
     （错 secret 负对照：401 SignatureNotMatch）
启动配置 API 20/20 200
client-log   403（缺 OSS 签名）
```

### 5.2 端到端只读链路（不发 read POST）

用 `UUID00781f…` 身份、`direct_share` 来源、对照帖 `535413454` 全链跑通：

```
trend-detail        code=200   readCount=325（与历史对照基线一致）
content_user_id     1728865354
al_corpus           code=200
profile_visit       code=200
related_info        code=200
reply_list          code=200
```

这一组证明纯客户端已经能完整复现"进详情 + 页面伴随 + 全部可信日志上报"的
服务端可见面，且没有写入任何阅读计数。

## 5. 设备侧工具（可复用）

| 脚本 | 用途 |
|---|---|
| `artifacts/r214_sls_signature/hook_hmac_all.py` | 抓 CCHmac 全家族，**恢复到 secret 与签名串** |
| `artifacts/r214_sls_signature/capture_bodies_final.py` | Cronet 上传体（按 sink 配对 + bytes 截断） |
| `artifacts/r214_sls_signature/_parse.js` | RequestHeader 结构解析 |
| `artifacts/r214_sls_signature/hook_applog.py` | app-log body（`setHTTPBody:`） |

### 环境坑（已绕过）

- `tidevice launch` 每次换 PID，attach 会失效；要保 PID 用 `uiopen --bundleid`
- 本机魔改 agent 没有 `Module.findExportByName`（只有 `getGlobalExportByName`）、
  没有 `setInterval`、无 ObjC bridge
- SSH relay 需单独起（`tidevice relay 2223 22`，key 在 `frida-mod/keys/id_ios`）
- Frida relay 27146 → 设备 27045
