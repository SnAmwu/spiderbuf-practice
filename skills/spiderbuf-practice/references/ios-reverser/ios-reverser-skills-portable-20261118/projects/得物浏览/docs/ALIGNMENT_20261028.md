# 真机行为/伴随面对齐报告（2026-10-28）

> 前提修正：回滚判据不是"帖子上限"，而是**服务端判定该次阅读不可信**后按日对账剔除。
> 因此目标从"压条数"转为"让客户端在服务端可见面上与真机等价"。
> 本报告只记录**已落地**的对齐项、**逐字节证据**和**仍未闭合项**，不宣称留存已解决。

## 1. 结论摘要

| 面 | 之前 | 现在 | 证据 |
|---|---|---|---|
| SLS 请求体 | 记为"全盲区" | **逐字节可复现**（30/30 捕获样本） | `test_ios_aliyun_log.py` |
| SLS 8 个 logstore | 零接线 | 已接线，含签名与 5/10 min 定时 | `ios_sls_upload.py`、`test_ios_sls_upload.py` |
| `/sa` 心跳 | 0 次 | 10 s 周期，会话生命周期 | `PageTelemetryRuntime.start_heartbeat` |
| `$SignUp` | 缺失 | 按 r147 捕获逐字段重建 | `test_signup_event_matches_the_captured_r147_record` |
| 阅读上报时序 | 进入后 25 s | **进入后立即**（真机 0.02–2.06 s） | `du_client.py` `page_read_report` |
| client-log zip | 无 | 路径逐字符匹配真机 | `test_ios_client_log.py` |
| 伴随面 method | 硬编码 GET | 按 `request.method` 透传 | `session.py` `_send` |

全量测试 **472 项通过**（基线 449 → 456 → 468 → 472）。

## 2. 关键发现：请求体不是盲区

10-19 的 `upload_body/STOP_DECISION.md` 把"请求体"整体判死，依据是 Cronet
`UploadDataProvider_Read` 三轮 0 数据。但项目在 **10-06 的 r116** 就已经用
`NSURLSession` 层 swizzle（`pure_client/r116_http_trace.c:639-661`）拿到了 SLS 与
`/sa` 的完整明文 body：

- `artifacts/r116_full_birth_trace/capture_seed_01_r116_3/http_bodies/000010` — SLS `du-iosarch` 589 B
- `artifacts/r116_full_birth_trace/capture_seed_01_r116_3/http_bodies/000012` — `/sa` 1034 B
- `artifacts/r143_read_report_body/capture_01/http_bodies/000001` — `apm-business` 51 KB
- `artifacts/r147_defaults_read_rollback/capture_01/http_bodies/000018/000024` — 浏览期 `/sa` + `apm-business`

两条栈要分开看：NSURLSession 面（SLS、`/sa`、dav、read-num-report）**可采**；
只有走 Cronet 的 `app-log`（h2）与 client-log zip 上传体不可采。STOP_DECISION
把两条路一起判死属于过度止损。

## 3. 已闭合的字节级事实

### 3.1 SLS body 编码

- zlib **level 6**，30/30 捕获样本逐字节可复现；
- 明文是 `__logs__` / `__source__` / `__topic__` 三键 JSON；
- 序列化是 Apple 风格：两空格缩进、`" : "` 分隔、**`/` 转义为 `\/`**、无尾换行；
- `__time__` 是 epoch 秒整数，其余 `time` 是 epoch 毫秒字符串。

`ios_aliyun_log.py` 的 `_apple_json` 复现该格式，`encode_aliyun_log_payload`
对全部样本 round-trip 一致。

### 3.2 SLS 请求头与签名

从 `artifacts/frida/capture_dewu_reg/blobs_*` 的明文请求块得到：

```
POST /logstores/apm-business/shards/lb HTTP/1.1
Host: du-app.cn-hangzhou.log.aliyuncs.com
x-log-compresstype: deflate
Authorization: LOG LTAI4GDPzZ8jvRZBrPGQQdyE:<base64 HMAC-SHA1>
x-log-apiversion: 0.6.0
Content-MD5: <MD5(压缩后 body) 大写>
x-log-bodyrawsize: <解压后长度>
Content-Type: application/json
x-log-signaturemethod: hmac-sha1
User-Agent: aliyun-log-sdk-ios/2.0.1
```

