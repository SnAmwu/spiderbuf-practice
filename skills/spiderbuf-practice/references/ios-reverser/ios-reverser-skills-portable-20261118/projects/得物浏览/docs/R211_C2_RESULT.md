# R211-C2 设备实测结果（2026-10-19 05:36–05:56，[RAW]）

> 目标：CModule 原生观察器补 Cronet 响应体 / LoadInfo(cipher/QUIC) / fd 字节盲区。
> 结论：**P0 ✅、B ✅、C ❌（按止损停）**。设备无残留 session，App 存活（PID 14367），无 crash。

## 1. P0（`cmodule_v2/captures/run_20261019_053636`）✅

```text
compiled=true / init_rc=0 / ready=true
timers_started=0 / phase0_no_state_calls=true
hook_err=0 / js_error=0
unload 3ms / detach 2ms / App alive / crash_diff=[]
```

静态数据段不可用的约束已由"状态指针化 v2"解决（对比 v1 的 `init_rc=-2`）；`Script.pin` 卸载超时也已消除。

## 2. B（`cmodule_v2/captures/run_20261019_053707`，唯一 1 次冷启动）✅

| 项 | 值 |
|---|---|
| 观测时长 | 900.24 s，`launch_used=true` |
| rollup | **90**（≥85 判据） |
| Buffer 捕获 | **`cm_buf_count=122` / 3,259,876 B**；`buf_nulls=0 / buf_overrun=0 / buf_trunc=122`（32 KiB head 截断，符合设计） |
| host 分布 | `app.dewu.com` 59、`?:51`、`imagex-cdn.dewu.com` 7、`app-log.dewu.com` 2、`cfg.dewu.com` 1、`cdn.dewu.com` 1、SLS 1 |
| 协议 | `http/1.1:78 / h2:9 / unknown:102`（loadinfo 未开，unknown 正常） |
| 稳定性 | unload 12ms / detach 5ms、App alive、`crash_diff=[]`、hookErr=0 |

**意义**：Cronet 响应体-主机-协议-时序首次在原生层被系统性采集（此前只有 host/计数/ACK 长度）。未识别 host 51 条待后续按 URL 关联。

### 2.1 122 个 Buffer 的内容分类（离线分析，[RAW]）

| 类别 | 数量 | 依据 |
|---|---:|---|
| **明文 JSON 响应体** | **64** | 首字节 `{`；含 `code:200/msg:success/data/status` 等键（app.dewu.com 风格；**响应侧未加密**） |
| HEIF 图片 | 7 | `....ftyp`（imagex-cdn） |
| ZIP | 1 | `PK\x03\x04`，内含 `2026-10-19.db`（日志上传相关线索） |
| 全零填充 | 1 | 0x00… |
| 高熵 16,372 B 记录（**来源未证**） | 49 | 首字节随机；长度恒为 16,372，疑似二进制体/加密上传体/记录错位的可能，**不当作结论** |

- 64 JSON + 7 HEIF + 1 ZIP + 1 零 + 49 未证 = 122；
- 32 KiB head 截断导致大响应只保留头部（`buf_trunc=122`）；
- 高熵 49 条的归属是后续待解问题（可用 request/response 关联或上传路径 hook 区分），不影响"响应体明文 JSON"这一硬结论。



## 3. C（`cmodule_v2/captures/run_20261019_055329`，180s all）❌

- boot 正常（phase=7/ready/timers=3/hook_ok=7）；
- 首个 500ms timer `probe_loadinfo` → `access violation accessing 0x2000000000000048`；auto-disable 生效（仅 1 条 hook_err，不刷屏）；
- `cm_buf_count=0 / cm_loadinfo_count=0`；App 存活、unload 16ms/detach 5ms、无 crash；
- **按止损停：未重试、未二次重启、未 kill App。**

**根因（高置信，见 `cmodule_v2/C_STAGE_FAILURE.md`）**：loadinfo 设计把 `UrlRequestPtr` 排队到 500ms timer 才读，届时 request/LoadInfo 已销毁 → getter 解引用垃圾指针。**不是 CModule 生命周期问题**（同 state/ring 在 B 的 900s buffer 路径正常）。

## 4. Lead 决策

1. **停止 loadinfo 线**：cipher/ssl_version/quic_migration 记为**已知盲区**，不再做第二轮设备实验；B 已覆盖 host/协议/响应体，边际收益低。
2. 若未来需要 cipher/QUIC：新设计必须在回调线程内**同步**读安全字段（不排队 request 指针），并接受可能冻结 Cronet 的风险；另立 GO。
3. 传输层下一步优先级改为：**请求体（上传路径）**——hook `Cronet_Buffer_InitWithDataAndCallback`/`CreateWithDataAndCallback` 或 UploadDataProvider，用于 SLS/`/sa` 请求体；仍离线设计、设备执行需 GO。

## 5. 证据

- P0/B/C run 目录（见上）；`cmodule_v2/C_STAGE_FAILURE.md`；`cmodule_v2/SHA256SUMS.txt`（101 文件）
- 相关：`docs/R211_TRANSPORT_TIMELINE.md`、`docs/R211_COMPANION_SPEC.md`、`docs/R211_C_CMODULE_CONSTRAINT.md`
