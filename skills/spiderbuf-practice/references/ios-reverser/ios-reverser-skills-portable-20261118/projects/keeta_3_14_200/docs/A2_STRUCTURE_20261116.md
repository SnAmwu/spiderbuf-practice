# a2 core16 代数结构（2026-11-16 晚，路线 1 静态枚举产出）

> 判官脚本：`scripts/a2_parity_full.py`
> 产物：`artifacts/a2_parity_full.json`、`artifacts/a2_core16_relations.json`、`artifacts/a2_parity_map.json`
> 本文只记录**本轮新增、可复跑**的结论；历史 `docs/a2_core.md` 的接口结论（wrapper 地址、seal 公式、tag 语义、HMAC 上游）仍然有效。

## 1. 一句话

`a2 = lowerhex(core16 ^ seal(N))`，而 **core16 只有 80 bit 真信息**：

```
core16 (16 B) = [ b0..b7   data8     64 bit  未知 ]
                [ b8, b9   seal 覆盖            ]
                [ b10..b15 parity    48 bit  = 精确 GF(2) 仿射(b0..b9)，常量 0 ]
```

48 个校验位对 80 个输入位（data8 ‖ b8 ‖ b9）**逐位精确可解，零矛盾行**；训练 390 条 / 测试 98 条，测试位 4704/4704 = **100.0000%**。

## 2. 这推翻/修正了什么

| 旧结论 | 现在 |
|---|---|
| 「G 是 20B→16B 的混合函数」 | G 的有效输出只有 **10 字节**；后 6 字节是前 10 字节的线性校验 |
| 21 个候选族 / 2.66×10⁷ 次构造「14 或 16 字节全对」= 0 命中 ⇒ 猜测还没猜对 | **判据本身不可能命中**：随机候选输出满足这 48 条精确仿射关系的概率是 2⁻⁴⁸ |
| 尾部 4 个 forced-0 位当作独立结构 | 它们只是 48 条校验式的特例（`b13.bit0`、`b13.bit7`、`b14.bit6`、`b15.bit2` 在式子里是「空依赖」） |

因此后续任何 G 候选的对拍判据必须改成：

```
candidate_out16[10:16] == M( candidate_out16[0:10] )      # 先过校验
再比 candidate_out16[0:10] == 真机 out16[0:10]            # 只比 80 bit
```

## 3. 人类可读的整字节形式

在 488 条自然 wire a2（21 个 capture，排除人工篡改样本）上，**全部 0 违反**：

```
b10 = b1 ^ b6 ^ 0xD5
b11 = b2 ^ b5 ^ 0xA0
b12 = b3 ^ b4 ^ 0x05
```

三元组常量 `(0xD5, 0xA0, 0x05)` 在 21 个 capture / 20 个不同 tag / 2700 次采样中**唯一取值**，不依赖 tag、不依赖 canon、不依赖进程 ⇒ 编译期常量。

注意：`d5 a0 05 68 9c ca` 与 `mtgsig_pure.A0_KEY_SHARE` 的 `e8d5a00569deca...` 前 6 字节存在**单字节错位相似**，尚未确认是否同源常量表（列为待查）。

## 4. 逐位依赖形态

`byte13/14/15` 的 24 条表达式全是 `bX.k ^ bY.k ^ ... ^ const` 形式，且大量出现 `b8` 与 `K.k = b8.k ^ b9.k` 项，例如：

```
b13.bit1 = d3.bit1 ^ d4.bit1
b14.bit0 = d4.bit0 ^ d5.bit0
b15.bit0 = d5.bit0 ^ d6.bit0
b13.bit0 = 0            b14.bit6 = 0            b15.bit2 = 0
```

依赖项数分布 `{0:4, 2:22, 5:1, 7:19, 9:1, 11:1}`；用到 data8 的位 44/48、用到 b8 的 22/48、用到 b9 的 2/48。

## 5. 已排除的 data8 生成方式（判据修正后重跑过）