- `Content-MD5` 语义已实证：等于 MD5(压缩字节)，不是明文 MD5；
- `x-log-bodyrawsize` 是解压后长度；
- `accessKeyId` 是二进制常量 `LTAI4GDPzZ8jvRZBrPGQQdyE`（20 处捕获全同）；
- `accessKeySecret` **不是 Mach-O 字面量**，由 OSS 托管的 release 配置在运行期下发，
  故 `ios_sls_upload.py` 把它做成可注入参数，默认取捕获值。

签名串按阿里云 SLS V1 构造（`VERB\nContent-MD5\nContent-Type\nDate\n
CanonicalizedLOGHeaders + CanonicalizedResource`）。**注意**：用捕获的 secret
对捕获样本重算尚未得到相同签名，说明 `CanonicalizedLOGHeaders` 的精确拼装
（是否含 `x-log-signaturemethod`、是否双换行、resource 是否带 host）仍有一处
未定，见 §5。

### 3.3 时序

真机 detail→read-num-report 延迟（r142–r149 七次捕获）：
0.86 / 0.89 / 2.06 / 1.15 / 0.37 / 0.48 / 0.02 秒。
纯客户端原为固定 25 s 后上报，现改为详情响应后立即上报，滚动/退出遥测后置。
`SENT_CONFIRMED` 语义随之修正：上报后的遥测失败不再标 `NOT_SENT`（否则会诱发重复上报）。

### 3.4 client-log 路径

捕获对象 `.../2026/10/7/15/2951110804/20261007152344_0.zip` 显示：
月/日无前导零、小时有前导零、使用设备本地时间（UTC+8）、时间戳为
`YYYYMMDDHHMMSS`。`ios_client_log.py` 逐字符复现。

## 4. 仍未对齐（明确列出）

1. **SLS 签名串的精确拼装**（§3.2）。当前公式自洽但未与捕获签名对上，
   线上可能 401。这是唯一会直接导致 SLS 全部失败的缺口。
2. **`app-log /log/accept/v1/ab`**：h2 + Cronet，请求体与头都未采到，未接线。
3. **Cronet 栈（86 cipher / 无 GREASE）**：`ios_transport.py` 仍只有 Safari 形
   与 Shape-B 两栈，Cronet 形缺失。SLS body 自报 `is_cronet=true`，与我们的
   Safari 形 TLS 存在交叉校验风险。
4. **启动配置 API 群**：`sns-conf/*`、`hacking-growth-app/*`、`identify-discovery/*`、
   `sns-light/*`、`sns-user-center/*`、`m.dewu.com/client/init`、`apk.dewu.com` 资源等
   在真机每次浏览都有，纯客户端基本没有（仅 4 个页面伴随 + 5 个来源入口）。
5. **连接突发形状**：真机点击后 1 秒约 40 连接 + 1.35 MB 图片流；纯客户端是串行
   固定序列（E5 实测 32–38 请求/次）。
6. **明文 80 端口信标 / :9090**：未复刻。
7. **`/sa` 心跳只在 `verify_read_increment` 内启动**，`report_read` 单独调用时
   不启动；会话 `close()` 会停止。
8. **client-log zip 内容为空归档**：路径对，但真机 zip 内含 App 自身日志文件，
   我们无日志可打。

## 5. 下一步（按优先级）

1. 定 SLS 签名串：用捕获的 20 组 (md5, rawsize, date, sig) 做差分，或直接在设备上
   hook `DuAliLogService` 的签名函数读中间串（CModule，需 GO）。
2. 补启动配置 API 群与 `/sa` 心跳的独立入口（不依赖浏览调用）。
3. 评估 Cronet 形 TLS 是否值得补（若 SLS 因 `is_cronet=true` 被交叉校验）。
4. 全部落地后做单变量实验：A 臂（完整伴随面，≤9 条/干净帖）vs B 臂（现状），
   判官看是否出现"部分保留"。

## 6. 证据与代码

- 编码：`pure_client/ios_aliyun_log.py`、`test_ios_aliyun_log.py`（8 项）
- 上传：`pure_client/ios_sls_upload.py`、`test_ios_sls_upload.py`（7 项）
- client-log：`pure_client/ios_client_log.py`、`test_ios_client_log.py`（5 项）
- 心跳/`$SignUp`：`pure_client/ios_page_telemetry.py`、`test_ios_page_telemetry.py`（4 项新增）
- 时序：`pure_client/du_client.py`（`page_read_report`）、`test_du_client.py`
- 捕获样本：`artifacts/frida/capture_dewu_reg/blobs_*`（20 组 SLS 明文请求块）
