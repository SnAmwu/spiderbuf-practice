# R210“新设备模板 + 新 IP + 新游客 + 真机证明”流水线设计

> 状态：核心链路已用**两次真实注册**验证（R208-B 与 R210 pilot），尚未量产；L3 留存变量实验进行中（R209）。
> 证据分级：`[RAW]` 原始记录可复核；`[DOC]` 仅文档；`[OPEN]` 未证。

## 1. 目标与验收

每次运行输出一个独立身份：

```text
新设备模板（device_templates 池） × 新代理出口 IP（思邺天，出口地区反查后绑定）
× 新游客身份（pure_client 全链注册） × 真机 DeviceCheck/App Attest + 真机 /cad
```

验收口径：

- **L2 即时**：注册 `verified`；`/cad = 2success`；`/r(dct)`/`/r(att)` 200；浏览链 1 次阅读 POST → `SENT_CONFIRMED` 且 +1。
- **L3 留存**：次日 05:30+08 只读判官（窗口连续采样 + 对照 N 校正，原始 JSON/JSONL 落盘）。

## 2. 已证组件

| 组件 | 证据 | 结论 |
|---|---|---|
| 真机 DeviceCheck/App Attest | `artifacts/r208_device_backed/REPORT.md`、`r208_ios7plus_native_capture/proof_*.json` | 7 Plus 重签件真实调用成功；attestation Apple 链 VALID、rpIdHash=裸 bundle、receipt 3726–3727 B `[RAW]` |
| 真机 /cad（同模板） | R208-B：iPhone X/15.6.1 模板 → 200 `2success`，R175 基线重编码逐字节一致 `[RAW]` | 可用 |
| 真机 /cad（**跨模板**） | **R210 pilot**：iPhone 11/15.8.8 generated 模板 → 200 `2success`（8 B），`/o /n /cad client/init /call /r×3` 全 200，JWT verified，exit_matches=true `[RAW]` | **新设备模板可行**（沿用 R180 cross-model 路径） |
| mint 稳定性 | `r208_device_backed/stability/REPORT.md`：同进程常驻会话连跑 3 次 mint、存活 120s+、无 crash；R209 A 臂 9 次逐身份 mint 零崩溃 `[RAW]` | 可批量 |
| 代理 IP | R209 A/B：18 次提取全部成功，出口地区反查后绑定 `[RAW]` | 可用（注意思邺天白名单 `code=10010`） |
| 新游客注册 + 单读 | R209 A 臂 9/9、B 臂 9/9，均 `SENT_CONFIRMED` 且逐条 +1 `[RAW]` | L2 可用 |
| 批内证据落盘 | R209 runner：`read_post_at_ms`、`after_checks[]`、`read_report`、注册逐阶段 status、HTTP 路径计数 `[RAW]` | 已补历史缺口 |

## 3. 流水线设计（每次身份）

1. `DeviceProfile.fresh(seed, template_id=<池内模板>)`（29 模板；1 个 online_verified + 28 generated）。
2. 代理：`create_proxy_provider(huasheng_proxy.json)` → `acquire_verified(lease_minutes≥10)` → `resolve_exit_region` 绑定真实出口地区。
3. `IosTransport(proxy, exit_ip, os→TLS profile)`；模板 OS 决定浏览器 TLS profile 与第二栈分流。
4. 真机 oracle：
   - `IosHardwareAttestationProvider(target_template_id=<模板>, remote=127.0.0.1:27146, attach_existing=True)`（批次内一个实例 / 常驻会话）。
   - `/cad`：iPhone X 模板走 `build_live_cad_body`；generated 模板走 `make_cross_template_cad_factory`（R180 cross-model 路径）。
5. `DewuSession.create_fresh(..., ios_attestation_provider=..., cad_body_factory=...)` → `register()`：
   `/o → material/skc → /n → /cad → client/init → /call → /r(mac) → hardware_attestation → /r(dct) → /r(att)`。
6. 浏览：`direct_share` 入口 → 详情（1）→ 媒体 → `/sa` 遥测 → 阅读 POST（**恰好 1 次**）→ 只读对账。
7. 落盘：身份文件、逐阶段响应摘要、`read_report` 原始响应、时间戳、证明来源 manifest。
8. 止损：`/cad` 非 `2success` 或 `/call` 非 `c=10000` → 本身份失败即停；`SENT_UNCERTAIN` 停整批；NOT_SENT 不补发。

## 4. 模板支持矩阵（`[RAW]`/`[OPEN]`）