| 族 | 规模 | 结果 |
|---|---|---|
| 常见摘要 / 分组密码 × 8 种输入视图 × 全窗口偏移 | 196 组合 | 0 |
| 16 字节对齐窗口当 AES-128/192/256 密钥 | 15 774 708 | 0 |
| 7 种标准 CRC-64（ECMA-182/WE/XZ/ISO/JONES/MS/REDIS） | × 2 端序 | 0 |
| xxhash64 / murmur3_x64_128 / siphash24 / fnv1a64 | 多种 seed | 0 |
| 大整数模算术 / 乘法哈希 / 仿射 | 13 个模数 × 10 魔数 × 11 shift | 0 |
| GF(256) 系统线性码 | 7 个多项式 | 只解释 3 个校验字节，不解释 data8 |

负结果整理：`scripts/a2_data8_id.py`、`a2_data8_id2.py`、`a2_data8_aes.py`、`a2_data8_keyscan.py`、`a2_data8_xor.py`、`a2_data8_int.py`、`a2_dig_vs_h20.py`、`a2_v80_id.py`。

## 6. 静态枚举的边界（为什么停在 VM 层）

* 全镜像函数指纹扫描 `scripts/a2_g_fullscan.py`：367 295 个函数边界、扫 150 191 个、保留 6 093 个候选（`artifacts/a2_g_fullscan.json`）。a2 调用路径上（census v2 的 18 个 native）**没有任何 16B→16B 混合核**。
* `globals` 表 `0x1042ad8d0` 是 jg_vmp 的 native helper 注册表（512 槽：259 code / 39 data / 117 small / 65 zero）。已定性：HMAC-SHA1 wrapper、MIX、MAT、Twofish 全套、AES-CBC wrapper、subVM、RAND48、tag 选择器、字符串解密。**没有额外的混合核**。
* `scripts/a2_vm_callers.py`：四层 VM 的全部被调函数只有 29 个 distinct —— 其中 22 个是 `__stubs`（libc/C++ 惰性桩），真正属于 VM 自己的代码只有 `0x38fab4/0x38fb10/0x38fba8/0x393c84/0x39d30c/0x39fa38/0x3a03a8/0x3a0a10/0x3a0c30/0x3a1304/0x3a2020/0x3a2038`。**VM 不调用任何密码核**。
* `scripts/a2_vmb_devirt.py`：VM-B 296 个状态块全量落地（`artifacts/a2_vmb_blocks.txt`，1349 行）。块内 `madd` 33 处全部是**地址算术**（`madd x8, x9, x10, x11` 形式的容器偏移），没有分组密码/散列轮函数形状。

## 7. 新增的硬约束：dispatch 原语不可 hook

`0x1002d47ec`（`ldr w0,[x30,w0,uxtw #2] ; add x30,x30,w0,uxtw ; ldp ; ret`）把 **x30 本身**当作本块的转移表基址。任何 Interceptor trampoline 都会把 x30 换成 trampoline 的返回地址 ⇒ 状态机读到垃圾转移表。

实测（`hooks/keeta_vmexec.js`，pid=59661）：武装后 **+2.0 s 进程被终止**，无 crash 报告（Jetsam/watchdog 类），设备 sink 只剩 BOOT 一行。改成「a2 窗口内 attach/detach + 15 s 后才武装」（`hooks/keeta_vmexec2.js`）依然在 ARMED 后 ~3 s 被终止。

⇒ 想拿到 G 的 op 执行序列，只能：
1. **hook 状态块起始地址**（不走 dispatcher），代价是 N 个 Interceptor；
2. **反虚拟化静态重建**（VM-B 296 态已落地，需人工/半自动还原语义）；
3. 放弃「还原 data8」，接受当前证据（服务端不校验 a2）。

## 8. 交付影响

a2 仍不是交付 blocker：设备侧双向实验（`scripts/final_acceptance.py` 两次，响应 sha `32de289b6b32ddaf` 相同）已证明把任意 32 hex 填进 `a2`、甚至把整个 mtgsig 换成 `{"a0":"2.5"}`，业务端点仍返回 HTTP 200 + `{"code":0}` + 完整 payload。

本轮结构发现的价值在于：**纯算 a2 的剩余未知量从 128 bit 降到 80 bit**，且提供了 48 条精确约束作为候选过滤器。
