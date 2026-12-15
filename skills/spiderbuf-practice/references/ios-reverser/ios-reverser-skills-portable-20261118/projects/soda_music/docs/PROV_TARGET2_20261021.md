# 0x10d16d9f4 内部 blr/target 计算（task-88）

> 材料：main Mach-O、probe44（provider_raw/x8_set/counts）。
> 产出：`devirt/sign_core/prov_target2/pt2_scan.json`；脚本 `scripts/vm_pt2_scan.py`。纯静态 + probe 数据。

## 0. 核心结论

| # | 结论 |
|---|---|
| 1 | **0x10d16d9f4 全函数仅 80B，唯一间接调用点 = 0x10d16da20 `blr x8`**；target 计算链固定：`x8 = [x0]`（provider 第一个字段）→ `x8 = [x8]`（槽值=运行期 target）→ `blr x8`（x2=sp+8 指向 16B 值，x3=0） |
| 2 | **静态无法解析 target**：probe44 给出 provider 的 `[x0]=0x112E29D98`（x0_deref，所有调用一致；x0 为单例 0x28263f150）；main binary 在 **0x112E29D98 文件值=0x0** → 这是**运行期填充的全局函数指针槽**；扫描 ADRP→page 0x112E29000 + off 0xd98 的写入者：**0 命中**（静态无注册代码可定位） |
| 3 | **probe44 的 x8_raw 不是 blr target**（591 个 raw 值是 onEnter 时残留/标签值）；真实 target 必须在 **0x10d16da14 之后**的 x8（即 `[[provider]]`）读取；这与「x8 非 blr target」结论一致 |
| 4 | 函数内**无** MSSDK CFF（0x10cc–0x10cf）与 FarmHash64（0x10d10f4f8）调用；无大 buffer 写入（仅 16B 值搬运/析构 0x10d137e60）；本质是 **std::function/closure invoker**（slot[0] 调用） |
| 5 | 邻近同构函数：0x10d16dae0（92B）同样 `ldr x8,[x0]; ldr x8,[x8]; blr x8`（偏移使用 `[x0+8]`）；0x10d16da44（104B）使用静态 vtable 0x1122E6268/0x1122E6238 + `bl 0x10d17db7c`（另一条 wrapper 路径） |
| 6 | 三头生成是否在 target 内需动态确认：target 是运行期函数指针槽值，可能指向 MSSDK/其他模块；hook 后按 §3 的字节匹配/PAC 仲裁得到真实 VA 再静态分析 |

## 1. 全函数反汇编（0x10d16d9f4，80B）

```
0x10d16d9f4  sub sp, sp, #0x30
0x10d16d9f8  stp x20, x19, [sp, #0x10]
0x10d16d9fc  stp x29, x30, [sp, #0x20]
0x10d16da00  add x29, sp, #0x20
0x10d16da04  ldr x8, [x2]             ; 复制 16B 值的第一个 8B（x2 指向源值）
0x10d16da08  str x8, [sp, #8]
0x10d16da0c  str xzr, [x2]            ; 清源（move 语义）
0x10d16da10  ldr x8, [x0]             ; x8 = provider->slot_ptr = 0x112E29D98
0x10d16da14  ldr x8, [x8]             ; x8 = *(slot) = 运行期 target
0x10d16da18  add x2, sp, #8           ; x2 = &value16B
0x10d16da1c  mov x3, #0
0x10d16da20  blr x8                   ; ← 唯一间接调用（真实 target）
0x10d16da24  mov x19, x0              ; 保存返回值
0x10d16da28  add x0, sp, #8
0x10d16da2c  bl 0x10d137e60           ; 清理（16B 值析构）
0x10d16da30  mov x0, x19
0x10d16da34..40  恢复/ret
```
- 调用约定：`x0=provider(闭包/对象)`, `x1=?`（未使用）, `x2=&value16B`, `x3=0`, `blr target`；返回 x0。
- target 表达式：**`target = *(u64*)(0x112E29D98)`**（运行期注册），provider 本身固定（单例 0x28263f150 的 [0]=该槽指针）。

