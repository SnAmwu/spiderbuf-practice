# 汽水音乐 21.3.0 — round 75 状态（纯算专项收束：堆内信号穷尽）

## 本轮结果
1. **np248**：以 `x-gorgon` 小写名表地址为锚，扫描全部 rw- 堆中指向它的 qword：**0 引用** ⇒ 名表是内联打包配置/JSON 文本（无指针引用），不能作所有者锚点。
2. **np249**：全堆（cap 512MB）手动搜索 **完整 52 hex gorgon 字符串**：App 在扫描期间被 watchdog 终止（无 full/summary 事件，仅 hook/ready）⇒ 全堆大扫描不可行。
3. 综合此前结论（R74）：
   - Memory.scanSync 在本机魔改 Frida **静默失效**（手写扫描替代）；
   - gorgon tail hex / 大写头名仅存在于 dump 文本；
   - gorgon 20B + helios 36B **原始摘要字节**在 dump 时刻堆内 0 命中（69MB 扫描）；
   - 小写头名出现在 TTNet 配置 JSON（hpack_optimization_headers_set）内联文本。

## 当前对 B1 的完整证据状态
- **已排除**：VM#1 全部程序/trace/帧、VM#0 native 链（CFF devirt）、native 消费方、安全头注册表/builder/apply、Argus/BDXSecureKit、常见 crypto 导出、SHA1 block、AES 候选密钥、blob 时刻堆内 trio 文本/原始摘要；
- **未定位**：trio 数值计算函数与 key/IV（native 侧，且动态观测受工具限制：中间地址 Interceptor 崩溃、无 HWBP、热 hook watchdog、页保护即崩、全堆扫描 watchdog）。

## 剩余轮次（round 75/80，5 轮）
- 技术路径已穷尽；建议收敛：更新 FINAL_REPORT，给出最终交付清单与 A/B/C 决策（A 需新授权/新工具（如 debugserver/HWBP/JTAG 级手段）；B 混合交付可立即 e2e；C 业务先行需批准真实请求）。
