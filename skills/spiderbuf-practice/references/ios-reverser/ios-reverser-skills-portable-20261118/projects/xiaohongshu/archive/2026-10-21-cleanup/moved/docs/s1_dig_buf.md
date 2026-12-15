# dig 缓冲落点（铁证）

## 写入与存活
- dig 写出：`0x92fd54` 的 x2 = `[x19,#0xc8]`（栈缓冲）；返回点 `0x93937c` 可挂
- dig 在随后 CFF 中**仍活在 `+0xc8`**（`s1_diguse`：load`+0x78` 时 `atC8` 仍为 dig）
- `+0x78` 在 XVM 准备期是 **WASM 偏移/长度槽**（如 u32=559704），不是 dig 指针

## 拷贝进堆（关键）
```
0x938990  ldr x8, [x19, #0xc8]     ; digBuf
0x938994  ldur x9, [x29, #-0xd0]   ; dst
0x938998  ldp q0, q1, [x8]         ; 32B dig
0x93899c  stp q0, q1, [x9]         ; → heap
0x9389b8  bl  #0x979220
```
- 实测（`capture/s1_digcpy.json`）：src=栈 digBuf，dst≈`0x1300889f0`，`match=true`
- dst 落在 `0x130000000` 堆区（**不是** `0x28*` 稀疏匿名区）
- `bl 0x979220` 调用点：`x1=58`（≈`01||pay56` 长度）

## 否决的采集
- dig 不作为后续通用 `bl` 的 x0..x3；MAM 拖死；勿挂 jump-table / 未验证热点 `0x981668`
- `0x280000000+559600` 无 dig 字节（base 猜错区）

## linear mem 锚点（已对齐）
- dig heap dst 低位恒 `…0889f0`；`base = dst - 0x889f0`（例 `0x13a000000`，随 ASLR 变）
- `base + 0x889f0` ≡ dig（`dst_match=true` / `at_base2_dig`）
- 调用 `0x979220` 时 `x1=58`，但 `base+559640` **尚未**是最终 pay56（描述符/中间态）
- locals 的 `559600(0x88ab0)` 与 dig 实际槽 `0x889f0` 差 `0xc0`，勿混用

## pay56 打包（铁证）
- `0x983160` `bl` memcpy：`n=57`，`src` = `01||pay56`（栈 staging）
- 同刻 `base+559640` 已有几乎相同的 `01||pay56`（locals 偏移铁证）
- pack 时 dig 槽 `base+0x889f0` 可能已被覆写（`digMatch=false`）
- 注意：pay 除 dig 外还吃时间等输入（同 dig 也可能≠旧 grid）

## 时间输入（铁证）
- `gettimeofday` / `time` 在 dig→pay 路径上被调用（约 6 次/签）
- **冻时**（`sec` 固定 + `usec=123456`）→ 两次签名 **pay56 完全一致**（`capture/s1_freeze.json`）
- 冻时 vs 实时 pay **不同**；同 dig 旧 grid 对不上也因 time
- 脚本：`hooks/agent/s1_freeze.js` / `scripts/run_s1_inputs.py`

## time 形态
- 冻时金样：`capture/s1_freeze_gold.json`（dig+pay+sec/usec 可复现）
- **4MB linear mem 内无** `sec`/`usec`/`msec`/`f64(sec)` 明文（`s1_timeoff`）→ time 走 **host import**（`gettimeofday`/`time` → WASM 栈），不是 mem 全局
- dig/pay 在 linear：`0x889f0` / `559640`

## host imports（冻时签名铁证）
- 静态名簇 `@0x1542b000`：`get_cur_time` / `get_cur_time_microsecond` / `xvm_dycall_im_0001..0006` / `srand` / `rand` / `_dyld_image_count` / `emscripten_memcpy_big`（`capture/s1_import_names.json`）
- 冻时单次签名调用计数（`capture/s1_imcalls.json`，dig/pay 对金样）：
  - `gettimeofday`×3 + `time`×3（wrapper `discover!0x928270`×2）
  - `srand(sec)`×2 → `rand`×10（wrapper `discover!0x92823c`×10）
  - **未**调用 `_dyld_image_count` / `arc4random`
- `srand` seed = **`sec`（不用 usec）**；`rand` = Apple Libc **Park–Miller**（`USE_WEAK_SEEDING`）
- 时序：`(gettimeofday+time+srand)` → 7×`rand` → 再 `(gettimeofday+time+srand)` → 3×`rand`
- 离线 stub：`scripts/s1_host_stubs.py`

## 离线解释器（进行中）
- 活字节码：`binary_analysis/s1_xvm_bytecode_live.bin`（冻签 dig 后首个 `0x30` PC 起；旧 `s1_xvm_bytecode.bin` 头是压缩/错窗）
- opcode 流：`capture/s1_opstream.json`（≥80k 步；顶 `0x66/0x4c/0x89/0x58/0x8b/0x26/0x86`）
- 已归类（`capture/s1_opcode_known.json` + `scripts/s1_xvm_interp.py`）：
  - `0x4c` i32.const · `0x66` local.get · `0xbe` local.tee
  - `0x58` add · `0xa1` sub · `0x8b` and
  - `0x89` i32.load · `0x86` i32.store · `0x26` i32.load8_u
  - `0x83` br_if · `0x80` br · host stubs 见上
- 解释器已支持：block(`0x65`)/end(`0xb2`)/br/br_if、算术与 load/store、host stub 骨架
- **0x85 非 host 入口**：冻时 `gettimeofday/time/srand/rand` 触发但未进 `0x9438b0`（另寻调用桩）
- 入口态：`capture/s1_locals_entry.json`（三连 `65 40` + dig@559600 + linmem 窗）
- 函数表（`s1_ftable.json`）：11 项；**f0–f6 = AOT/native（flag=1）**；f8–f10 有字节码（f10 头=活 dump）
- dig→pay 首个 `0x60` **idx=3** → 立刻 `gettimeofday+time+srand`（void）；host 走 AOT 非 0x85
- 解释器已 stub `call#3` 种子；继续跑并修正 f0/1/2/4/5/6 栈约定