### 同构函数
| VA | 大小 | 模式 |
|---|---|---|
| 0x10d16dae0 | 92B | `ldr x0,[x0,#8]` → `ldr x8,[x0]; ldr x8,[x8]; blr x8`（偏移 8 的 invoker） |
| 0x10d16da44 | 104B | 静态 vtable 0x1122E6268/0x1122E6238 构造 + `bl 0x10d17db7c`（wrapper 另一路径） |
| 0x10d16db38 | 120B | 同类 wrapper |

## 2. 静态 target 解析尝试

- provider（0x28263f150）→ `[x0]=0x112E29D98`（probe44 x0_deref，全部样本一致）。
- **0x112E29D98 文件值 = 0x0**（__DATA 区，运行期 rebase/注册填充）。
- 静态扫描所有 `__text` 中 ADRP 目标页 = 0x112E29000 且后续出现 `#0xd98` 的指令：**0 命中** → 未见静态写者（可能 dyld rebase、或写者用多段加法/其它形式）。
- ⇒ target 必须动态获取；候选来源：dyld cache 系统函数（0x1fec…）、MSSDK/其它模块、或运行时注册的回调。

## 3. dynamic 最小 hook 清单（精确偏移/寄存器/PAC）

| # | 位置 | 动作 |
|---|---|---|
| 1 | **0x10d16da10**（`ldr x8,[x0]` 后） | dump x0=provider、x8=[provider]（应为 0x112E29D98）；确认 provider 单例与槽指针 |
| 2 | **0x10d16da14 / 0x10d16da20**（blr 前） | dump **x8 = 真实 target**（probe44 漏抓处）；dump x2=(sp+8) 16B 值、x3=0 |
| 3 | 读 **0x112E29D98** 内存 | 直接取 target 值；**watchpoint/store 断点**（谁写入：注册点/初始化时机）→ 可静态回溯注册函数 |
| 4 | **PAC strip** | target 可能签名：`p & 0x0000FFFFFFFFFFFF`；若不在 0x100000000–0x117000000，用**前 32B 在 main binary 唯一命中**仲裁（task-82 方法）；0x1fec…=dyld cache 系统 |
| 5 | **target 入口**（拿到 VA 后） | dump 入参/返回/输出 buffer；检查是否调用 0x10d10f4f8（FarmHash）、0x10cc–0x10cf（MSSDK CFF）、写入 26B/36B/942B/52hex/48b64 |
| 6 | provider 对象 | dump 0x28263f150 +0x00..+0x100（[0]=槽指针，其余字段来源） |
| 7 | 邻近 invoker | 0x10d16dae0/0x10d16da44 也 hook（若 target 相同/相关） |

## 4. 与三头关系
- 本函数只是 **闭包/函数槽调用器**，不产生 26B/36B/942B，也不调 FarmHash/MSSDK（静态）；三头值只可能在 **target 函数内部**产生。
- probe44 观察到 LR 多样（+0xd103b74/+0xd54518c/+0xd280654/+0x9684a1c）→ 同一槽被多路径调用（fetch/注册/定时器），槽值可能在运行期被替换/初始化（watchpoint 可确认）。
- 一旦拿到 target VA：反汇编 ≥0x80B 判断行为；若 target 是已知 Swift/系统函数则说明该 invoker 与三头无关（类似 task-82 的 Swift 闭包结论）。

## 5. 复现
```powershell
.\.venv\Scripts\python.exe projects/soda_music/scripts/vm_pt2_scan.py
# 输出 devirt/sign_core/prov_target2/pt2_scan.json
#   含 0x10d16d9f4 反汇编/blr 链/槽 0x112E29D98/邻近函数/hook 清单
```
