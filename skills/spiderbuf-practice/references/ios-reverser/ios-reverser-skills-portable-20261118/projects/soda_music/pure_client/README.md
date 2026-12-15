# pure_client —— 汽水音乐纯协议点赞客户端（阶段三 scaffold）

> 目标：纯协议、纯算、新设备新画像、不依赖真机/浏览器完成点赞 e2e；传输层/网络层与真机对齐；含前置埋点；按风控谱系验收。
> 方案与差距：[PURE_PROTOCOL_LIKE_PLAN.md](../docs/PURE_PROTOCOL_LIKE_PLAN.md)；谱系标准：[RISK_LINEAGE_PURE_LIKE.md](../docs/RISK_LINEAGE_PURE_LIKE.md)

## 当前状态（2026-10-21）

- ✅ 传输层指纹：真机 ClientHello 采集完成（api5-lq JA3 `ba372925a8746de2e0d87b7966c1cd7d`），设备零改动，抓后隧道已恢复
- ✅ HTTP/2：SETTINGS/WINDOW/伪头顺序与真机一致（48/48、221/221）
- ✅ 请求模板：3 次真机点赞原文 + 169 条前置链（`artifacts/pure_client/templates.json`）
- ✅ 可纯算：body JSON、x-ss-stub=MD5(body)、x-khronos、tt-request-time
- ❌ 硬阻塞：`x-argus/x-gorgon/x-medusa/x-helios/...`（B1）、`bd-ticket-guard-*`（B2）、账号会话/新设备注册（B3）
- 因此当前为 **pre-e2e**：离线对齐校验全绿，live 发送被 provider 精确拦截，不产生无效线上请求

## 模块

| 文件 | 职责 |
| --- | --- |
| `common.py` | 模板/指纹加载、MD5/时间、h2 SETTINGS |
| `profile.py` | 新设备+新画像生成（可复现 seed；字段来源标注） |
| `body.py` | 点赞/refetch body 构造、content 头 |
| `signatures.py` | provider 契约：md5/khronos 已实现；B1/B2/B3 以 `Blocked` 携带输入契约与证据路径 |
| `transport.py` | TLS JA3 profile、h2 参数、真机头顺序、请求组装 |
| `telemetry.py` | 前置链分组/编排（warmup/page_context/action_report，可 minimal/context/device/full） |
| `e2e_like.py` | 编排器：dry-run 对齐 + 缺口报告；live 前置检查 |
| `validate_parity.py` | G0 对齐校验（body/stub/头顺序/SETTINGS/JA3/前置链） |

## 运行

```powershell
.\.venv\Scripts\python.exe -m pure_client.validate_parity
.\.venv\Scripts\python.exe -m pure_client.e2e_like --dry-run
.\.venv\Scripts\python.exe -m pure_client.e2e_like --dry-run --track-id 7168835937533691942 --duration 342133
.\.venv\Scripts\python.exe -m pure_client.signatures   # provider 状态表
```

## 注意

- `transport.session_kwargs()` 给的 tls_client JA3 只是近似；G0 要求逐字节需自建 TLS/h2（参考 `projects/pdd/tools/proto_client/`）。
- 未闭合字段一律 `__BLOCKED__` 占位，禁止用猜测值发线上请求；每个 provider 完成后必须有"设备运行期值 vs 本地计算值"逐字节对拍证据。
- 实验纪律见 RISK_LINEAGE §6（同字节 ≤3 次、单变量、记录最后到达层）。
