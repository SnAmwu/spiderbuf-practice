# 21.3.0 sign 生成路径（round 32–33 实测）

## 调用链（telemetry backtrace + 静态确认）
```
Chromium/TTNet 请求管线 (0x10D647A4C/0x10D645CF8/0x10D648250/0x10D64AA90, 0x10D3F071C/0x10D3F2324, 0x10D29A6A0, 0x10D46B3C0)
  → VM#0 调度器 0x10CEC2xxx（含 blr x28 间接调用，返回地址 0x10CEC2D10）
      → 注册处理器 wrapper 0x10CDF5288（默认签名器，输出结构 x8）
          → VM#1 0x10CD78BA4（解释器/执行器）
              → 遥测 logger 0x10CDCF82C/0x10CDCF690（"http_sign_gen_all"）
```
- wrapper 0x10CDF5288 签名：(x0,x1,w2=0x171 模式,x3,x8=out)，调用 VM#1：
  - x0 = **0x1109886D0**（VM 常量/编码数据，qword 形如 0xEE47…）
  - x1 = sp+8 局部输入结构（含原 x8/x0/x1/w2）
  - x2 = **0x1123D9160**（3 组 {data,key} 指针 → 0x1168CEA40/0x113477710、0x116E73E64/0x111A251C0、0x116E73E50/0x111A25420）
  - x3 = **0x1123D9590**（6 个 __TEXT 指针 0x10DE9E76C/784/79C/7C8/7E0/7FC）
  - x4 = 输出结构
- VM#1 内联 hash 实现：0x10CD465BC（hash 上下文 init，加载常量区 0x1109C7BF0）、0x10CD46618（SHA1 轮 `ror #0x1b` + 0x5A827999 即时构造）。

## 已排除
- CommonCrypto / boringssl 导出 SHA1/SHA256/MD5 均非三头来源（probe91/probe92 输出不匹配）；
- 事件格式化器 0x10CDCBCBC 非签名器（4 cstring 参数，生成 telemetry event）；
- wrapper 0x10CDF5288 输出结构（deep-walk 2 层）不含 trio 值（probe102）→ 三头应在 VM#1 内部/其调用的 handler 生成，且输出经其他路径写入 header。

## 动态抓取（np103）
- VM#1 0x10CD78BA4 被调用 ≥4 次；入参结构含 heap 指针（x1 输入 struct、x2/x3 描述符表堆副本、x4 输出 struct）；
- 事件见 `dynamic/runs/20261022_203603_np103/events.jsonl`。

## 下一步（round 34+）
1. 静态解析 VM#1：函数边界（0x10CD78BA4 起）、dispatch 结构（`br x15`/`blr`）、读取 0x1109886D0 常量与 0x1123D9590 handler 表；
2. 静态解密 0x1123D9160 的 3 组 XOR 数据（data/key 对）→ 可能为头名/模板/SHA1 输入骨架；
3. 动态 hook VM#1 内部 dispatch/handler 调用（先找 blr 站点），抓 handler 入参/返回，对拍 trio；
4. 若 VM#1 的语义可还原 → 纯算实现 trio；否则继续 VM 反虚拟化。
