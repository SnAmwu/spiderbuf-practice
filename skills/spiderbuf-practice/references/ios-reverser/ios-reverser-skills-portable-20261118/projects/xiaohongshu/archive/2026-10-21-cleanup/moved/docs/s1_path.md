# x-mini-s1 路径笔记

## 流水线（已验证）

1. **`discover!0x2812c80`**：把 5 段拼成 P1（段间 `0x0a`）
   - METHOD / path / query / SHA256(body).hex / mua_full
2. **`discover!0x982d20`**：CFF 组装器 → 62B 二进制
3. **`memcpy` @`0x983160`**：`dst = buf+5`，`src = 01||pay56`（57B），`hdr5 = BE_u16(counter)||00 00 00`
4. **`discover!0x91d780`**：自研 Base64（`a4=0x3e`）
5. **dict-set / `setValue:forHTTPHeaderField:`** → `x-mini-s1`

## 62B 布局

| offset | 长度 | 含义 |
|--------|------|------|
| 0 | 2 | BE counter（会话内 +1） |
| 2 | 4 | magic `00 00 00 01` |
| 6 | 56 | opaque payload（白盒输出） |

## 抓包

- `capture/s1_preimage.json`：join5 ≡ P1，pack57 ≡ header raw
- `capture/s1_asm.json`：hdr5/`fn91d780` dump3 对拍

## 下一步

逆向 `0x982d20` / `0x933a38` 链中 **P1 → pay56**（设备密钥/counter 注入点），接入 `xhs_sign.compute_s1_payload`，去掉 `S1_COEFFS`。

## Oracle（采集用，非终交付）

- 函数 `0x982d20(p1, len, out, 0x78, &out_len)` → out 为 **84B base64**（含 `=`），`out_len=84`
- 全局计数器：`discover+0x1456c580`（`ldar` @`0x983910`）；每次签名后 +1
- 同 `(P1, counter)` 在无并发下可复现（`capture/s1_rpc.json` / `s1_rpc_det.json`）
- Hook：`hooks/agent/s1_rpc.js`，跑 `scripts/run_s1_rpc.py`

## 白盒核心（铁证）

- **全程无** `CCHmac` / `CC_SHA256` / `CCCrypt`（tihalo 自研 SHA256 @`0x92*`）
- 摘要（`0x92fd54` → final `0x92fb64`）铁证：
  ```
  digest32 = SHA256( P1 || LE_u32(counter) )
  ```
  （len = len(P1)+4；`capture/s1_hashprobe.json` 对拍）
- `0x933a38(ctx, 0, p1, p1_len, out57, 57)`：空缓冲 → `01||pay56`（in-place）
- Base64：`0x91d780`；计数器 `+0x1456c580`

## digest → pay56（进行中）

- 路径命中 **XVM**：拷贝字串 `xvm_dycall_ex_0001`（BT `0x9797b8` / `0x981668`）；相关符号簇 `@0x1542b147`（`xvm_dycall_im_*` / `get_cur_time` / `rand` / `_dyld_image_count`）
- 打包前 `memcpy/memmove(57)` @`0x93a5b4` → `@0x983164`
- 早期 ASCII-hex 两串疑为并发噪声，干净 RPC 下未再复现
- `capture/s1_cpytrace.json`

下一刀：跟 XVM `dycall` 入参（`digest32` 如何喂入）或抽 bytecode 离线跑 → `pay56`。

## XVM / WASM 侦察（2026-07-14）

- 主二进制 **无** `\0asm\x01\x00\x00\x00`；`xvm_dycall_ex_*` / `__wasm_call_ctors` **不在文件明文**（仅运行时堆上出现）
- 静态符号簇仍在 `@0x1542b147`：`xvm_dycall_im_*` / WASI / `load failed` / Emscripten 风 `STACKTOP`
- 签名期 `strcmp("__wasm_call_ctors","xvm_dycall_ex_0001")` 铁证；导出名在 **512MB** `rw-` 匿名映射（`0x280000000`），旁路有 **XOR 0xAB** 孪生串
- 导出名表为 `{…, name*, xor*, len}` 链，能见到 `memory` / `free` / `xvm_dycall_im_000*` 等；**名表页内无 wasm magic**（可能 AOT 后丢掉 bytecode，或加载瞬间才有）
- 脚本：`scripts/run_s1_wasm_dump.py` / `run_s1_wasm_probe.py` / `run_s1_wasm_deref.py` / `run_s1_wasm_memcpy.py`
- 下一刀：spawn 挂起期 `memcpy`/`memmove` 抓 magic；或跟 host export 调用桩（`xvm_dycall_ex_0001` 命中后的原生入口）反汇编入参（digest32/ctx）

### dig → XVM（续）

