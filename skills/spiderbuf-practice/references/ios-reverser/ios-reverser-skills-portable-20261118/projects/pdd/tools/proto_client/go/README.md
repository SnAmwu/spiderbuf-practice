# Go uTLS + 手工 HTTP/2 骨架（生产首选路径）

> 状态：**源码骨架，未编译验证**。本机（2026-10-21）没有 Go 工具链；本轮交付用
> Python 自实现 TLS1.3（`../tls13.py`）在真机 api.pinduoduo.com 上完成了
> 「逐字节对齐 ClientHello + TLS1.3 + 精确 h2 + HTTP 响应」的实测，证明 profile 与
> 方案可行。若获得 Go 环境与模块下载许可，本目录代码即可编译成生产客户端。

## 为什么 Go 是首选

| 维度 | Go uTLS + x/net/http2（本目录） | Python 自实现 TLS1.3（`../tls13.py`） |
|---|---|---|
| ClientHello 逐字节控制 | ✅ 扩展顺序/内容/cipher 顺序全可控 | ✅ 已实测一致 |
| TLS 实现成熟度 | ✅ uTLS 基于 crypto/tls 分叉 | ⚠️ 本轮自写 ~600 行，仅 TLS1.3、无 HRR/0-RTT/客户端证书 |
| h2 帧精确控制 | ✅ Framer + hpack 手工构造 | ✅ hpack + 手写 9 字节帧头 |
| 连接复用/并发/超时 | ✅ 原生 | 手写 |
| 证书链校验 | ✅ 标准库 | ✗ 仅解析叶子 + SAN 匹配（不校验链） |
| 本机现状 | ✗ 无 Go，未编译 | ✅ 已跑通 |

## 输出对齐目标（来自 `docs/TRANSPORT_ALIGN.md`）

* ClientHello：24 个 cipher（顺序固定）、11 个扩展（顺序：SNI → ec_point_formats →
  supported_groups → session_ticket → ALPN → encrypt_then_mac → extended_master_secret →
  signature_algorithms → supported_versions → psk_key_exchange_modes → key_share），
  record version 0x0301 / legacy 0x0303，无 GREASE、无 ECH、无 early_data。
  JA3 = `e00c56448194361fd428783c02c4a0a4`，JA4 = `t13d2411h1_df98b6d6dfe4_13d38146474a`。
* HTTP/2：客户端 SETTINGS payload `000300000064000200000000000400200000`
  （MAX_CONCURRENT_STREAMS=100 → ENABLE_PUSH=0 → INITIAL_WINDOW_SIZE=2097152，顺序敏感），
  连接级 WINDOW_UPDATE increment=10420225，伪头顺序
  `:method → :scheme → :authority → :path`，普通头顺序见 `../headers.py`。

## 使用

```bash
cd projects/pdd/tools/proto_client/go
go mod tidy                                   # 需要网络下载模块（本机需先获许可）
go build -o proto_client.exe .
./proto_client.exe \
    -profile ../../../artifacts/transport/clienthello_parsed.json \
    -h2profile ../../../artifacts/transport/h2_profile.json \
    -host api.pinduoduo.com -path /
```

## 仍要接的模块（不属于传输层）

* `rctk` / `rctk-sign`（`../sign_rctk.py`，另一 teammate 产出）
* `anti-token` / TMPddId（`../risk_*.py`）
* 业务 query/body 参数（首页推荐接口）

在补齐这些之前，api.pinduoduo.com 会返回 **HTTP 403 `{"error_code":40003}`** ——
这是业务/风控层拒绝，不是 TLS/h2 层失败（Python 实测同样状态，见
`docs/TRANSPORT_ALIGN.md` §5）。

## 验证方法（编译后）

1. 抓到本进程发出的 ClientHello（可在 `net.Conn` 外再包一层 tee，或在 Python 侧复用
   `verify_clienthello.py` 的 diff 逻辑），与 `clienthello_api.pinduoduo.com.bin` 做
   逐字节 diff；只允许 `random(32B) / session_id(32B) / key_share(32B)` 三个区段不同。
2. 计算 wire 上 ClientHello 的 JA3/JA4，须等于上面的档案值。
3. 检查服务端 h2 `SETTINGS` 返回（应为 MAX_CONCURRENT_STREAMS=128 /
   INITIAL_WINDOW_SIZE=65536 / MAX_FRAME_SIZE=16777215）与 HTTP status。

## 已知边界

* `resumption` 变体（带 pre_shared_key 的 TLS1.3 恢复）需要真机 session ticket +
  binder，Go 骨架里 `utls.PSKExtension` 路径未实现（`buildSpec` 跳过 0x0029）。
* uTLS 版本变化可能改变扩展 marshal 细节，务必用上面的 diff 方法回归。
* 服务端证书校验：`InsecureSkipVerify: true` 只是骨架默认，生产应改为正常校验 +
  （如需）固定 PDD 证书/SAN。
