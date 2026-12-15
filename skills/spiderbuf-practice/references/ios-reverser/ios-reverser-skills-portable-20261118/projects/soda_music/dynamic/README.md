# dynamic/ —— 汽水音乐运行期取证（soda-dynamic, task-4）

结论与已证/未证清单见 **[docs/DYNAMIC_20261021.md](../docs/DYNAMIC_20261021.md)**。
本目录放：probe 驱动、hook JS、原始事件流、内存 dump 提炼证据、设备配置导出、静态辅助工具。

## 目录

```
dynamic/
├── dyn_run.py                 # probe 驱动（spawn/attach + 魔改 27045 + events.jsonl）
├── dyn_probe1.js              # 静态候选函数 + MSSDK getFeatureHash + 解码器 + 内存扫 medusa/helios
├── dyn_probe2b.js             # 安全头 block(setter/invoke) + 97 解码器 + 表结构
├── dyn_probe3.js              # TTHttpTaskChromium ObjC 层（filters/headerCallback）——已证伪
├── dyn_probe4.js              # 配置表完整 dump + ObjC 头写入/base64 候选
├── dyn_probe5.js              # MemoryAccessMonitor 抓配置表读取方（one-shot，0 命中）
├── dyn_probe6.js              # TTNetworkManager request/response filter 注册与调用
├── dyn_probe7.js              # filter 身份/参数 + mssdk_setting/client_key/gfCore
├── runs/<ts>_<name>/          # 每轮原始证据：meta.json / events.jsonl / js_errors.log
│   ├── 20261021_205955_probe1
│   ├── 20261021_210138_probe2        # 失败留档：`hexdump` 与 Frida 预置全局名冲突 → 脚本未装载，0 事件
│   ├── 20261021_210259_probe2b
│   ├── 20261021_210928_probe3
│   ├── 20261021_211117_probe4
│   ├── 20261021_211316_probe5
│   ├── 20261021_211422_probe6
│   └── 20261021_211541_probe7
├── evidence/
│   ├── runtime_config_table.hex       # 运行期签名头配置表原始 dump（768B, hit-0x100）
│   └── runtime_config_table.md        # 偏移/可打印串/尾部 8×16B key/hexdump
├── device_ms_files/                   # 设备 MSSDK/TTNet 配置只读导出（24 文件 + MANIFEST.md）
├── decoder_funcs.txt                  # devirt 的 97 个 MSSDK 字符串解码器 VA 列表
├── dyn_events.py                      # 按 tag 过滤打印 events.jsonl
├── dyn_hexview.py                     # 把 dump hex 还原成带偏移 hexdump
├── dyn_flows_headers.py               # 抓包签名头分布/形态（x-medusa 前缀、helios 长度等）
├── dyn_table_evidence.py              # 从 probe4 事件重建 evidence/runtime_config_table.*
├── dyn_export.py                      # 只读导出设备 .iphonems/tt_net_config 并生成 MANIFEST
├── dyn_compare_keys.py                # 运行期表 tail key vs .mss_64750e04 比对（0/31）
├── dyn_probe_static.py                # VA↔fileoff、反汇编、字符串搜索
├── dyn_func_strings.py                # 反汇编函数并解析 adrp+add 指向的字符串（头名表解析）
├── dyn_func_of.py                     # VA → 函数入口（function_starts.bin）+ 引用字符串
├── dyn_xref.py / dyn_xref2.py         # adrp+add / adrp+ldr / 数据指针 交叉引用
├── dyn_fixup.py                       # chained-fixup 指针解析（selref/classref 槽）
├── dyn_objc_find.py                   # objc_classes.json.gz 查类/selector/IMP
├── dyn_sel_xref.py                    # selector 的 selref 槽位 xref
├── dyn_find_enc.py                    # V1_ror / V3_lcg 加密字面量定向形态扫描
└── dyn_device_grep*.sh / dyn_device_ms_files.sh   # 设备侧只读排查脚本（sh over SSH）
```

## 常用命令

```powershell
# 单轮 probe（每次 spawn 一次；结果显示在 runs/<ts>_<name>/）
.\.venv\Scripts\python.exe projects\soda_music\dynamic\dyn_run.py `
  --spawn --js projects\soda_music\dynamic\dyn_probe7.js --duration 45 --outname probe7

# 看某轮事件（tag 可逗号分隔；第三参为条数上限）
.\.venv\Scripts\python.exe projects\soda_music\dynamic\dyn_events.py 20261021_211541_probe7 "filt_in,filt_out,filter_block" 20 1200

# 还原内存 dump
.\.venv\Scripts\python.exe projects\soda_music\dynamic\dyn_hexview.py 20261021_211117_probe4 table_dump

# 抓包头分布
.\.venv\Scripts\python.exe projects\soda_music\dynamic\dyn_flows_headers.py

# 设备配置导出 + key 比对
.\.venv\Scripts\python.exe projects\soda_music\dynamic\dyn_export.py
.\.venv\Scripts\python.exe projects\soda_music\dynamic\dyn_compare_keys.py
```

## 约束（本任务执行时遵守）

- 只连魔改 27045（`frida_conn.get_device()`），禁 `get_usb_device`/27042；每轮单次 spawn。
- 无 ObjC bridge：全程 `Interceptor.attach` 直接 IMP + `sel_registerName`/`objc_msgSend` NativeFunction + 手读 fp 链；未用 `Thread.backtrace`/`ObjC.classes`。
- 只做观测：不修改返回值、不注入业务请求、不点击业务按钮；未重装/清数据/改代理。
- 设备侧只读：`grep/find/od` + `scp` 导出（未修改容器文件）。
