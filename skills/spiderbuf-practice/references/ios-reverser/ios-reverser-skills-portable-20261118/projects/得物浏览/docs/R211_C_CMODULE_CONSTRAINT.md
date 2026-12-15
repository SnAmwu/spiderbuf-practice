# R211-C CModule 上机实测：静态数据段不可用（关键约束）

> 时间：2026-10-19 01:48–01:58。设备：7 Plus / 15.8.8；App PID 6905 全程未崩溃。
> 证据目录：`artifacts/r211_transport/cmodule/captures/run_20261019_014839`、`run_20261019_015001`、`run_20261019_015058`、`run_20261019_015203`。

## 1. 结论（[RAW]）

**本机魔改 Frida agent 的 CModule 只能执行代码，静态数据符号（`static int` / `static struct` / 静态数组）读写会触发 access violation。**

最小复现（attach 到 DUApp，不挂任何 hook）：

```js
var cm = new CModule("static int g_x; int setx(int v){ g_x=v; return g_x; } int getx(void){ return g_x; }");
new NativeFunction(cm.setx,'int',['int'])(1234);
// → Error: access violation accessing 0x12ed400a8
```

=> `cronet_probe.c` 里 `g_cfg`、`g_ticks`、`g_buf_ring[]`、`g_li_ring[]`、各类计数器等**静态/全局状态全部不可用**；R211-C 当前实现无法按原设计上机。

## 2. 已排除的其它原因（逐项实测）

| 现象 | 根因 | 修复 |
|---|---|---|
| `js-error expected a pointer @:259` | 本机 `writePointer(null)` 抛错 | 空指针改 `writeU64(uint64(0))` |
| `cmodule_init_rc = -2`（magic 不匹配） | `writeU64(0x5243…)` 传 JS number 丢 64 位精度 | 改 `writeU64(uint64('0x52433231434d4f44'))` |
| `missing_ptrs` 全是 LoadInfo getter | 本机无 `Module.enumerateExports`，RVA 表缺 13 个 getter | 从 `_offline/cronet_abi.json` 补 RVA |
| `access violation @line281 (cmod_init)` | magic 校验通过后执行 `g_cfg = cfg` → **写静态数据段失败** | 见 §3 设计变更 |
| phase=none 仍 drain 报错 | 未检查 `init_rc` | 定时器加 `init_rc===0` 门 |

> 上述 4 个 JS 侧修复已写入 `hooks/hook_cmodule.js`（SHA 变化），但**静态数据限制无法在 JS 层绕过**。

## 3. 必须的设计变更：状态指针化（v2）

C 侧改为**无静态状态**：所有状态由 JS `Memory.alloc` 分配，C 函数显式接收 `struct cmod_state *st`。

- `struct cmod_state` 内含 cfg 快照、ring 数组（`buf_ring/li_ring/io_ring`）、计数器、句柄；
- 所有导出函数改为 `cmod_xxx(struct cmod_state *st, ...)`；
- JS 在 `initCModule()` 里 `Memory.alloc(STATE_SIZE)`（并在同脚本生命周期内持有），把指针传给每次 C 调用；
- C 里禁止任何 `static` 变量；必要常量用 `#define`/局部；
- ring 内存也由 JS 分配（`Memory.alloc(N)`），C 只写指针。
- 验收：先跑 statics 最小测试确认已无静态依赖，再 P0（compile+init_rc=0），再按 phase=A/B/C。

## 4. 影响与排期

- 05:40 的 R211-C 上机计划**必须改为 cmodule_v2**；原版只保留为“JS 修复+约束证据”。
- 重写与离线校验（pycparser/node/dry-run）可立即离线进行；上机仍等 R209 05:35 判官后 Lead 批准。
- R212（出生链）使用 `hook_r208.js`，不依赖 CModule，**不受影响**，可保持 06:10 计划。

## 5. P0（v2）上机结果（2026-10-19 01:59–02:00，[RAW]）

证据：`artifacts/r211_transport/cmodule_v2/captures/run_20261019_015948/`。

**静态数据段修复成立**：

```text
cmodule_compiled = true
cmodule_ready    = true
cmodule_init_rc  = 0          ← v1 是 -2，v2 通过
cmodule_state_size = 304
resolved_ptrs = 15/15（buf_size/buf_data/get_loadinfo + 12 LoadInfo getter）
missing_ptrs = []
rva_table = 28
App alive = true（PID 6905），crash_diff = []
```

**但 phase=none 仍有 136 条 hook_err**：`drain_buffers` / `probe_loadinfo` / `drain_loadinfo` 定时器报 `access violation`（`js_error @line606`）。说明 phase=0 时 JS 侧仍启动了 drain 定时器/访问 ring 状态；P0 验收应改为：

- phase=none：**0 timer、0 C 状态调用、hook_err=0、js_error=0**；
- 单次修复后再上机（重建 dry-run 断言“phase none ⇒ 0 timers”）。
- phase>0 的 A/B/C：需确认 ring 指针在 state 中正确落位（C init 是否写入 4 个 ring 指针、JS 偏移是否一致），否则会出现同类访问违规。

## 6. 阶段 A 验证（2026-10-19 02:17–02:19，[RAW]）

修复后（unload 去 pin、Buffer getter+callback 双路径、ring 指针由 C init 写入）连续验证：

- **P0**（02:15:27）：`compiled=true / init_rc=0 / ready=true / timers_started=0 / hook_err=0 / js_error=0 / unload_ok / detach_ok`，全绿。
- **A（idle warm 90s）**：Cronet 9 响应、`buf_get_size=9 / buf_get_data=0 / cm_buf_count=0` → 心跳 ACK 未被 App 读取（只 GetSize 后丢弃），属正常。
- **A（foreground launch 后 90s）**：Cronet **17 响应**（h2 1 / http1.1 6 / unknown 10）、**cm_buf_count=1**（`app-log.dewu.com`，32 KiB，trunc=1、head 已入 ring）；`buf_get_size=18`、`buf_get_data=0`、`buf_dedup=1`、`buf_warn=17`。

**结论**：Buffer 捕获已工作（经 callback 附加路径；C 侧直接调用 GetData 不经过 JS hook，故 JS 计数 0 属正常）。A 判据应修正为：`cm_buf_count≥1` 且 size/head 合理、`hookErr=0`、`unload_ok/detach_ok`、App alive；`buf_get_data>0` 不作为硬条件。

证据：`cmodule_v2/captures/run_20261019_021527`（idle）、`run_20261019_021731`（foreground，cm_buf=1）。
