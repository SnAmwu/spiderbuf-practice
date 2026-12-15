# tools/proto_client —— PDD 8.28.0 风控材料离线复现/拟合工具

> 本 README 只描述 **`risk_*` 风控材料工具**。同目录下的 TLS/H2 客户端
> （`clienthello.py`/`h2client.py`/`tls13.py`/`transport.py`/`headers.py`/`run_get.py`/
> `selftest_tls_local.py`/`verify_clienthello.py`/`extract_h2_profile.py`/`go/`）属于**另一条工作线**，
> 未在此描述、也未改动；两套文件互不 import。

配套文档：`projects/pdd/docs/ALGO_RISK.md`（结论、证据等级、候选与判别实验）。
RVA 基准 `__TEXT` vmaddr `0x100000000`，**仅对 build `202610181455`**（sha256 前缀 `1a7428ea6d3d2141`）。

| 文件 | 作用 | 状态 |
|---|---|---|
| `risk_common.py` | 共用常量（te.gif 固定 key、标准 base64 表）、**Darwin Park–Miller `rand()` 复现**（真机 125/125）、`builder_materials()`、抓包样本加载 | 稳定 |
| `risk_te.py` | **te.gif 应用层加密**：AES-128-GCM 加/解密 + gzip 形态 + 逐字节校验 | **① 已还原，55/55** |
| `risk_meta_cipher.py` | TMPddId `{"key","data"}`：**`build_data()` = `data` 字段 ① 已定稿**（AES-128-CBC(K=rand32[:16], IV=0, PKCS#7)，逐字节）；`key` 编码层 ①（`key=base64(key_src)`）、生成层 ② + `fit_from_trace` | data ① / key 编码 ①、生成 ② |
| `risk_key_resolve.py` | **key 定稿器**：从 min hook trace 取 `b64_src` 128B/496B → 验证 `b64(key_src)==json.key`；对 key_src 与 table/rand 材料做穷举关系检验（含 AES 模式/置换/XOR 掩码/替换）→ `key_resolve_report.json` | key 编码 ① / 生成 ② |
| `risk_trace_fit.py` | **真机 trace 拟合器**：rand 模型自检（125/125）/ builder 逐字节 / 链路互证 / 跨 run seed 扫描 → `artifacts/algo_risk/trace_fit_report*.json` | 稳定 |
| `risk_antitoken.py` | anti-token：形态分析（`1ac`+64b64）、head mark 常量、候选组装、trace 拟合判定（兼容 full v2 / min v2.1 / min2 事件名；自动收集 `1ac…` wire 字符串） | ② 未还原（非首页必需；见 docs §2.5/2.6） |
| `risk_static_probe.py` | 静态探针：把混淆器的**寄存器搬运 thunk** 归约成可读语义（如 `w3=2`）、批量注解反汇编、常量表与标准算法逐字节比对 | 稳定 |
| `risk_hook_dryrun.js` | Node 假 Frida 环境下的 hook 逻辑 dry-run：默认测 v2（39 点）；`HOOK_JS=...min.js` 测 v2.1（16 点）；`HOOK_JS=...min2.js` 测 v2.2（17 点，含 AMMCmt wire 单点断言） | 稳定（三版全绿） |
| `pmm_proto.py` | **APM pmm protobuf wire 自实现**（varint/len/fixed、嵌套 message、map entry、无损重编码）+ schema 归纳 + 新画像生成；CLI `samples/explore/schema/verify` | **① 纯算（58/58 逐字节）** |
| `telemetry_pure.py` | **埋点纯算生成器**：te.gif 事件 form（29 字段 schema）/ t.gif 事件块 form + sctk 解析与公式生成 / pmm 新画像 + gzip；schema/taxonomy 导出 | te/pmm ①；t.gif sctk 输入 ②③ 冻结 |
| `scripts/verify_telemetry_pure.py`（在 `projects/pdd/scripts/`） | **埋点统一判官**：pmm 58/58、te.gif 55/55、t.gif 21 body/480 事件块；产出 `artifacts/algo_telemetry/**` | 稳定（PASS） |

> hook 脚本在 `projects/pdd/hooks/`：`proto_trace_risk.js`（v2 全量，冷启动会崩，仅 attach 用）、
> `proto_trace_risk_min.js`（v2.1 最小冷启动，有 responds 读取 bug）、
> `proto_trace_risk_min2.js`（**v2.2 推荐：修复对象读取 + AMMCmt wire 单点**）。runner 用 `--hook <path>` 指定。

常用命令（在仓库根目录）：

```powershell
$env:PYTHONIOENCODING='utf-8'
# te.gif：解密 + 重加密逐字节（55/55）
.\.venv\Scripts\python.exe projects\pdd\tools\proto_client\risk_te.py --verify
# 结构分析
.\.venv\Scripts\python.exe projects\pdd\tools\proto_client\risk_antitoken.py --analyze
.\.venv\Scripts\python.exe projects\pdd\tools\proto_client\risk_meta_cipher.py --analyze
# 真机 trace 拟合（rand 模型 / data 逐字节 / 链路 / 跨 run）
.\.venv\Scripts\python.exe projects\pdd\tools\proto_client\risk_trace_fit.py `
    --trace projects\pdd\artifacts\proto_trace\risk_trace_20261021_173840.jsonl `
    --out projects\pdd\artifacts\algo_risk\trace_fit_report.json
# 静态探针（重算 thunk/常量/反汇编 → artifacts/algo_risk/static_probe.json）
.\.venv\Scripts\python.exe projects\pdd\tools\proto_client\risk_static_probe.py `
    --out projects\pdd\artifacts\algo_risk\static_probe.json
# hook 逻辑 dry-run（需要 Node；改 hook 后必跑）
node projects/pdd/tools/proto_client/risk_hook_dryrun.js
# trace 拟合（旧接口）
.\.venv\Scripts\python.exe projects\pdd\tools\proto_client\risk_meta_cipher.py --fit projects\pdd\artifacts\proto_trace\risk_trace_<ts>.jsonl
.\.venv\Scripts\python.exe projects\pdd\tools\proto_client\risk_antitoken.py --fit projects\pdd\artifacts\proto_trace\risk_trace_<ts>.jsonl
```

边界：全部只读本地工件；不连设备、不发请求、不重放抓包。设备侧取证由
`hooks/proto_trace_risk.js` + `scripts/run_risk_trace.py` 在 Lead 侧一次性执行。
