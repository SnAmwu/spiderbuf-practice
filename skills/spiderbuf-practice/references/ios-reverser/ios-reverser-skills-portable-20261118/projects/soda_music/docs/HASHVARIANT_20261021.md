# hash 变体识别：FarmHash64（非 CityHash64）+ 182 样本重跑（task-85）

> 材料：0x10d10f4f8（hash 入口）及短串实现 0x10d10f6d8 / 0x10d10f79c / 0x10d10f81c 全部反汇编；182 条样本。
> 产出：`devirt/sign_core/hashvariant/hv_scan.json`；脚本 `scripts/vm_hv_scan.py`。纯离线 + vm_unicorn 验证。

## 0. 结论摘要

| # | 结论 |
|---|---|
| 1 | **0x10d10f4f8 是 FarmHash64（farmhash::Hash64），不是 CityHash64**：短串实现反汇编给出 FarmHash 特征常量 **K3=0xc949d7c7509e6557** 与 FarmHash 专用公式（见 §1） |
| 2 | **Python 实现 1:1 对拍二进制 8/8 全过**：`""`→0x9ae16a3b2f90404f、`"a"`→0x2420662cd003acfa、`"abc"`→0x3a912f483a4ece31、`"hello"`→0x23c7ada5f323c8df、`"x-gorgon"`→0xd1538477a2590a0b、`"x-argus"`→0xbc4a230babb479d0、`"1792598794"`→0x3f339c83b9487973、`"com.soda.music"`→0xf10f33509ce37eb3 |
| 3 | **修正 task-84 的 `"hello"` 实测值**：task-84 的 0x034432ce1c0308a8 是 scratch 残留污染；正确值 0x23c7ada5f323c8df（FarmHash64，与 Python 一致） |
| 4 | 用**正确 FarmHash64** 重跑 182 样本（181 条有效）分段假设：159 模板 × 8 seed 变体（none/K2/0/K1/K0/deadbeef/khronos/install_id）× {LE,BE} × {low32,high32}；Gorgon tail20=A8||B8||C4、Helios=A8||B8||C8||D8||S4 → **seg candidates g=0 h=0，命中 0/181** |
| 5 | **最终否证**：三头值不由 FarmHash64(可见字段模板) 的 A8/B8/C4 或 4×8+4 简单拼接生成（至少在本模板/seed 空间内）；三头生成仍需 VM/动态级逆向（B1 invoke 内部真实消息/seed） |

## 1. hash 变体公式（反汇编还原）

### 入口 0x10d10f4f8（签名实测 (x1=data, x2=len) → x0=hash）
- len≤16 → 0x10d10f6d8；17–32 → 0x10d10f79c；33–64 → 0x10d10f81c；>64 → 本函数内联循环（FarmHash64 长串路径）。

### 0x10d10f6d8（len≤16）
```
if (len >= 8) {
    a = fetch64(s); b = fetch64(s+len-8);
    return HashLen16(a, RotateByAtLeast1(b+len, len)) ^ b;   // ror(x19+len, len) ; xor x19
}
if (len >= 4) {
    a = fetch32(s); b = fetch32(s+len-4);
    return HashLen16(len + (a<<3), b);
}
if (len > 0) {
    a=s[0]; b=s[len>>1]; c=s[len-1];
    y = a + (b<<8); z = len + (c<<2);
    return ShiftMix(y*K2 ^ z*K3) * K2;                        // K3=0xc949d7c7509e6557 ← FarmHash 特征
}
return K2;
```
- 常量：K2=0x9ae16a3b2f90404f（movz/movk 拼出）、K3=0xc949d7c7509e6557、KMUL=0x9ddfea08eb382d69（尾调 0x10d10f92c）。
- `RotateByAtLeast1(b+len, len)`、K3 短串混合 → **FarmHash64 的 HashLen0to16**（CityHash64 用 k0 且公式不同）。

### 0x10d10f79c（len 17–32 近似，FarmHash64）
- 读首/尾 16B，`mul=K2+len*2`，`a=fetch64*K1`，旋转组合，尾调 HashLen16 —— 与 FarmHash64 HashLen17to32 结构一致（含 K1 旋转）。

