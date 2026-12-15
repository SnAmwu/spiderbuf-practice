# VM#0 native 链（0x10CEC2D10 / 3FF0 / 2780）静态逆向（task-130）

- 材料：`projects/soda_music/ipa/SchubertAppStore_21.3.0`
- 脚本：`projects/soda_music/scripts/vm0_chain_2130.py`（`--all`）
- 产物：`devirt/vm1_2130/vm0_chain_roots.json`、`vm0_chain_cg_{10cec2d10,10cec3ff0,10cec2780}.json`、`vm0_chain_disasm/*.txt`、`vm0_chain_consts.json`、`vm0_chain_strings.json`、`vm0_chain_xrefs.json`、`vm0_chain_out_callbacks.json`

---

## 0. 结论摘要

| # | 结论 | 强度 |
| --- | --- | --- |
| 1 | **三函数边界/规模**：`0x10CEC2D10` = 0x5D0B / 372 insn / 11 BL；`0x10CEC3FF0` = 0x240B / 139 insn / 6 BL；`0x10CEC2780` = 0x120B / 60 insn / 1 BL（→XOR 0x10CD43B1C） | 实证 |
| 2 | **三函数全部是 CFF 平坦化代码**：`vm0_b` 反复 `b #0x10CEC3C94`（公共调度块）+ 成对 opaque 常量（0xC9ADF31、0xC54FCC91、0xBF81143E、0x7CF2AC8E、0x311B77F2、0xFB27DF92…）+ `csel` 状态选择；`vm0_c` 调度块 `0x10CEC2744/2734/2874`，内联数据被误码为 SVE 指令（`ldff1d/fmad/ld1h` = desync 证据） | 实证 |
| 3 | **调用图（depth 3）**：`vm0_a` → 字符串/CF 助手（0x10CD562E0、0x10CD56674×2、0x10CD43A00、0x10CD45958、0x10CD5670C、0x10CD459BC；最终落 `__stubs` = objc/CF 调用）；`vm0_b` → **0x10CEC47F0**（XOR 0x10CD43B1C + 序列化/字符串族 0x10CD850D0、0x10CDD46A8/46B8/46C0、0x10CD8596C/8593C/85758/854E0、0x10CDBC0A8）+ **0x10CD53D54**（单例 getter，全局 0x115823F40/0x115823F48） + **0x10CD568C4**（std::string/引用计数拷贝）；`vm0_c` → XOR + 全局 0x115DD6290/298/2A0 + 字符串 0x1109BE6A4/6B2 | 实证（BL 扫描） |
| 4 | **三函数不是 trio 编码器本体**：`vm0_chain_consts.json` 中 **SHA1/SHA256/MD5/AES/CRC 常量 0 命中**（与 lead "SHA1 block 0x10CD46618 在 trio 会话 0 调用" 一致）；三函数语义 = **请求结构/字符串组装 + 序列化**（CFF 化），不是 hash/AES 实现 | 实证（否定） |
| 5 | **out 回调判读**：np205 out q0（runtime 0x10CFA3C48 → static **0x10CDE7C48**）= **闭包/单例 thunk**（`mov x2,x0; adrp 0x110869000+0x300; br x2`）；q3 = **0x10CD90FA4** metadata thunk（tag `0x684DD35200000000`）；q4=栈、q5/q6=heap 指针 ⇒ **均为对象/上下文指针，非 crypto**；`0x10CD53D54` 是懒初始化单例 getter（分配 0x10/0x28 对象，调用 0x10CEC24C8/0x10CD564A0） | 实证 |
| 6 | **trio 构造关键锚点（全局定位）**：`'8404'` 字符串/数据出现 4 处，其中 **0x115DADCE8 位于 `__DATA`（可写，疑运行期 header 常量/buffer）**；`'gorgon'`/`'x-gorgon'` 各 1 处；`'base64'` **130 处**（0x10EAAF901…）；hex 表 `0123456789abcdef` 19 处（0x10EAA4150…）、大写 36 处；base64 charset（`A-Za-z0-9+/`）35 处、URL-safe 3 处；**AES S-box 5 处 / 逆 S-box 8 处** ⇒ 二进制内确有 AES/编码实现，只是不在 VM#0 三根函数内 | 实证（表扫描） |

---

## 1. 三函数反汇编结论

### 1.1 `0x10CEC2780`（60 insn，最小）
```
0x10cec2780 mov w8,#0xb1 ; mov w9,#0xb1 ; b 0x10cec2744     ; CFF 进入调度
...（中间穿插内联数据，反汇编呈 SVE 假指令）
0x10cec27e8 adrp 0x1109be000+0x6a4 → x0   ; 字符串/对象 A
0x10cec27f0 adrp 0x1109be000+0x6b2 → x2   ; 字符串/对象 B
0x10cec27f8 adrp 0x115dd6000+0x2a0 → x26  ; 全局标志
0x10cec2808/2810/2814 adrp 0x115dd6000+0x298/0x290 → x23/x24 ; 全局
0x10cec2820 mov x1,x23 ; bl 0x10cd43b1c   ; ★ XOR 解密
0x10cec2830 stlr w27,[x26]                ; 一次性标志置位
0x10cec287c mov x0,x23 ; epilogue ; ret
```
⇒ 典型 **"XOR 解密字符串 + 一次性初始化"** 片段（与 cff_a/cff_b 的同款模式），非 hash。

