# docs/vm —— TikTok TVM 逆向专题

## 入口

- `VM_CTX_MAP.md`：**tk_ctx 快照专题**（设备端 `mcbase+0x3970000` 1KB 采样 = `__DATA.LazyRegData`
  dyld rebase 静态表的判定、偏移地图、token/计数器/delta 交叉关联与仿真初始状态候选；
  工具 `../../scripts/tk_vm_ctx_map.py`，产物 `../../artifacts/vm_re/ctx_correlation.json`）。
  其中 §12 给出对本文档 `ctx+0x740/0x960` 读法的反向约束。
- `VM_HANDLER_CENSUS.md`：**handler 普查/对账**（opcode→handler→site 清单、216 分发点全字段、thunk 池块表、
  h22 活对象 code ptr 鉴定、{u32,0x0a} 关联判定）。字段命名与 unicorn 侧对齐（pc/opcode/handler/site）；
  产物 `../../artifacts/vm_re/handler_census.json` / `handler_xcheck.json` / `h22_ident.json`。
- `VM_OPCODE_HANDLERS.md`：**主文档（opcode/handler 专题）**。r327 64B 片段的全库精确搜索、0x25FFD170 语义修正、
  opcode 提取表达式、216 个分发点普查（Core-A/B 双内核）、表结构候选（`ctx+0x740/0x960` 实例表、
  静态 0x3960xxx 表族、9×u64 描述符族、0x3977828 巨型地址表[语义未定]）、代码块池坐标与剩余缺口。
  §4.2(a)/§8 已按 `VM_CTX_MAP.md` §12 的证据校正 ctx 读法。

## 目录性质

本目录与 `artifacts/vm_re/` 均为**两个并行离线专题共用**（opcode/handler 与 ctx/相关性），
两专题文件互不覆盖；各自入口如上两条，产物清单见 `../../artifacts/vm_re/README.md`。

## 依赖

- 二进制：`artifacts/vm_re/MusicallyCore`（545,603,280 B，与 `artifacts/stage/swiftMetalIO.app` 内同名文件同源）。
- 数据集：`artifacts/r327_dataset.json`、`artifacts/r327_single_*.json`（r327 单钩 prod_fn 记录）。
- 脚本：`scripts/tk_vm_*.py` + 项目 `.venv`（capstone 5.0.7、numpy 2.5.1）。

## 用法

```bash
cd projects/tiktok
.venv 下的 python scripts/tk_vm_frag_scan.py          # 片段搜索
.venv 下的 python scripts/tk_vm_dispatch_census.py     # 分发尾普查
.venv 下的 python scripts/tk_vm_dump_key.py            # 关键区域反汇编导出
```

## 边界

- 本专题**全程离线**，不连接设备、不修改任何样本；`vm_re/` 下产物均为只读分析结果，且**两专题互不覆盖**。
- 结论分档 **[实测]/[推断]/[未知]**；`row` 选择器、`frame_key`、实例表本体均为**运行期值**，
  在补齐之前不得把"opcode → handler 具体地址"当作事实使用。ctx 归属（非 base+0x3970000）以 `VM_CTX_MAP.md` §12 为准。
- 上游背景与观测口径见 `../ARGUS_LIVE_CAPTURE_20261013.md` 第六/九/二十一节与 `../VM_PROGRESS.md`。