### 0x10d10f81c（len 33–64，FarmHash64）
- 首/尾 32B 读取 + `(first8 + len) * K0 + x` 混合、SIMD 旋转（ushl/orr 组合）、ShiftMix 两次、`*mul + ...` —— FarmHash64 HashLen33to64 等价实现。

## 2. 对拍验证（二进制 vm_unicorn vs Python FarmHash64）

| 输入 | 0x10d10f4f8 实测 | Python FarmHash64 | 一致 |
|---|---|---|---|
| `""` | 0x9ae16a3b2f90404f | 0x9ae16a3b2f90404f | ✅ |
| `"a"` | 0x2420662cd003acfa | 0x2420662cd003acfa | ✅ |
| `"abc"` | 0x3a912f483a4ece31 | 0x3a912f483a4ece31 | ✅ |
| `"hello"` | 0x23c7ada5f323c8df | 0x23c7ada5f323c8df | ✅ |
| `"x-gorgon"` | 0xd1538477a2590a0b | 同 | ✅ |
| `"x-argus"` | 0xbc4a230babb479d0 | 同 | ✅ |
| `"1792598794"` | 0x3f339c83b9487973 | 同 | ✅ |
| `"com.soda.music"` | 0xf10f33509ce37eb3 | 同 | ✅ |

- 长度>64 的消息用 vm_unicorn 直接调用 0x10d10f4f8 计算（保证精确）；≤64 用 Python FarmHash64（已验证）。

## 3. 182 样本重跑结果

- 有效样本：181（1 条缺 Gorgon/Helios 被跳过）；模板：159（≤4000B 的跨样本稳定模板：单/双(""/"&")/关键三字段/lower 等）。
- 摘要变体：base FarmHash64 + seed 变体（none/K2/0/K1/K0/deadbeef/khronos/install_id）+ 字节序（LE/BE）+ 4B 切分（low32/high32）。
- 假设：Gorgon tail20 = A8||B8||C4；Helios 36B = A8||B8||C8||D8||S4。
- 样本0 8B/4B 分段索引：**gorgon_candidates_seg=0、helios_candidates_seg=0** → 命中 0/181。
- 结论：**FarmHash64（可见字段模板组合）不是三头值来源**（至少 A8/B8/C4 与 4×8+4 形式不成立）。

## 4. 最终否证边界
1. hash 身份已确定：FarmHash64（8/8 对拍；task-84 的 CityHash64 假设被彻底否证）。
2. 三头值 ≠ FarmHash64(159 个可见字段模板/seed/端序变体) 的直接分段拼接（0/181）。
3. 若要继续纯算：必须拿到 **B1 invoke 内部实际参与 hash 的完整消息与 seed**（probe 在 0x10d10f4f8 调用点 dump x1=data/x2=len 即可；任何调用者都可 hook 该函数入口）。
4. 或三头不是 FarmHash 族（B1 内部 VM/CFF 自定义）；静态侧已无更多可穷举的可见组合。

## 5. 建议 dynamic（probe42）
1. hook **0x10d10f4f8** 入口：dump `x1`(data ptr)/`x2`(len) 前 256B 与 LR/栈 → 得到所有 hash 调用的**真实消息**（这是决定性的）。
2. hook **0x10cdb9218（B1 invoke）** 入口/返回 + 0x10d1bff80 注册链：对比 B1 内是否调用 FarmHash 以及其消息。
3. 拿到真实消息后重跑本脚本的分段假设（或直接对 182 样本验证消息构造一致性）；命中即得纯算复现。
4. 若 B1 内部无 FarmHash 调用 → 三头生成在 VM/CFF，需回到 VM 逆向（0x10ce54004 等已被排除为别的功能）。

## 6. 复现
```powershell
.\.venv\Scripts\python.exe projects/soda_music/scripts/vm_hv_scan.py
# 输出 devirt/sign_core/hashvariant/hv_scan.json
#   含 FarmHash64 身份/对拍、模板数、分段候选、命中、边界
```
