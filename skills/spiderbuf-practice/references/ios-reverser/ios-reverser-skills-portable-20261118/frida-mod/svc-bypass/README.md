# svc-bypass —— P1: svc #0x80 指令层反检测

对**内嵌汇编 svc 直调**的检测器（国产加固 SDK 常见）：`svc #0x80`（x16=syscall 号）不进
libc，stealth v2 的符号 hook 完全看不见。本工具扫描目标模块 `__text` 的 svc 指令
（arm64 LE: `01 10 00 D4`），逐址 attach，在 syscall 进内核前读 x16 就地失效反调试调用。

## 文件

- `svc_hook.js` —— 注入用脚本。顶部 `SVC_MODULES`（null=自动扫 App 自带模块）、
  `SVC_MAX_HOOKS`（800）。

## 机制

| x16 | 处理 |
|---|---|
| 26 (ptrace) | 请求(x0)∈{31 DENY_ATTACH,10 ATTACH,14 ATTACHEXC} → x0 改 -1 → 内核 EINVAL，零副作用 |
| 202 (sysctl) | name={1,14} 时 onLeave 清 kinfo_proc.p_flag 的 P_TRACED |
| 其它 | 计数 + 前 200 条命中明细（研判新检测用） |

稳定性纪律：相邻 svc 间距 <16B 跳过（跳板重定位区重叠）；单进程 hook 上限 800。

## 验证状态（2026-09-22）

- ✅ Preferences 冒烟：3 个 App 模块扫描 + attach 全程不崩（Preferences 自身 0 svc 址，
  标准 App 走 libc 封装 —— 预期行为）
- ✅ onEnter 寄存器修改经 open-oracle 证明（x0 改 -1 → 内核 EFAULT，hook 触发且改值生效）
- ✅ svc 字节模式 arm64 LE `01 10 00 D4` + x16 syscall 号约定（iOS 用 x16，非 Linux x8）
- ⏳ 真实 svc 检测器目标（metasec 系加固 App）首次使用时复核命中明细

## 用法

```bash
# 与 stealth v2 同注（svc 在前,stealth 在后或同脚本合并）
.venv/Scripts/frida.exe -H 127.0.0.1:27045 -f <bundle> \
  -l frida-mod/svc-bypass/svc_hook.js -l frida-mod/frida-build/runtime-stealth-v2.js --runtime=qjs -q
# 或 ios_frida MCP:先注入 svc_hook,再注入 stealth + 业务 hook
```

针对 metasec 目标时：先看 `svc_ready` 的 `bySyscall` 分布——若 `ptrace-neutralized`
大量命中而 App 无异常，即证明该目标确实走 svc 反调试且已被压住。

## 已知限制

- 执行内存合成 svc 自测在 iOS 15 不可行（AMFI 禁任意 r-x 执行）—— firing 证据改用
  open-oracle + 真实目标复核
- 全进程 Stalker 方案（juliangrtz/frida-iOS-syscall-tracer 路线）未采用：QJS build
  稳定性风险 + 已有定点 attach 成本更低
