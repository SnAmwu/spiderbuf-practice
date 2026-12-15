# Gorgon native_sign CFF 摘要（离线）

日期: 2026-07-15
来源: `ipa/AutoMobile.decrypted` + Capstone（**非** Hex-Rays）
VA: `0x10ea81374` / RVA `0xea81374` / fileoff `0xea81374` 段内

## 0. IDA MCP 状态

| 项 | 结果 |
|---|---|
| AutoMobile IDA 进程 | 在（`-A` 打开 `AutoMobile.decrypted`，pid 见本机） |
| `list_instances` | 仅 freshippo `libsgmiddletierso` @ `:13337` |
| `:13338` | 偶发 Listen 但 TCP 超时 / `select_instance` unreachable |
| Hex-Rays decompile | **本轮不可用** → 本文件用离线 ADRP/BL/常量摘要 |

## 1. 判定：OLLVM 风格 CFF

证据：

1. 序言装入多枚 **32-bit 状态常量**（典型 dispatcher key），非业务明文常量布局。
2. 扫描窗口内大量 `cmp/b.cond/cbz` + 间接 `blr`/`br`，直线业务流被打散。
3. Stalker 热点 `0xeaea450`/`0xeaea4a8` 被 `native_sign` 反复 BL（allocator/间接跳垫），非密码叶子。

### 1.1 序言状态常量（前 ~80 条内 mov/movk）

| VA | 值 | 备注 |
|---|---|---|
| `0x10ea8139c` | `0xa443669a` | w24 种子/状态（文档已钉） |
| `0x10ea813c8` | `0x8f906203` |  |
| `0x10ea813d0` | `0xdfbc4b5a` |  |
| `0x10ea813d8` | `0x03e753cc` |  |
| `0x10ea813e0` | `0x135e7086` |  |
| `0x10ea813e8` | `0x22da2a98` |  |
| `0x10ea813f8` | `0x00040400` |  |
| `0x10ea81408` | `0x0a021040` |  |
| `0x10ea8141c` | `0x0a061440` |  |
| `0x10ea81434` | `0x01010104` |  |
| `0x10ea81440` | `0xf4bb8d04` |  |
| `0x10ea81458` | `0x296b2799` |  |
| `0x10ea81460` | `0x3a165db9` |  |
| `0x10ea81468` | `0x8f906203` |  |
| `0x10ea8147c` | `0xce9370e8` |  |

### 1.2 序言反汇编（前 48 条）

```
  0x10ea81374: sub sp, sp, #0xc0
  0x10ea81378: stp x28, x27, [sp, #0x60]
  0x10ea8137c: stp x26, x25, [sp, #0x70]
  0x10ea81380: stp x24, x23, [sp, #0x80]
  0x10ea81384: stp x22, x21, [sp, #0x90]
  0x10ea81388: stp x20, x19, [sp, #0xa0]
  0x10ea8138c: stp x29, x30, [sp, #0xb0]
  0x10ea81390: add x29, sp, #0xb0
  0x10ea81394: stp x1, x2, [sp, #0x10]
  0x10ea81398: mov x21, x8
  0x10ea8139c: mov w24, #0x669a
  0x10ea813a0: movk w24, #0xa443, lsl #16
  0x10ea813a4: str x0, [sp, #0x58]
  0x10ea813a8: ldr x8, [sp, #0x58]
  0x10ea813ac: ldr x8, [x8, #0x48]
  0x10ea813b0: adrp x9, #0x114661000
  0x10ea813b4: add x9, x9, #0x810
  0x10ea813b8: stp x9, x8, [sp, #0x40]
  0x10ea813bc: add x0, x8, #8
  0x10ea813c0: bl #0x111245320
  0x10ea813c4: str w0, [sp, #0x50]
  0x10ea813c8: mov w25, #0x6203
  0x10ea813cc: movk w25, #0x8f90, lsl #16
  0x10ea813d0: mov w26, #0x4b5a
  0x10ea813d4: movk w26, #0xdfbc, lsl #16
  0x10ea813d8: mov w27, #0x53cc
  0x10ea813dc: movk w27, #0x3e7, lsl #16
  0x10ea813e0: mov w28, #0x7086
  0x10ea813e4: movk w28, #0x135e, lsl #16
  0x10ea813e8: mov w23, #0x2a98
  0x10ea813ec: movk w23, #0x22da, lsl #16
  0x10ea813f0: adr x8, #0x10ea81374
  0x10ea813f4: nop 
  0x10ea813f8: mov x9, #0x400
  0x10ea813fc: movk x9, #4, lsl #16
  0x10ea81400: movk x9, #0x104, lsl #32
  0x10ea81404: and x9, x8, x9
  0x10ea81408: mov x10, #0x1040
  0x10ea8140c: movk x10, #0xa02, lsl #16
  0x10ea81410: movk x10, #0x6040, lsl #32
  0x10ea81414: movk x10, #0xa0, lsl #48
  0x10ea81418: orn x8, x10, x8
  0x10ea8141c: mov x10, #0x1440
  0x10ea81420: movk x10, #0xa06, lsl #16
  0x10ea81424: movk x10, #0x6144, lsl #32
  0x10ea81428: movk x10, #0xa0, lsl #48
  0x10ea8142c: and x8, x8, x10
  0x10ea81430: add x8, x8, x9
```