### 1.2 `0x10CEC3FF0`（139 insn）
- 首指令即 `bl 0x10CEC47F0`（内部：`bl 0x10CD43B1C` XOR + `0x10CD850D0` + `0x10CDD46A8/46B8/46C0`（序列化/字典构造族）+ `0x10CD8596C/8593C/85758/854E0`（字符串/格式化族）+ stubs）。
- 后续 CFF 块内：`bl 0x10cd56674`（字符串工具）、`bl 0x10cd53d54`（单例 getter）→ `x1=x0; x0=0x11585C4C8; bl 0x10cd568c4`（string 拷贝到全局 A）、`bl 0x10ea7eeb0`（stub）→ 写入全局 `0x11585C4D8`。
- 末尾 `ldr x0,[sp,#0x10]` 返回字符串/对象指针。
⇒ **组装一个全局字符串/对象（疑 JSON/payload），用 XOR + 字符串/序列化助手**，非 trio 头。

### 1.3 `0x10CEC2D10`（372 insn，最大）
- 11 个 BL：`0x10CD562E0`×2、`0x10CD56674`×4、`0x10CD43A00`、`0x10CD45958`、`0x10CD5670C`、`0x10CD459BC` —— 全部是 **CF/ObjC 字符串/字典助手族**（其二级调用落 stubs）。
- 同 CFF 平坦化（公共调度块 + opaque 常量 + `csel`）。
⇒ 组装/读写请求结构（字典/字符串），不含 crypto/hash。

---

## 2. trio 定位（下一步可执行的精确动作）

### 2.1 已锁定锚点
| 锚点 | 地址 | 用途 |
| --- | --- | --- |
| `'8404'`（__DATA） | **0x115DADCE8** | 疑运行期 gorgon 头常量/buffer（**P0 追 xref**） |
| `'8404'`（__TEXT 数据） | 0x10F4A9A11 / 0x10F4ABC54 / 0x10F4B5E19 | code-as-data 字符串片段 |
| `'gorgon'` / `'x-gorgon'` | 见 `vm0_chain_strings.json` | header 名/日志模板 |
| `'base64'` | 130 处（0x10EAAF901 等） | base64 编码函数/日志 |
| hex 表 | 0x10EAA4150 等 19 处（小写）/36 处大写 | hex 编码器 |
| base64 charset | 35 处（0x10EAA4071 等） | gorgon hex? / helios b64 / medusa b64 |
| AES S-box / inv | 5 / 8 处 | medusa 加密实现 |

### 2.2 后续步骤（按优先级）
1. **P0**：对 0x115DADCE8 与 'x-gorgon'/'x-helios'/'x-medusa' 字符串 VA 做 `adrp+add` xref 扫描 → 命中函数 = **trio 头写入点**；沿其调用树找 20B/36B/942B 缓冲与 hex/base64/AES 表引用。
2. 对命中的函数做数据流：gorgon 20B tail 的输入（VM 输出 frame / 请求字段 / khronos）、helios 36B 的 32B+4B ts 拆分、medusa 4B ts+938B AES（key/IV 来源：__DATA 常量或 VM 输出）。
3. 三根函数（CFF）用既有 CFF devirt 流程（task-6/8 方法）还原请求结构（供纯算输入拼接）。
4. 纯 Python 生成器骨架（待 1–3 完成后填充）：
```python
def gorgon(ts, req_fields, device):  # 26B = 84 04 + hdr2 + hdr2 + digest20
    hdr = b"\x84\x04" + variant2 + b"\x00\x00"
    tail = sha1_like(...)  # 20B，算法待 1/2 确认
    return (hdr + tail).hex()
def helios(ts, digest32):  # b64(4B ts? + 32B)
    return base64.b64encode(ts_le + digest32).decode()
def medusa(ts, payload938):  # 4B ts + 938B AES
    return base64.b64encode(ts_le + aes_cbc(...)).decode()
```

---

## 3. out 结构回调（np205）

| q | runtime | static | 判读 |
| --- | --- | --- | --- |
| 0 | 0x010CFA3C48 | **0x10CDE7C48** | 闭包/单例 thunk（`br x2` 转发，含 0x110869300 全局） |
| 1 | 0x0170ECFC60 | 0x170D13C60 | VM 栈顶（x11 来源） |
| 3 | 0x010CF4CFA4 | **0x10CD90FA4** | metadata 分发 thunk（tag 0x684DD35200000000） |
| 4 | 0x0170ECF8F0 | 0x170D138F0 | 栈上下文 |
| 5/6 | 0x02801E1CF0 / 0x02801E1DC0 | heap | 堆对象（请求/上下文） |

⇒ out 回调均为 **对象/上下文访问器**，与 VM 帧/栈/堆指针绑定；trio 编码在其后续调用者（VM#0 上层链或 worker 主体）中。

---

## 4. 复现命令

```powershell
.\.venv\Scripts\python.exe projects\soda_music\scripts\vm0_chain_2130.py --all
```

产物：`devirt/vm1_2130/vm0_chain_{roots,cg_10cec2d10,cg_10cec3ff0,cg_10cec2780,consts,strings,xrefs,out_callbacks}.json` + `vm0_chain_disasm/*.txt`

---

## 5. 未解

1. `'8404'`@0x115DADCE8 与 x-gorgon 字符串的 xref 未扫（下一轮 P0，可定位 trio 写入函数）。
2. CFF 三函数的语义还原（需 CFF devirt，非本轮目标）。
3. helios 36B 拆分（32B+4B ts 假设）、medusa AES 模式/key/IV。
4. VM 帧输出（np207 建议补抓 q1-0x1000..q1）与 trio 的数值关系。