- `0x933a38` 内部顺序：先入 ctx/P1 → **再** `0x92fb64` 出 dig → `strcmp(xvm_dycall_ex_0001)` → 出 `01||pay56`
- dig 状态区：`len=P1_len` + **LE u32 字序** digest（非 hex 字符串）
- dig BT：`0x92fdf0 ← 0x93937c(CFF) ← … ← 0x933af4`
- 真函数：`0x986ac8` → `0x978a94` 返回稳定 VM 句柄（如 `0x11b8af9a0`，头与历史 `vm9791e0` 一致）；`0x9791e0` 单次签名可 >1000 次
- 产物：`capture/s1_dig_consumer.json`、`capture/s1_postdig.json`
- 下一刀：在 `0x978a94` 返回的 module/exec_env 上找 **linear memory**，扫 LE-digest / dig 指针；或对 `xvm_dycall_ex_0001` 调用点做有限 Stalker

### 采集纪律（踩坑）

- **禁止** 在签名热路径长期 `Interceptor.attach(0x978a94)`（上千次/签 → 卡死）；签名后再 `NativeFunction(0x978a94)` 也会卡死
- `0x986ac8` 很少调用，可 latch `x20`；`x20` 首指针常不可扫（稀疏页）
- dig 之后 **无** `memcpy/memmove(32)` 搬运 dig（`s1_dig_memcpy.json` hits=0）→ 更可能寄存器/内联写入 WASM 栈
- 下一刀：dig `onLeave` 起短窗 Stalker（只记 `blr`/`br` 目标），或 hook WASM 内存 `store` 封装

### dig 后 Stalker（已跑）

- `capture/s1_dig_stalk.json`：dig 后热路径命中 **WASM 解释器**
  - `0x9485b0` = **LEB128 读变长整数**（标准 wasm decoder 形态）
  - `0x94324c` = `br x11` opcode 分发；`0x944b14` 调 helper
- `0x9485b0` 在 dig 后首击 dump：`binary_analysis/s1_xvm_bytecode.bin`（8KB）
  - **magic ≠ `\0asm`**：`80808080004ca006...`（LEB 流/自研编码）
  - `capture/s1_leb.json`
- 下一刀：识别该 bytecode 流格式（是否加密 wasm 体 / 自研 ISA）；对齐 dig 入参与 `ex_0001` 导出调用；离线解释出 56B

### bytecode 形态（已拆头）

- 现 dump **64KB**：同头 `80808080 00 4c a006...`；`decode_s1_bytecode.py` → `capture/s1_bytecode_tokens.json`
- LEB 流前几项：`0, 76, 800, 89889, 23, 0, 102, 5, 830...`
- 低频字节直方图主导：**102(0x66), 6, 76(0x4c), 0, 101(0x65), 64(0x40)** — **非**标准 wasm 单字节 opcode 分布（无 `0x0b end` / `0x41 i32.const`）
- 禁止再 hot-hook `0x958548`（与 `0x978a94` 同病：插桩即拖死）
- 下一刀：静态还原 `0x94324c` 分发表（opcode→handler）；挖 dig 进 VM 栈/locals 的 store；LEB 解释器离线跑 `ex_0001`

### 解释器分发（静态铁证）

```
; loop @0x943200
ldrb w26, [x24], #1          ; fetch opcode
cmp  w26, #0xff              ; 0xff = stop/sentinel
ldrh w8,  [x15, x26, lsl #1] ; u16 map @ VA 0x1155fb7c8 (file 0x14d437c8)
adr  x11, #0x943200
add  x11, x11, x8, lsl #2    ; handler = 0x943200 + map[op]*4
br   x11                     ; @0x94324c
```

- **ADRP 坑**：用 file-offset 当地址时会落到 `__PAGEZERO`；正确 TEXT 基址 `0x100000000` → 表 VA `0x1155fb7c8`
- 产物：`capture/s1_opcode_table.json`、`capture/s1_opcode_semantics.json`、`scripts/analyze_s1_opcodes.py`
- 高频 op（file 入口，与 dig-stalk 热 `br` 目标一致）：
  - `0x66 → 0x943f64`：**local.get**（imm i8；MSB→f64 else i32）；locals `@[sp,#0x48]`；栈 `x28` **向上**涨
  - `0x58 → 0x943f48`：i32.add
  - `0x4c → 0x943ee8`：带 imm 的读（符号扩展）
  - `0x06 → 0x9436f8`：f32.abs
- dig-stalk 印证：`0x943f64` 约 5.5万 hit（最高分发目标）
- **禁止** `Interceptor.attach` 解释器 jump-table 中段（`0x94572c` 等）→ illegal instruction；只用 dig 后短窗 Stalker callout
- LEB：`0x944b04` → `0x94e6*` → `0x9485b0`（读变长；**不是**整段字节码的唯一编码）
- locals 首窗（`capture/s1_locals.json`）：形如 `[wasmOff, 32, wasmOff, 57, …]` → dig 与 `01||pay56` 在 **linear memory**，不在 locals 字本身
- 下一刀：定 linear memory base（`s1_linmem`）→ 读 dig/pay56 → 离线迷你解释器复现 `ex_0001`

- 首次 local.get 时 dig 不在 <=8MB 堆（s1_digscan）；0x28* 稀疏区乱读 hang；MAM 跟 dig 易拖死
- 下一刀：延迟到第 N 次 local.get 后再定位 dig 写入点 / linear base