## 2. 扫描统计（2500 条指令）

| 指标 | 计数 |
|---|---|
| `bl` 唯一目标 | 70 |
| `bl` 总次数 | 182 |
| `blr` | 61 |
| `br` | 4 |
| cmp-ish (w*) | 26 |
| 条件/cbz 跳 | 67 |
| `adrp` | 34 |

### 2.1 Top BL 目标（同函数窗口内）

| 次数 | 目标 VA | RVA | 先验标签 |
|---|---|---|---|
| 18 | `0x10ea6c624` | `0xea6c624` | 近邻 |
| 13 | `0x111241c78` | `0x11241c78` |  |
| 13 | `0x10eaea450` | `0xeaea450` | Stalker 热点 / allocator-ish |
| 13 | `0x10eaea4a8` | `0xeaea4a8` | Stalker 热点 / 配对 |
| 8 | `0x10eadb504` | `0xeadb504` |  |
| 7 | `0x11124124c` | `0x1124124c` |  |
| 6 | `0x10ea7d030` | `0xea7d030` | 近邻 |
| 6 | `0x10ea6c5b8` | `0xea6c5b8` |  |
| 6 | `0x111241210` | `0x11241210` |  |
| 6 | `0x111241c30` | `0x11241c30` |  |
| 5 | `0x10eb41cbc` | `0xeb41cbc` |  |
| 4 | `0x10eacf5dc` | `0xeacf5dc` | native_sign 近邻 helper |
| 4 | `0x10eb41d94` | `0xeb41d94` |  |
| 3 | `0x111245320` | `0x11245320` | 外部（可能 runtime/lock） |
| 3 | `0x10eb4da70` | `0xeb4da70` | 近邻 |
| 3 | `0x10eaaaa1c` | `0xeaaaa1c` | ascii/hex 路径附近（见 gorgon_io） |
| 3 | `0x10eaaabd0` | `0xeaaabd0` |  |
| 2 | `0x10ea82b3c` | `0xea82b3c` |  |
| 2 | `0x10ea82ac8` | `0xea82ac8` |  |
| 2 | `0x10ea82c30` | `0xea82c30` |  |
| 2 | `0x10ea6c6bc` | `0xea6c6bc` |  |
| 2 | `0x10ea824bc` | `0xea824bc` |  |
| 2 | `0x10ea81b28` | `0xea81b28` |  |
| 2 | `0x10ea82a40` | `0xea82a40` |  |
| 2 | `0x10ea7f9a8` | `0xea7f9a8` |  |

### 2.2 前若干 ADRP

- `0x10ea813b0: x9, #0x114661000`
- `0x10ea81558: x8, #0x118e02000`
- `0x10ea81640: x9, #0x114661000`
- `0x10ea81798: x8, #0x118e02000`
- `0x10ea81894: x9, #0x114661000`
- `0x10ea81940: x8, #0x119005000`
- `0x10ea819a0: x0, #0x119005000`
- `0x10ea819dc: x0, #0x119005000`
- `0x10ea81a80: x9, #0x110e9f000`
- `0x10ea81ce4: x19, #0x119005000`
- `0x10ea81cf4: x0, #0x11168d000`
- `0x10ea81cfc: x1, #0x119005000`
- `0x10ea81d04: x2, #0x11168d000`
- `0x10ea81dbc: x1, #0x119005000`
- `0x10ea81e70: x1, #0x111875000`
- `0x10ea81ea0: x1, #0x111875000`

## 3. 与 ct20 的关系（当前）

- CFF 外壳本身**不**直接给出 RC4/AES 公式；需要把 **handler 块**从 dispatcher 中抠出。
- 动态侧：memcpy/memmove ≤512 **未见** kBE 明文 / bin26（见 `GORGON_ORACLE_FIT.md`）。
- **Stalker.transform 写采样已证伪为可走路径**：会 `script has been destroyed`（见 `SIGN_PURE_IOS.md` §2.6）。
- **Interceptor-only** 已通：`artifacts/gorgon_stalk_20260715_160458.json`（`ok:true`，有 20B 写事件 + ascii52；ct20 仍未以 bin26 出现）。
- Hex-Rays 恢复后：对本 VA 做 `decompile`，按 state const 标 dispatcher，逐 handler 语义化。

## 4. 复现

```powershell
.\.venv\Scripts\python.exe projects\dongchedi\scripts\analyze_native_sign_cff.py
.\.venv\Scripts\python.exe projects\dongchedi\scripts\disasm_native_sign.py
```

---
生成脚本: `scripts/analyze_native_sign_cff.py`