| 模板 | /cad 路径 | 状态 |
|---|---|---|
| `iphone_x_d22_ios_15_6_1`（online_verified） | `build_live_cad_body`（R175 fixture） | `[RAW]` 200 2success（R208-B） |
| iPhone 11 @15.8.8（generated） | cross-template（iPhone X fixture→目标画像） | `[RAW]` 200 2success（R210 pilot） |
| iPhone 11–17 其余 generated 模板 | 同上代码路径 | `[OPEN]` 未逐个线上注册验证；R180 只做过 iPhone 11 |

> 注意：跨模板 CAD 的**物理计算端**仍是同一台 iPhone（fixture 来自 iPhone X 15.6.1，编码器在同一 build 上重编码逐字节一致）；身份画像与网络画像来自目标模板。同机指纹可关联边界不变。

## 5. 当前未闭合（决定下一阶段）

1. **L3 留存变量**：R209 A（真机证明）vs B（纯 PC）双臂已写入（各 9 条，A 24→33、B 27→36），判官 03:29–05:30 + 05:35 final；结果决定真机证明是否值得作为工厂默认（若 NONE/NONE，则工厂保留作为正确性，但留存机制转帖级/网络/SLS）。
2. 传输层：Cronet 86-cipher 栈 / QUIC / SLS-client-log 长窗口仍未采证（`[OPEN]`）。
3. 真机全新游客出生链（清数据）未采（`[OPEN]`；R208 两次为暖身份续链）。
4. 带 entitlements/TEAMID 的签名对照未做（`[OPEN]`；决定服务端是否接受裸 bundle 证明）。
5. `/r(dct)`/`/r(att)` 的 `c=10000` 无材料判别力——只有 `/cad 2success` 与 L3 可作为强判官。

## 5.1 传输层缺口（R211-B 采证后更新，[RAW]）

工厂的“新设备/新 IP/新游客”已闭环，但**传输栈归属**仍是最大差异：

| host/面 | 原生栈（R211 实测） | 协议 | pure_client 现状 |
|---|---|---|---|
| dav 注册链 | 系统 `libboringssl` | HTTP/1.1 | Shape-A 定制栈（已对拍） |
| `sensors.dewu.com/sa` | **Cronet**，约 10 s 心跳 | unknown | 走系统栈 + 生成侧遥测，**调度未对齐** |
| `du-app/dw-widget` SLS | **Cronet**，启动爆发 + 5/10 min | http/1.1 | 仅 9 面 best-effort，**无 SLS 上传、无定时** |
| `app.dewu.com` 业务 API | **Cronet** | http/1.1 | 部分走 Shape-A |
| `imagex-cdn` 图片 | **Cronet** | h2 | 媒体走 app.dewu.com 面，未按 host 分栈 |
| `app-log` | Cronet | h2 | 未实现 |
| `client-log` OSS zip | Cronet | http/1.1 | 仅 ulSwitch 配置面 |
| QUIC | 本窗口 0 业务字节（盲区 cipher/quic_migration） | — | 未实现 |

=> 工厂下一步（P3）必须做 **host→stack 映射 + 定时调度对齐 + SLS/`/sa` 请求体（CModule 原生 hook 采证后）**；否则即使 L3 证明变量成立，传输面仍是可区分的弱项。

## 6. 用法

```powershell
# 跨模板真机证明注册（单身份、无阅读 POST）
$env:PYTHONPATH="projects\得物浏览\pure_client"
.venv\Scripts\python.exe projects\得物浏览\artifacts\r210_factory_pilot\run_pilot.py --template iphone_11_n104_ios_15_8_8

# 整链单读（device-proof 臂，9 条；写入需授权）
.venv\Scripts\python.exe projects\得物浏览\artifacts\r209_device_proof\run_r209_ab.py --arm A --post <id> --count 9 --i-confirm-write-authorization
```

## 7. 文件索引

- R208 原生取证：`artifacts/r208_ios7plus_native_capture/`
- R208-B 真机证明注册：`artifacts/r208_device_backed/REPORT.md`
- mint 稳定性：`artifacts/r208_device_backed/stability/REPORT.md`
- R209 双臂执行：`artifacts/r209_device_proof/EXECUTION_LOG.md`
- R210 pilot：`artifacts/r210_factory_pilot/pilot_register_20261019_003551.json`
- 设备真相：`docs/R208_DEVICE_GROUND_TRUTH.md`
- 材料谱系：`docs/R208_LINEAGE_MATRIX.md`
