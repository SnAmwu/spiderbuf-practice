# X-Cylons 纯算 —— 进展记录（2026-10-20）

## 0. 当前状态

**未完成纯算**；本轮完成了"真机金样本采集 + 输入面/结构确认 + 静态定位降维"，并建立目标追踪
（goal `goal-8200364d-d91f-4b48-bbb3-71e94d6db312`，后续轮次继续）。

设备：iPhone X / iOS 16.7.15 / TikTok 43.8.0（已登录态，frontier WS 可触发）。

## 1. 真机金样本（6 组，真实握手明文）

| # | 时间(ms) | X-Cylons | raw hex (18B) | Sec-WebSocket-Key |
|---|---|---|---|---|
| 0 | 1792485674472 | deU98OocuZuxzxLECZm0F+zQ | 75e53df0ea1cb99bb1cf12c40999b417ecd0 | +xnxlswFitmTCcoIQgPt0g== |
| 1 | 1792486016512 | 9WW9cGqcORsxT5JEiRljlGxQ | f565bd706a9c391b314f9244891963946c50 | O1YTomYZgmioy3xeBb960A== |
| 2 | 1792486126615 | oDDoJT/JbE5kGscR3EylwTkF | a030e8253fc96c4e641ac711dc4ca5c13905 | YZ1jbOiJmCajuY7IiGnU8g== |
| 3 | 1792486334526 | pTXtIDrMaUthH8IU2UnxxTwA | a535ed203acc694b611fc214d949f1c53c00 | t2Qz7WQdnioYlDu03D3otg== |
| 4 | 1792486370421 | /29pODnkX5FR/ZFSbNzqKDWN | ff6f693839e45f9151fd91526cdcea28358d | mwnWGNs3KlCCIlgIvqXOCg== |
| 5 | 1792486407649 | dOTis7Jv1BradhrZ51eHpL4G | 74e4e2b3b26fd41ada761ad9e75787a4be06 | piJgQHIZGyfDDUHQHuDKqw== |

- 全样本握手 URL/query **完全一致**（`/ws/v2?aid=1233&device_id=7687495845939906062&access_key=6f65f0bda135b22d23721af1da72c8bc&fpid=9&sdk_version=3&pl=1&ne=1&version_code=430800&is_background=0&x_fsdk_v=1.1.1`）。
- 结构：24 base64 字符 = **18 字节 = 2B head + 16B block**。
- 落地：`artifacts/x_cylons_golden_samples.json`。

## 2. 输入面与结构分析（本轮实证）

1. **时间参与**：probe3 在握手瞬间捕获 `gettimeofday`，其秒值与握手时刻一致（如 1792486334），
   说明签名取当前 epoch 秒（整秒），与公开分析（Android 版 40.6.0）一致。
2. **ws_key 不参与**：6 组 `Sec-WebSocket-Key` 全不同，但同组样本 token 呈固定异或差（见下）⇒
   token 不随 ws_key 变化。
3. **同 query 下 token 的 XOR 规律**：
   - 样本 0/1/2/3 两两 XOR：18B 中 **16 字节为同一常量**（0x80/0xD5/0xD0/0x55/0x50/0x05…），
     另外 2 字节（token 下标 14、15）为不规则值；
   - 样本 4/5 之间同样：0x8B ×16 + 2 特殊字节；
   - 但跨组（如 0 vs 4）XOR 为全随机，说明 **base 在一段时间后发生切换**（16:52:14→16:52:50 之间）。
   ⇒ 形态符合：`token = BASE(query,慢变状态) ⊕ MASK(秒级时间)`，MASK 在多数字节上表现为同一字节，
   另有 2 个校验/特殊字节；BASE 的慢变来源待定位（服务端校时/会话 seed/TNC 状态之一）。
4. **静态定位**：
   - `X-Cylons`/`Cylons` 字面量在 App 全部二进制中 **0 命中**（运行时构造/加密字符串池）；
   - `/ws/v2`、`pbbp2` 字面量位于 MusicallyCore 的 **`__LTC_DATA`**（VA 0x27510000+，白盒/VM 数据区），
     说明 frontier WS 客户端相关字符串在 LTC 保护区内；
   - 之前的 `0x2735xxxx` 候选函数（来自 NSData 栈）经 IDA 切片反编译确认是无关 ObjC 拷贝构造，已排除；
   - 公开分析（见 §4）确认：X-Cylons 由 **网络栈在握手前调用的 native 安全回调** 生成，输入是
     **原始 query + 时间**（host/path/UA 不参与；scheme 仅 wss 分支产生）。

## 3. 下一步（goal 轮次继续）

1. 稳定 Frida 探针（当前连续 attach 会导致 App 崩溃/脚本销毁；改为"单次 attach + 长驻脚本 + 主动触发重连"）；
2. 运行时枚举 `Frontier`/`MetaSec`/`MSSDK` 类，找 `connect/reconnect` 入口，**按需触发新握手**；
3. 在该时机 hook Cronet/安全回调（URL+已有 headers → 新 headers）或内存扫描 X-Cylons 值，定位生成函数；
4. 反编译生成函数（含 LTC/VM 分支），还原 18B：固定常量、query 摘要截取、时间项、2 个校验字节与混合顺序；
5. Python 纯算实现，用金样本 ≥5 组逐字节对拍；若依赖服务端下发/设备密钥，给出最小取数方案。

## 4. 参考（外部公开分析，未含公式）

- 看雪《python纯协议实现亿级短视频app的直播间弹幕采集》（版本 40.6.0）：
  https://bbs.kanxue.com/thread-293161.htm
  要点：X-Cylons 由 libsscronet 中 MetaSec 回调生成；输入=原始 query+时间；18B 内部=固定数据+query 摘要+时间数据+校验混合；
  host/path/UA 不参与、`ws://`/`https://` 不产生；公式/常量/实现未公开。
- 项目既有：`docs/X_CYLONS_STATIC_20261019.md`（R273–R283 形态与门控结论）。

## 5. 产物

- 采集/探针：`hooks/tk_cylons_watch.js`、`hooks/tk_cylons_probe.js`、`hooks/tk_cylons_probe2.js`、
  `hooks/tk_cylons_probe3.js`、`hooks/tk_cylons_probe4.js`；
- 运行器：`scripts/tk_cylons_watch.py`、`scripts/tk_cylons_probe_run.py`、`scripts/tk_ws_header_run.py`；
- 样本/抓包：`artifacts/x_cylons_capture_*.json`、`artifacts/x_cylons_probe_*.json`、
  `artifacts/x_cylons_golden_samples.json`；
- 静态切片：`binary_analysis/slice_ws.bin`、`ida_out/ws_*`（本次排除的候选区域结果）。

---

# 第二轮进展（2026-10-20 17:00–17:20）：native oracle + 结构收敛

## 6. 关键突破：native oracle 可以直接产出 X-Cylons

`-[TTNetworkManager addSecurityFactorBlock]` 的 block 以 **wss URL** 调用时，返回头
直接是 `{'X-Cylons': <24 base64>}`（`ws://` 同样；`https://` 才返回四神）。
即：**这个 block 就是 frontier WS 的真实 X-Cylons 生产者**，可在进程内任意次调用，
不再依赖 frontier WS 重连/backoff。

实测（`scripts/tk_cylons_oracle*.py`）：
- 同 URL 同秒连发 3 次 → 完全相同；跨秒 → 变；
- 只改 query（任意参数/顺序）→ 变；只改 host/path/UA → 不变；
- `params` 字典参数对结果无影响；
- **随机/不合法 query 会走另一分支**：token 的 16B 不再全等（随机样式）；
  只有"真实 frontier query 形态"（aid/device_id/access_key/fpid/sdk_version/pl/ne/version_code/is_background/x_fsdk_v）
  才进入下述简单结构。这是重要分型，纯算必须匹配真实形态。

## 7. 早期结构模型（已被 §11 修正，勿再引用本节"16 字节全相等"的结论）

记 18 字节 token = `T[0..17]`，P = {0..13,16,17}（16 个位置），特殊位 14、15。

1. **P 上 16 个字节全相等**，记 v = T[0]；
2. `T[15] = v ^ 0xC2`（33 组真实样本 0 例外）；
3. `T[14] = f(v)`：33 组 (v→T14) 无冲突（v 0x42..0xfd 共 32 个取值），
   但 **不是 GF(2) 仿射、也不是 GF(256) 线性**（排除简单线性/CRC 表）；
4. **同 query 时间序列**（25 秒，每秒 1 次）：`v(t)` 逐秒变化，且
   `v(t+1)^v(t)` 在奇数秒恒为 0x9b（偶数秒为 0x07/0x09/0x15/0x2d 等规律值），
   17 个非特殊位 XOR 同一字节 → `v = c(query) ^ s(time)` 的强证据；
5. **同秒 query 变体**（37 个，同一秒）：token 差异在 P 上恒为同一字节，
   说明 BASE(query) 在 P 上也是同一字节 c(query)；
   ⇒ **v(q,t) = c(query) ^ s(时间秒)**，token = [v ×16] + [f(v), v^0xC2]。
6. 负结果：c(query) 不是 MD5/SM3/SHA1/256 的任一字节，不是 CRC8/16/32（多种多项式）、
   Adler32、FNV、djb2、sdbm、各种 rolling hash（8544 个候选全灭），
   也不是 GF(2) 线性（A/B/A 单比特翻转 0/16 通过）—— **c 由自定义白盒/VM 摘要核心产出**。

## 8. 白盒定位：wss 分支 = br2(0x26099594)，已抓到 VM 程序

- block invoke `0x2609F678`：URL 前缀判断后，https 走 `0x260945D0`，**wss 走 `0x26099594`**（br2）；
- Frida hook 已确认 oracle 调用 wss 时进入 br2，且 br2 内部会进入 VM 解释器 `0x25FF3D90`；
- 在一次 oracle 调用内抓取 br2 期间的 **6 段 VM 程序**（heap 程序，`cylons_vm_*.bin`），
  首段栈回溯 `0x260A62F8→0x260A7F44→0x260A3E04→0x26081B9C→0x2609A894→0x26099F9C→0x2609FA38`
  表明它就在 br2 调用链上；
- 已有 `tk_r258e_vmdis.py` 可反汇编这些程序（首段 512 words 已能出 op 级伪代码），
  `tk_vm_interp.py`/`tk_vm_dump.js` 等既有 VM 工具可复用。

## 9. 下一步（第三轮）

1. 用 `tk_vm_interp.py`/vmdis 对 `cylons_vm_0_prog.bin`（br2 直接子程序）做语义还原，
   找出 c(query) 与 s(time) 的字节来源；必要时补 IDA slice（0x2608_0000–0x260D_0000）反编译 br2 调用链；
2. 用 oracle 生成"同秒多 query / 同 query 多秒"数据闭环验证 c、s；
3. 用 oracle 把 f(v) 的 256 表扫全（用 query 变体×时间得到不同 v），得到 f 查表/公式；
4. 合成 Python 纯算：token = [v×16]+[f(v),v^0xC2]，v=c(query)^s(time)，base64 输出；
   用 ≥5 组金样本逐字节对拍，再验证 wss 握手（或 oracle 对拍）。

## 10. 运行期排障记录

- 全局 hook `memset/memcpy` 会让 App 崩溃（本机魔改 agent 限制），不要再做；
- 崩溃后恢复：`ssh ... launchctl kickstart -k system/re.coreload.svc2` 重启 agent，
  `tidevice launch com.zhiliaoapp.musically.224B357WK5` 重启 App，等待 ~8s 再 attach；
- attach 偶发 hang：不要在同一进程上反复 attach，改为单次 attach + 多脚本并存 + RPC 触发。

---

## 11. 结构模型修正 + 时间控制实测（第二轮后半，**以此节为准**）

### 11.1 修正：BASE(query) 是 16 字节任意值，不是单字节

- 之前把"跨样本 XOR 差恒为同一字节"误读成"token 内 16 字节全相等"；实际上：
  **`T[k](q,t) = BASE_k(q) XOR s(t)`，k∈P={0..13,16,17}，BASE 是 16 个各自任意的字节**，
  跨样本同位置的差确实是同一个 s 差，因此逐位看差恒定；但单条 token 内 16 字节并不相等。
- 240 条真实秒级连续样本（17:20:32–17:24:31）逐字节验证：P 内任意两位置的跨样本 XOR 恒等；
  单 token 内 16 字节各不相同；`T[15]^T[0]` 对该 query 为常数（是 BASE 差异，不是 f(v)）。
- 结论：18B = **[16B query 摘要 BASE(q) XOR 时间掩码 s(t)] + 2B trailer**；trailer 也可能各自带
  query/time 分量。需要同时解 BASE(q)（16B 自定义摘要）与 s(t)（单字节时间掩码）。

### 11.2 时间可控实验（重要）

- hook `time()/gettimeofday()/clock_gettime(REALTIME)` 覆盖返回值，**确实能控制签名时间**：
  同一 fake 秒、不同真实秒 → token 完全相同。
- 但覆盖时间会触发 **fallback 模式**：返回的 18B 为随机样式、P 内 16 字节不等；
  说明真实 X-Cylons 只在对"真实当前时间"签名时走真模式，**存在时间校验**，不能自由调时间做真模式探测。
- **真模式依赖 App 运行态**：进程 73717（17:00 启动）oracle 返回真模式（P 逐位置差恒定）；
  进程 74170（17:17 重启后）oracle 返回 fallback 模式（即使真实 wss URL/真实时间）。
  当前 oracle 处于 fallback 态，需恢复 App 的 frontier/安全初始化状态后再采真模式数据。

### 11.3 真模式已有数据

- `artifacts/x_cylons_oracle_series_20261020_170221.json`：25 秒真模式序列；
- `artifacts/x_cylons_oracle_series_20261020_172431.json`：240 秒（17:20:32–17:24:31）序列——
  已按 §11.1 复核为"逐位置 BASE⊕s"结构；
- `artifacts/x_cylons_golden_samples.json`：6 组真实握手金样本；
- 时间控制/结构分型实验：`artifacts/x_cylons_time_ctl_*.json`、`x_cylons_time_sweep_*.json`、
  `x_cylons_fmap_*.json`（这些是 fallback 模式，只能用于确认时间校验/模式分型，不能用于真算法）。

### 11.4 下一步（goal 继续，未完成）

1. **恢复真模式**：等 frontier WS 成功连接/初始化（15min 退避 + App 前台），或定位切换真模式的运行态条件；
   恢复后用 oracle 采真模式长序列；
2. 用真模式序列解 **s(t)**（单字节时间掩码）：测试线性/CRC/乘法/自定义 hash；真模式时间不可调，
   只能按真实秒采样，需要更长序列；
3. 解 **BASE(q) 16B 摘要**：继续 VM 白盒（br2 → VM 程序）或按固定 query 由 oracle 一次性标定 BASE；
4. 合成 Python 纯算 + ≥5 组金样本逐字节对拍。

---

## 12. 模板化结构（第二轮收尾，最新）

1. 对 **固定 query** 的 token 定义归一化向量 `N_k = T[k] ^ T[0]`（k∈P）。
   实测：25 秒序列与 240 秒序列（**两个不同 App 进程**）的 N 完全一致
   （`00 91 96 c7 c6 1b e4 84 a0 32 6b 77 a6 48 01 fb`），
   同一进程内所有时间点/变体（同 query）N 不变 ⇒
   **token[P]_k = B_k(query) ^ m(query,time)**，m 为单字节；
2. 时间只改变单字节 m；query 改变 B_k（16 字节模板）。
   这解释了此前"跨样本 XOR 恒为同一字节"（m 差）与"单 token 内 16 字节不等"（B_k 不同）并存；
3. `T15 ^ T0` 在每个序列内恒定（25 系列 = 0xC2，240 系列 = 0xDE），
   但跨进程/序列会变 ⇒ trailer 含 **进程/会话级随机或状态量**，不是纯函数；
4. **oracle 保真度待验证**：当前 oracle 的 N（`00 91 96 c7…`）与
   6 组真实握手金样本的 N（`00 90 48 85…`）不同，尽管 query 文本一致
   ⇒ TTNetworkManager block 的 wss 分支可能不是真实 frontier 客户端使用的同一输入路径
   （可能缺 params/host/ws-key 等上下文），下一轮必须先用"真握手 + 同时刻 oracle 对拍"验证。

**下一轮优先级**
1. 等 App 重新拉起后捕获真实 frontier WS 握手；hook block invoke 抓其入参（URL/params dict 内容），
   用同一入参调 oracle 对拍，确认 oracle 是否可替代真路；
2. 若不可替代，按真握手输入重放，直到 oracle 与真金样本逐字节一致；
3. 再解 B_k(query)（16B 模板）与 m(query,time)（单字节），以及 2B trailer 的状态/随机成分；
4. 合成纯算 + 对拍。

---

## 13. 第三轮：真实握手捕获 + oracle 证伪（重要）

### 13.1 真实握手捕获方法（已稳定）

`tidevice app_start` 返回 pid 后 **0.02–0.03s 内 attach**（每 50ms 轮询 pid），
加载 SSL_write 明文 hook，即可在启动后数秒内捕获真实 frontier WS 握手，例如：

- 真 token 样本：`lwffEgj+W3lTLfAm63t/6g4y`（path 与历史 query 完全一致）；
- 用法固化：`hooks/tk_realcap.js`（SSL 明文 + br2 任意 mode + block 入参/返回），
  运行器见本轮临时脚本逻辑，可复用于后续轮次。

### 13.2 oracle 证伪：TTNet security block ≠ 真实 X-Cylons 生产者

真实启动窗口内（attach 早于握手）实测：

- **block invoke `0x2609F678` 调用数 = 0** ⇒ 真实 frontier 握手**不经过**
  TTNetworkManager 的 addSecurityFactorBlock 路径；
- 用同 URL 调 oracle（block→wss 分支）得到的 token 与真实握手 token **不同**；
- 启动期间 `br2(0x26099594)` 被调用 10 次，但 **mode=0x171**（不是 oracle 路径的 0x1A7），
  说明 br2 是共享 mode-dispatch 核，0x1A7 只是 block 的调用约定，不是真路；
- ⇒ 之前"block wss 分支就是真实 X-Cylons 生产者"的结论**作废**；
  之前基于 oracle 的所有结构推断（§11/§12 的模板/N 等）只能代表 block 路径，不能代表真 token。

### 13.3 下一步（第四轮，已写工具待跑）

1. 真实启动期间 hook **EVP_EncodeBlock + MusicallyCore 自定义 base64 候选**
   （`hooks/tk_b64_realcap.js`），把输出 24 字符与握手 token 对拍，
   命中者即 X-Cylons 编码点，再回溯调用栈定位 18B 生成函数；
2. 若未命中：真实握手后扫堆内 "X-Cylons" 字符串，用 `MemoryAccessMonitor`（read 监控）
   抓下一次握手时读取该字符串的 PC → header 注入/生成代码；
3. 或 hook Cronet/TTNet 的 header 设置路径（需先定位函数）。
4. 稳定性：attach 偶发 hang（agent 卡死）→ 每次运行前 kickstart agent；
   fast attach 成功后立即 arm，减少窗口丢失。

---

## 14. 第四轮：真实握手栈 + 放弃 oracle 路径

### 14.1 真实握手 token 与栈

fast attach 后捕获真实握手 token（示例 `OKhwvadR9Nb8gl+JRNTjSaGd`），
在 `SSL_write` 时点抓 64 帧 ACCURATE 栈（`artifacts/hs_bt_20261020_175401.json`）：

```
0x2733837c 0x273382fc 0x272ed22c 0x272ed074 0x272ecbf0 0x273f0edc
0x2733ca54 0x27314214 0x27339968 0x27339690 0x273f0bd4 0x273f0b50
0x273f0a44 0x26e37b54 0x26e25a64 0x26e2573c        （全部 MusicallyCore）
```

- 栈上未扫到 token 副本（说明请求头在更早阶段已构造好，写 SSL 时只剩序列化后的 buffer）；
- 已为 0x26E2/0x2733/0x273F/0x272E 区域建 IDA 切片并反编译首层函数
  （`slice_e.bin`/`slice_c.bin`，`ida_out/realpath_*`），确认这些是 **Cronet/net 发送路径**，
  不是 header 注入/生成点。

### 14.2 base64 编码点未命中

真实启动期间抓 `EVP_EncodeBlock`（boringssl）与 MusicallyCore 4 个自定义 base64 候选
（`hooks/tk_b64_realcap.js`，400 事件），**没有任何输出等于握手 token**
（`artifacts/b64_realcap_20261020_175326.json`）⇒ token 的 base64 不是这些函数，
或编码发生在未被 hook 的路径；需要换定位方式。

### 14.3 下一轮方案（已成型）

1. 真实握手后扫描堆内 `"X-Cylons"` 字符串（header name）；
2. 对所在页启用 `MemoryAccessMonitor`（read 监控），记录读它的 PC；
3. 用 **网络切换（ifconfig en0 down/up）** 强制 frontier 自动重连，触发第二次握手；
4. 监控命中 PC → 反编译 header 注入函数 → 追到 token 生成函数；
5. 同时记录第二次握手 token，与第一次对比验证。

---

## 15. 第五轮：可控强制重连成功；页监控/malloc 路线受 agent 限制

### 15.1 强制重连原语（成功，可复用）

在抓到的真实握手 SSL* 上，用 Frida 调 `SSL_write(ssl, 非法 WS 帧, n)` 投毒，
服务器断开后 frontier **约 1.7s 内自动重连**，触发第二次真实握手：

- 实测 token 序列：`tyf/Mijee1lzDdAGy1sYwi4S` → `kgIEVVSJmvw4e/w/AbEuUFjg`
  （同一进程、同一 query，第二次是在无重启情况下由触发产生的）。
- 工具：`hooks/tk_hs_monitor.js` / `hooks/tk_reconnect_light.js` 的 `poison` RPC；
  运行器 `scripts/tk_hs_monitor_run.py`、`scripts/tk_reconnect_light_run.py`。

### 15.2 握手缓冲页监控：第二次握手不复用同一页

第一次握手 buffer `0x52c11c000`（3215B），第二次 `0x52d1f9600`（3803B），
监控页零命中（accesses=0）⇒ 不能靠"复用握手缓冲页"抓 serializer。

### 15.3 malloc 窗口取证被 agent 限制

在 poison→二次握手窗口 hook `malloc` 记录 size 8..160 的分配栈，
脚本加载后即被销毁（进程级）、实验失败；与之前 `memset/memcpy` 全局 hook 同样，
**该魔改 agent 不兼容这类高频 libc hook，禁止再用**。

### 15.4 下一轮（第六轮）方案

1. 用 poison 重连窗口 + **Stalker** 跟踪网络线程（握手 tid 已知）的 **call 目标**
   （不需要栈回溯，能覆盖无 unwind 的 VM/JIT 代码）；
2. 采集"poison→第二次握手"窗口的 call 序列，并与同时长基线窗口 diff，
   找只在该窗口出现的 MusicallyCore 函数 → producer 候选；
3. 对候选函数做入参/返回/输出缓冲 hook，定位 18B 生成与 query/time 输入；
4. 若 Stalker 过重，备选：扩大握手瞬间线程栈扫描（整段栈 ±1~2MB）找 18B/24B 副本，
   或 hook Cronet 序列化函数。

---

## 16. 第六轮：真 producer 按需 oracle + 真实 token 结构收敛

### 16.1 真 producer token 可按需采集（重要工具）

用 `poison`（对当前 SSL* 写非法 WS 帧）触发重连，每次约 1.7–4s 产生一次**真实** frontier 握手，
稳定产出真 token；`hooks/tk_real_tokens.js` + `scripts/tk_real_tokens_run.py` 连续采 40 组，
带 **完整握手 URL 与时间戳**（`artifacts/real_tokens_20261020_182453.json`）。

### 16.2 初始握手 vs 重连握手 query 不同（模板分型原因）

- 首次启动握手 query 短（171B）：`/ws/v2?aid=...&x_fsdk_v=1.1.1`；
- 被 poison 后的重连握手 query 长（736B），追加了完整公共参数
  （ac/account_region/app_language/app_name/build_number/cdid/channel/current_region/
  device_platform/idfa/idfv/iid/locale/openudid/os_api/os_version/residence/tz_name…）。
- 两种 query 的模板 N 不同：
  - 短 query：`N = 009048859f69cceec4ba67b17cec99a5`
  - 长 query：`N = 009096c7c61b086eaae96ead9323ca72`（39/40 样本稳定）
  ⇒ **N 只由 query 决定，时间不改变 N**；再次确认 `token[P] = B(query) XOR (s(time)重复16次)`。

### 16.3 时间掩码 s(t) 的结构（两路同源）

- 真实 240 秒序列（oracle-block 路径）里：t 偶→奇时 `s(t+1)^s(t)=0x9b` 恒成立（120/120）；
  t 奇→偶时差值只取决于 t 的尾随 1 个数 k：k=1→0x9c(60次), 2→0x92(30), 3→0x8e(15),
  4→0xb6(7), 5→0xc6(3), 6→0x26(2), 7→0xd7(1), 8→0x91(1)。
  → 可推出低位系数 `a=[0x9b,0x07,0x0e,0x1c,0x38,0x70,0xe0,0xf1,0x46,…]`（前 7 个高置信）。
- **fake-time fallback token 仍带同一 s 结构**：time_sweep 低 256 个 fake 秒的 token
  连续差在 P 上恒为单字节，且差值与真实序列同族（只有 ±1 秒相位差）；
  ⇒ 虽 fake 时间会触发 fallback 分支，但 fallback 仍走同一时间掩码函数，
  **可以用 fake 时间任意探测 s(t)**（待解 fake→内部时间映射偏移）。

### 16.4 下一步（第七轮）

1. 用 fake-time 探测确定 fake→内部时间映射（当前低 8 位一致性给出 offset ≡ 63 mod 64，
   但高 bit 未定）；用针对性 fake 值（跨 256/65536 边界、单高 bit 翻转）拟合；
2. 拟合 s(t) 的 32 位仿射系数（真实 240 序列在低 bit 区已仿射一致），
   用 fake 探测补高 bit 系数；
3. 对固定 query：由一条真 token 标定 B(query)（`B_k = T[k] ^ s(t)`），
   再解析 2B trailer（现测 trailer 随时间变化，需单独建模）；
4. 合成纯算 + 用 40 组真 token 逐字节对拍。

---

## 17. 第七轮：真/假时间掩码分道，Foundation/仿射路线排除

### 17.1 真 token 模板再确认

39 条长 query 真 token（时间跨约 180s、多个进程）N 恒为
`009096c7c61b086eaae96ead9323ca72`；短 query 首握 N 为 `009048859f69cceec4ba67b17cec99a5`。
⇒ `token[P] = B(query) ^ (s(time) 重复 16 次)` 结构成立，B 只由 query 决定。

### 17.2 真 producer 的 s(time) 不是仿射、也不是标准 hash

- 39 条真 token：对 t 直接做 GF(2) 仿射拟合（33 未知）**失败**；
- 对 t+O（O=0..4096 全扫）再拟合仍**全部失败**；
- 39 条真 token 的真实 s 差与 MD5/SM3/SHA1/SHA256/CRC8/CRC32/FNV 等 760+ 候选
  （含 t±2 秒偏移）**全部不匹配**；
- 说明真 producer 的时间项是**非线性自定义函数**（与 oracle-block/fallback 的 s 不同源）。

### 17.3 fallback s 与真 s 不同源

- fallback（fake-time block token）低 256 秒数据在 (fake+O) 低位上是仿射一致的
  （O ≡ 63 mod 64），但 39 条真 token **不存在任何 O（≤4096）使其仿射一致**；
- 用真 token 序列对齐 fallback fake 序列（fake=t_i-k, k∈[-150,150]）**无命中**
  ⇒ 两路的 time mask 不是同一个函数（或至少不是简单时间平移）。

### 17.4 Foundation/base64 路线排除

poison 重连窗口内 hook `NSData dataWithBytes:length:`（18B）、
`base64EncodedStringWithOptions:`（24字符）、`NSString initWithData:encoding:`：
**0 事件**（`artifacts/nsdata_real_20261020_183033.json`）⇒ 真 token 不经过这些 Foundation 路径，
更可能是 C++ std::string/裸缓冲（与之前 EVP/自定义 b64 未命中一致）。

### 17.5 下一轮（第八轮）方案

1. **VM 解释器窗口对比**：hook `0x25FF3D90`（VM 入口，安全已验证），
   在 poison→第二次握手窗口抓所有 VM 程序（base/字节/tid/回溯），
   与基线窗口对比，找出只在重连窗口出现的程序 → 反汇编（`tk_r258e_vmdis.py`）→
   可能就是真 X-Cylons 生成程序；
2. 若命中，按其语义还原 query/time 输入与输出 18B；
3. 备选：C++ std::string/operator new 的低频定点 hook；或设备时钟前移采样扩窗。

---

## 18. 第八轮：VM 窗口取证成功，token 不在 VM 返回路径

### 18.1 惰性安装 VM 入口 hook 可行（关键工具）

启动时直接 hook `0x25FF3D90` 会让脚本/进程销毁；改为 **先 attach + SSL hook 等首握**，
再 RPC 动态 `Interceptor.attach` VM 入口（lazy install），稳定运行。

### 18.2 poison 重连窗口新 VM 程序

抓取基线（poison 前 2s）与重连窗口（poison→第二握手），共 913 个 VM 入口事件：

- 基线仅 1 个 program hash；重连窗口出现 **13 个新 program hash**；
- 调用栈集中在 `0x26099540/0x26099578`（br2 前 thunk 区）、`0x260D1B20`、`0x260D6xxx` 等 VM 调度函数；
- 全部 13 个程序前 128B 已落盘：`artifacts/vmwin_<hash>.bin` 及 `vmwin_<hash>_disasm.txt`；
- 典型程序：
  - `f590e8e4`：LDR32S/LDR64 入参 + XOR/SETLT 混合（像校验/摘要循环）；
  - `a31462dc`：ADDI + SHL 常量混合；
  - `a2423d98`：从 `0x26099578` (thunk) 调用，thunk 会把两个结果写回
    `a2-0xE9 / a3-0xD5` 常量（与早前 `sub_2609955C` 一致）。

### 18.3 组合 hook 限制与 VM 返回结论

- 同时 hook `br2(0x26099594)/thunk(0x2609955C)/VM`：poison 后脚本立即销毁（热路径冲突）→ 禁止组合；
- 只 hook VM 入口 + onLeave（1050 事件、两 token）：
  **没有任何 VM 返回/入参内存包含真 token（0 命中）** ⇒
  token 不是由 VM 调用直接返回的缓冲，而是在后续 header 序列化/封装阶段组装，
  或位于未捕获的输出结构里。

### 18.4 下一轮（第九轮）

1. 静态语义还原 13 个新 VM 程序（追加 dump 到 0x400–0x1000B，vmdis 全量反汇编），
   找含 16/18 字节输出、query/time 读取特征的程序；
2. 对 `slice_c` 中握手写栈函数（如 `0x272EC918`、`0x273F0A04`）做定点 hook，
   抓 request headers 结构，定位 X-Cylons 值所在 map 与写入方；
3. 比较连续两次 poison 重连的 new-program 集合，缩小到"每次必跑"的签名链。

---

## 19. 第九轮：设备时钟控制成功，真 producer 可按任意时间采样

### 19.1 设备时钟可控（重大工具）

- root SSH 下 `date -u MMDDhhmmYYYY` 可设系统时间（已验证）；
- `killall -STOP timed` / `-CONT timed` 可暂停/恢复 NTP 同步（`killall` 可用，`pgrep` 无）；
- 设时钟 +1h / +1day 后 poison 重连，**真 producer 仍能生成请求 token 并进入 SSL_write**
  （证书有效期足够；即使服务端之后拒绝也不影响客户端生成/发送请求头）。

实测（`scripts/tk_clock_probe.py`、`tk_clock_bits.py`）：

- +3600s：token `lAQCU1KPnPr/jvo5B7egN17m`（device ts 1792496101.9）
- 恢复后：token `zFxaCwrXxKKn1qJhX++KYQa+`（ts 1792492504.3）
- 42 组时钟位翻转采样（bits0–19，两 base）全部成功重连并抓到真 token
  （`artifacts/clock_bits_20261020_183836.json`）。

### 19.2 时间调用取证（秒 vs 毫秒）

`hooks/tk_time_ring.js` 记录握手瞬间最近 time/gettimeofday/clock_gettime：

- 每次握手前 gtod 秒值与握手 ts 一致（如 sec=1792496341 usec≈0.627s）；
- clock_gettime 用的是 `id=6`（CLOCK_MONOTONIC），不是 REALTIME；
- 一次 +1h/+1day 探针的 token 与 gtod sec 一一对应
  （`artifacts/time_ring_20261020_183932.json`）；
- 但 clock_bits 数据里存在 **同一 ts 秒却 token 不同** 的 2 组 →
  可能依赖**亚秒**（ms/usec）或签名时刻与 SSL_write 跨秒抖动，需下一轮分辨。

### 19.3 下一轮（第十轮）

1. 用 time override 在真 producer 路径上固定 `(sec, usec)`：
   - 同 sec 改 usec（如 0.1s vs 0.9s）→ 判断 token 是否依赖毫秒；
   - 同 sec 同 usec 重复 → 验证确定性；
2. 用 clock 位翻转 + gtod 精确 sec 重新拟合 s(t)（前面拟合用 ts_ms 近似，可能差 1s）；
3. 若 s 依赖毫秒，则纯算实现需复刻时间单位（可能为 ms）；继续解 s 的 32 位系数；
4. 必要时扩到更大时钟偏移（比特 20–26，注意证书有效期）补高 bit 系数。

---

## 20. 第十轮：真 producer 不响应 libc 时间 hook；毫秒/亚秒问题待定

### 20.1 真 producer 路径的时间覆盖无效

对真 producer 用 `tk_fake_time_real.js` 固定 `(sec,usec)` 后 poison 重连：

| 测试 | 固定时间 | 得到的 token |
|---|---|---|
| same_sec_usec100k_a | (S,100000) | Cpqczc… |
| same_sec_usec900k | (S,900000) | Ho6I2d… |
| same_sec_usec100k_b | (S,100000) | hRUTQk… |
| same_sec_usec150k | (S,150000) | hRUTQk… |
| sec+1_usec100k | (S+1,100000) | Ho6I2d… |
| no_override | 真实 | PKyq+/… |

- 同 (S,100k) 两次 token **不同**；同 sec 改 usec 结果也不稳定；
- gtod ring 显示 override 值确实被读到，但 token 不随其确定性变化
  ⇒ 真 producer 的时间源**不经过被 hook 的 libc gtod/time**（可能直接 syscall / 单调时钟+偏移缓存），
  或 token 还依赖其它随时间/随机的量。
- 结论：**libc 时间覆盖对真 producer 无效**，只能改系统时钟（date）。

### 20.2 系统时钟冻结实验（有噪）

用 `date -u` 每 80ms 循环把系统时钟钉在目标秒 T，再 poison 重连（`scripts/tk_freeze_probe.py`）：

- 多次探针的握手 ts 都落在同一秒（如 1792496460），但 token 有一个不同（mQkX… vs 6Xl/…）；
- 说明同一整秒内仍可能得到不同 token ⇒ **存在亚秒依赖或签名/写跨秒抖动**；
- 但 date 冻结循环存在竞态/生效延迟，ts 与目标 T 不一致，证据不足以定论。

### 20.3 下一轮（第十一轮）

1. 补 hook `clock_gettime(CLOCK_MONOTONIC, id=6)` 与 `__gettimeofday`/syscall 路径，
   验证"单调时钟+启动偏移缓存"假设（若真，则系统时钟改时不影响，需改 monotonic 偏移）；
2. 改进冻结：每 30–50ms `date` 设置并**回读验证**（`date +%s`），
   握手前后各采样一次，确保签名时看到目标秒；再测同秒重复 token 是否一致；
3. 若确认毫秒/亚秒依赖，需探明时间单位（ms/us/单调时钟），再拟合 s(t)；
4. 否则回到 producer 定位（可尝试 hook monotonic 读取点）。

---

## 21. 第十一轮：墙钟改变对 token 影响微弱 ⇒ 时间源可能是 monotonic/缓存

### 21.1 单次设时钟 + 立即重连（可验证）

`scripts/tk_clock_align2.py`：每次 `date -u` 设置并回读，随后立即 poison，抓 token + 握手 ts：

- 7 次探针（设定秒相差 1–4s、其中 3 次同秒）全部命中重连；
- 握手 ts 集中在 1792492921–1792492925（约 4 秒内）；
- **token 结果**：除首条（20tNHB…）和 p1（avr8ra…）外，
  其余 5 条全部相同 `8WFnNjfquZ+KqJ9cYtJgSDuD`，尽管握手秒不同、设定秒也不同。
- ⇒ 墙钟（date）改变**没有**带来对应 token 变化；真 producer 的时间源更像是
  **CLOCK_MONOTONIC / mach_absolute_time + 启动偏移缓存**，或时间值只在缓存刷新间隔更新。
- 这同时解释了 §20 中 libc time hook 无效、date 冻结/改时效果异常的多个现象。

### 21.2 下一轮（第十二轮，重点）

1. hook `clock_gettime(CLOCK_MONOTONIC, id=6)`、`mach_absolute_time`/`mach_continuous_time`，
   在返回值上加偏移 Δ，验证 token 是否随之确定性变化；
2. 若确认 monotonic 是时间源：用偏移做任意时间采样（类似之前的 clock 位翻转），
   解 s(t) 的 32 位结构；
3. 同时补全 gtod ring 抓取（本轮 ring 里 gtod 为空，需检查 ring 快照逻辑）；
4. 备选：回到 VM 程序静态语义（13 个新程序全量 dump + vmdis）定位时间读取点。

---

## 22. 第十二轮：静态定位 br2 调用者与 mode-handler 表

### 22.1 墙钟实验补充结论

§21 的 align2 实验（7 次单次设钟 + 立即重连）显示：
不同握手秒/设定秒下多数 token 完全相同（8WFnNj…），
进一步支持"真 producer 时间源非墙钟，可能是 monotonic/缓存，或对墙钟跳变有钳制"。

### 22.2 静态 BL 扫描：br2/https_core 的真实调用者

对 MusicallyCore `__BD_TEXT`（420MB）做向量化 BL 扫描（NumPy），得到：

- `br2 0x26099594` 静态调用点 3 处：`0x2609FA34`（block invoke）、
  **`0x260DEFB4`**、**`0x260E14F8`**；
- `https_core 0x260945D0` 调用点 3 处：`0x2609F93C`（block invoke）、
  **`0x260DFDC8`**、**`0x260E149C`**；
- 反编译这些真实调用者所在函数（`slice_sig.bin`，`ida_out/realpath_sig_*`）：
  - `sub_260E14B8(a1,a2,a3)`：`MEMORY[0x274F6B90](a1+224); br2(*(a1+216), a2, a3);` → 尾部跳转；
  - `sub_260E1454(a1,a2,a3,a4)`：同样形态，调用 https_core；
  - `sub_260DE5C8`：回调包装（调 a2() 后计算）。
  这些是注册/派发用的 **wrapper trampoline**（通过函数指针被调用，静态无直接 BL 引用）。

### 22.3 发现 br2 所在的 mode-handler 函数指针表

在 `__DATA` VA `0x18b1aa0` 找到保存 `0x26099594`（br2）的 8 字节函数指针，
同一表内相邻处理器：
`0x26096134, 0x260945d0, 0x260e0bec, 0x260dff8c, 0x260e129c, 0x260e0dbc,
0x260df280, 0x26099594, 0x2609a3a8, 0x260de3c0`，
表后还有指向 `0x18b1b20` 的子表（含小整数/描述符）。
⇒ 这是安全/签名 **mode→handler 派发表**，br2 是其中一个 mode 的 handler。

### 22.4 下一轮（第十三轮）

1. 在 `__BD_TEXT` 里扫 ADRP+ADD/LDR 引用 `0x18b1aa0`/`0x18b1b20` 的代码，
   反编译派发器，确定真实 frontier 握手走的是哪个 mode entry；
2. 顺藤找到调用 wrapper 的注册点（worker trampoline 被函数指针调用），
   以及传给 br2 的 `ctx(*(a1+216))` 是什么对象；
3. 结合 VM 程序全量 dump 反汇编，定位 18B 输出与 query/time 输入构造。

---

## 23. 第十三轮：mode0x171 br2 非 token 来源；表引用与 LCG 缓冲密码

### 23.1 启动期 br2 轻量取证

- 只 hook onEnter（无 onLeave、无 backtrace）时脚本稳定：首握手前只有 **1 次 br2 调用，mode=0x171(369)**，
  arg2 为二进制块（非 URL）；
- 对 mode0x171 加条件 onLeave 读 512B 返回 → **脚本/进程销毁**（该调用路径对返回读取不安全）；
- 改为 onEnter 记住 ctx/arg 指针、握手后在 RPC 线程再读内存：
  ctx(0x1080dfa70)/arg2/arg3 共 ~1KB，**均不含真 token**（base64 或 raw 18B 都无）
  ⇒ mode 0x171 的 br2 调用不是 X-Cylons 生产者（或其输出已释放/在别处）。

### 23.2 静态：模式表引用与 LCG 缓冲密码

- 对 `0x18b1aa0`（存 br2 指针的模式表）扫描 ADRP+ADD/LDR：6 处引用，
  集中在 `0x260C6F1C/0x260C6F38`（0x18b1a58）与 `0x260CD500/0x260CD544/0x260CD55C/0x260CD588`
  （0x18b1ab8/0x18b1b20/0x18b1b98/0x18b1bb8）；
- 反编译 `sub_260CD43C` 得到一个 **LCG-XOR 流密码**：
  - seed `0xDEADBEEF`，每 4 字节 `v = v*0x08088405 + 1`，`dst[i] = src[i] ^ keystream`；
  - 尾部不足 4B 按 `v3 >> (8*idx)` 逐字节 XOR，idx 按 0/1 循环；
  - 这是 MusicallyCore 内通用的缓冲加解密/字符串解混淆原语（LTC 常见）。
- `0x260C6C80` 附近是高度混淆的地址自混合派发代码（adr 取当前地址、位运算混成跳转目标），
  静态还原代价高。

### 23.3 下一轮（第十四轮）

1. **VM 入口 backtrace 与握手写栈关联**：重连窗口 VM 入口加 24 帧 ACCURATE backtrace（此前 10 帧稳定），
   找 bt 中出现 frontier 写栈函数（0x27339xxx/0x272Exxxx 等）的 VM 程序 —— 即 header 组装路径里的签名程序；
2. 对这些程序做全量 dump（0x1000B+）与 vmdis 语义还原；
3. 若命中，继续定位参数里的 query/time 与 16B 输出。

---

## 24. 第十四轮：VM 程序时序——13 个程序以 ~11ms 周期循环

### 24.1 方法

- 24/12 帧 ACCURATE backtrace 在重连窗口 VM 入口都会导致脚本销毁 → 放弃 backtrace；
- 改用**无 backtrace 时序版** `hooks/tk_vm_order.js`（lazy install，仅记 hash/ts/tid）：
  稳定运行，poison→hs2 窗口 2721 个 VM 入口事件、29 个 program、全部在握手线程（tid 47107）。

### 24.2 结果：13 程序固定顺序循环

窗口内（含握手后 300ms）同线程最后执行的程序呈**固定 13 程序循环**，周期约 11ms：

```
1a9683a4 → a31462dc → 65a55c6c → 648456c7 → 1c4e9c90 → fac6354
→ 45ebd61c → 1115b0f8 → e2ba6264 → f590e8e4 → a2423d98 → ae976ad0 → c17e5948 → 循环
```

- 该集合与第八轮 vm_window 抓到的 13 个新 hash **完全一致**（跨进程稳定）；
- 循环在握手**之后**仍在继续（dt 负值事件大量存在）⇒ 这不是一次性的 token 生成调用，
  更像安全 SDK 的**周期心跳/事件循环**（约 90Hz），X-Cylons 可能由该心跳周期计算并缓存；
- 13 个程序前 128B 已按 hash 落盘：`artifacts/vmorder_<hash>.bin`。

### 24.3 下一轮（第十五轮）

1. 对 13 个程序逐个做**单程序筛选 onLeave 抓参**（onEnter 记 hash，命中目标才在 onLeave 读
   x1 参数缓冲 256B），看是否有程序输出/参数含 16B/18B 或时间/query；
2. 优先顺序：`f590e8e4`（XOR/SETLT 循环）→ `a31462dc`（ADDI/SHL）→ `a2423d98`（thunk 程序）；
3. 同时把 13 个程序全量 dump（0x400–0x1000B）并 vmdis，寻找 16B 输出/时间读取语义。

---

## 25. 第十五轮：VM 摘要机入口曝光——query 被分块吸收

### 25.1 VM 程序全量 dump 完成

- `tk_vm_dump_all.js`（lazy、每程序 0x1000B）稳定抓到重连窗口 **28 个 VM 程序完整字节码**；
- 用字节前缀与旧 128B 快照对齐，**14/14 全部匹配**（f590e8e4→prog_2b483fb1_… 等），
  已生成逐个 `vmdump_all/dis_<tag>.txt` 反汇编；
- `f590e8e4` 反混淆结果：栈帧 0x3e0、大量 `MISC2C`（s1 pieces 装填）+ `LINKJ` 调用 →
  它是 **S1 程序 pieces 引导/装填器**，不是摘要本体。

### 25.2 关键：0x260D5C54 是摘要吸收机

hook `0x260D5C54`（x1 视为数据缓冲、x2 长度）在重连窗口抓到 174 个不同 32B 前缀：

- **query 字符串分块**被逐段吸收（x2=0x40 的 64B 块）：
  `version_code=43.8.0&language=zh...`、`34332e382e30266f705f726567696f6e3d...`、
  `746f7265266d63635f6d6e633d26747a5f6f66667365743d3238383030266465...` 等；
- 还有 JSON 体分块（`cached_plugins`、`install_id`、`cached_time` 等）和 32B 中间值：
  `08e30de81dcc833d848c817966d53f86…`、`41b90c0a2675a87e…` 等；
- 出现 **`d41d8cd98f00b204e9800998ecf8427e` = MD5("")** 常量；
- 已知签名 key `b82dc679…`（n=40）与 0x44/0x8 小长度调用也在列。
- x0 = 固定 ctx（0x170c2b6f0），x3 为状态/提示值；同一进程内 ctx 固定 ⇒
  这是一个**逐块 update 的摘要/签名吸收函数**，frontier query 正在被它吸收。

### 25.3 结论与下一轮（第十六轮）

- X-Cylons 的 16B 块 B 很可能 = **query（或 query+key）的摘要**，由该 VM 机吸收计算；
- 下一步：重挂该入口时按 x2 长度读**完整缓冲**（≤512B）并记录时序，
  在 hs2 前窗口重建**严格按顺序的摘要输入流**；
- 用该输入流对 B 做标准/变体摘要假设检验（MD5/SM3/HMAC/SM3-HMAC/带 key 前缀等），
  命中即得纯算公式；不命中则用 VM 反汇编/仿真还原该摘要程序。

---

## 26. 第十六轮：0x260D5C54 语义定性 = SM3 压缩原语

### 26.1 全缓冲取证（24 个近窗口事件）

`tk_absorb.js` 按 x2 长度读完整缓冲，poison→hs2 窗口 523 事件，hs2 前 700ms 的尾部序列：

- `aid=1233`、`0000000000000000`、`[K 32B][4B nonce][K 32B]`、`725c243380000000`；
- 其中 68B = **`sign_key ‖ LE32(rand2) ‖ sign_key`**，与 X-Argus 的
  `fill_keystream = SM3(sign_key ‖ LE32(rand#2) ‖ sign_key)` 输入**完全一致**；
- 更长事件为 query 字符串 64B 分块（`lc_id=466012054&platform=iOS...`、`code=438034&aid=1233...`、
  `7687495845939906062&bd_did=...`）与 `...mode=2` + `0x80` 填充块；
- 4 个不同 4B nonce：`a5ac2e5c / dda11006 / 3197a909 / faa6b91c`（每次签各抽一次 rand2）。

### 26.2 语义实锤：SM3 压缩原语

结合 `docs/vm/VM_INTERPRETER_SPEC.md` 与 `tk_sm3.py`：

- `0x260D5C54` = **SM3 压缩原语**（函数范围 0x260D5C54–0x260D6048，CFF 平坦化 + 蹦床）；
- `tk_sm3.py` 的 IV/T 常量已与设备材料逐字节验证；SM3(query)、SM3(0x00×16) 等
  blob32 材料来自它；生产器 `0x260CF040` 为 SM3 final 包装；
- ⇒ 我们看到的"吸收"就是 SM3 的 64B 块压缩；X-Cylons 的 16B 块是这条 SM3/LTC 流水线的后级产物。

### 26.3 直接假设检验（未命中，已排除）

对 hs1/hs2 两条真 token 的 16B 块，测试了 20+ 种构造（SM3(q)、SM3(K‖q)、SM3(q‖K)、
SM3(K‖SM3(q))、HMAC-SM3(K,q/q,K)、MD5(q) 等，含逐字节 XOR 常量吸收），**全部 0 命中** ⇒
16B 块不是这些简单摘要，而是 SM3→LTC 流水线的后级（拼接/加密/掩码）结果。

### 26.4 下一轮（第十七轮）

1. 重挂 `0x260D5C54`：onEnter 读 **x0 状态 40B（SM3 state+计数）+ x1 64B 块**，onLeave 读 x0 后态，
   记录严格顺序；
2. 用 `tk_sm3.py` 离线重放该序列，验证 `state_after = SM3_compress(state_before, block)`，
   从而拿到 hs2 前所有 SM3 摘要输出（blob32_1=SM3(query)、blob32_2=SM3(body)、keystream32…）；
3. 用这些 32B 输出与 4B rand2 复跑 X-Argus 纯算的 AES-128-CBC 信封分支，
   测试 X-Cylons 16B = AES(K_ws,IV_ws,plaintext) 的各种派生（WS 专用 key/IV），
   对 2 条 token 求交验证。

---

## 27. 第十七轮：SM3 状态级重放成功（含真实摘要输出）

### 27.1 状态布局与算法验证

`tk_sm3_state.js` 抓 `0x260D5C54` 的 x0 前/后态（40B）与 x1 64B 块：

- 状态布局 = **[8B LE 总消息长度][32B SM3 状态 V，按 32-bit 小端字序]**；
- 用标准 SM3 压缩函数（IV 标准：…b0fb0e4e）重放：`V2 = compress(V1, block)`，
  与设备态**逐字节一致**（457/457 全部事件）；
- 例：状态 `d9020000 00000000` → 长度 729 = 长 query 字节数；首块 V = 标准 IV。

### 27.2 重放的摘要输出（hs2 前窗口）

按 V 链正确分组后得到一批真实摘要（标准 SM3 BE 输出）：

- `SM3(0x00×16)` = `106e34a2b8c7bb13156cfdd0d91379dc…`（设备材料验证一致）；
- 多条 `SM3(sign_key ‖ LE32(rand2) ‖ sign_key)`（68B 消息，Argus fill_keystream 同式），
  每条 rand2 各自不同（如 `725c2433…` 是 K 尾 4 字节，作为 68B 消息的末块填充）；
- 长 query/param 串的 SM3（466/261/488/235B 等）、`SM3(host参数串)`、
  `SM3(aid=1233&source_type=…&group_id=…)` 等；
- 说明 LTC 签名机就是一串 **标准 SM3** + 后级 LTC 流水线。

### 27.3 token 16B 块与这些摘要的组合检验（未命中）

用 2 条真 token 的 16B 块，对照：
- 所有 keystream 摘要（32B）的任意 16B 截取 + 逐字节 XOR 常量；
- 所有 query/param 摘要的任意 16B 截取 ± XOR 常量；
- `keystream ⊕ 摘要/明文` 组合。
**全部 0 命中** ⇒ X-Cylons 的 16B 不是这些摘要的直接截取/XOR，
仍缺 **WS 专用 key/IV 或后级 AES/掩码步骤**。

### 27.4 下一轮（第十八轮）

1. 取 WS 配置材料：`TTKConnectionConfigurationServiceImpl` 的 **appKey**（文件 VA 0x26F1A05C）
   与 ws URL 里的 `access_key=6f65f0bda135b22d23721af1da72c8bc`，作为候选 K_ws；
2. 用 K_ws 派生（SM3(K_ws)、SM3(K_ws‖rand2)、access_key 直接作 AES key 等）
   实测 `AES-128-CBC` 对 token 16B 的解密，检查明文结构（是否 SM3/query 相关）；
3. 同时 hook **MSSDK/BDUGFrontier 的 header 注入点**，直接抓 X-Cylons 的生成调用
   （在 hs2 前 100ms 的调用链上）。

---

## 28. 第十八轮：AES 核 hook 就绪；本轮未命中握手窗口

### 28.1 已完成

- 复查第 27 轮 SM3 轨迹：**状态布局/压缩重放 457/457 逐字节一致**（标准 SM3），
  得到 hs2 前全部摘要（含多条 `SM3(K‖rand2‖K)` 与 query 分块摘要）；
- 对 token 16B 块做全轨迹状态/摘要的单值、逐字节 XOR 常量、两两异或组合搜索
  （1488 个候选 16B）→ **0 命中**，排除"直接是某个 SM3 中间态/摘要/两摘要异或"；
- 用 WS access_key（hex/ASCII 两种）作 K_ws，对最近 4 条 `SM3(K_ws‖rand2‖K)` 摘要、
  以及 AES-128-CBC 解密（key=access_key/K32/sm3(access_key)，IV=0/IV_ARGUS/AK）做检验 → **0 命中**。

### 28.2 AES 核 hook 就绪（待命中握手）

- 新 hook `hooks/tk_aes_ws.js`：挂 AES CBC 循环 `0x25FC6CF8` 与块函数 `0x25FC6568`，
  记录 x0..x5 指针及各 64B 内存（330+ 事件/轮）；
- 与 `tk_real_tokens.js` 组合的 runner `scripts/tk_aes_ws_run.py` 已可跑；
- **本轮运行 50s 内未出现 frontier 握手**（hs1=0，可能网络/WS 门控状态），
  未拿到 token 与 AES 事件的对齐 ⇒ 下一轮需先恢复/触发 frontier WS 连接，再做匹配。

### 28.3 下一轮（第十九轮）

1. 重启 App 后先确认 frontier WS 连上（或直接 poison 触发）；抓 hs1/hs2 token 与
   AES 核事件（时间窗对齐 hs2±300ms），搜索 token 16B/18B 是否出现在 AES 核入参/输出；
2. 若命中：从该 AES 调用上下文提取 key/IV/plaintext，纯算 = AES-128-CBC + 已还原的
   SM3/rand2 材料；
3. 若不命中：转 hook AES 核的调用者（CBC 栈回溯）与 MSSDK/frontier header 注入点。

---

## 29. 第十九轮：完整握手头取证 & 跨头比对

### 29.1 完整握手请求头抓到

`hooks/tk_hs_full.js`（SSL_write 明文 8KB）成功抓到 hs1/hs2 完整请求：

- hs1（短 query，3215B）：`Host/Connection/.../X-Cylons/Sec-WebSocket-Key/...`；
- hs2（长 query，3771B）：多一个 `x-tt-pba-encode`，X-Cylons 值随之变化；
- **请求头里只有 X-Cylons 一个安全头**（无 X-Argus/Gorgon/Ladon/Khronos）⇒
  WS 专用安全头独立由 MSSDK 生成。
- hs2 实例：token `7Hx6Kyr35IKPDoJBf8+wWiae` → raw
  `ec7c7a2b 2af7e482 8f0e8241 7fcfb05a 269e`（16B 块 + 2B trailer）。

### 29.2 跨头比对：无派生关系

将 hs2 的 16B 块与请求内所有其它头值（base64/hex/ascii 解码）做：
- 完整 16B 子串搜索；
- 任意 16B 窗口逐字节 XOR 常量搜索。
**0 命中** ⇒ X-Cylons 不是任何同请求头值的直接切片/单字节掩码。

### 29.3 AES 核排除（本窗口）

- 改进为"每次重连尝试前装载、失败卸载重试"的 AES CBC hook（`scripts/tk_aes_ws2.py`），
  成功抓到 hs1/hs2 + 10 个 AES CBC 事件；
- 这些事件 x0 固定（0x170f438e0/0x1719cdce0）、x5=2/5 周期调用，属设备遥测/网络加密流，
  **与 X-Cylons 无关**（token 块不在任何 AES 入参里）。

### 29.4 下一轮（第二十轮）

1. **MSSDK ObjC 面直取**：枚举 MSSDK 类（`MSBOV/MSConfigOV/MSManagerOV/MSModelCa*` 等）
   的方法清单，筛 sign/encrypt/token/header 相关方法；
2. 在重连窗口 hook 这些方法 onLeave，读取返回的 NSString/NSData，
   过滤 24 字符 base64，匹配握手 X-Cylons ⇒ 直接抓生成函数与输入参数；
3. 若命中，回到 LTC/SM3 材料解释参数并落纯算。

---

## 30. 第二十轮：MSSDK ObjC 运行时枚举受阻，转静态元数据

### 30.1 运行时 C API 枚举结果

- `hooks/tk_objc_list.js`（NativeFunction 正确签名后）能拿到
  `objc_getClass/class_getName/class_copyMethodList/method_getName/sel_getName`；
- 但实际调用时报 **`access violation` / `breakpoint triggered`**（对 `MSManagerOV` 等
  App 类与 `TTKConnectionConfigurationServiceImpl` 均如此）；
- 已排除签名/参数数量错误（逐个修正仍复现）⇒ 该魔改 agent 下从 RPC 线程直接调 ObjC runtime
  取类/方法表不可靠；`MS*` 前缀扫描也会拉到大量系统框架类（MediaPlayer 等）且同样报错。

### 30.2 下一轮（第二十一轮）

1. **静态 ObjC 元数据**：从 MusicallyCore/`headers/`（jtool2/dsdump 产物）里解析
   MSSDK/BDUGFrontier/TTK 类的方法名与 IMP 地址（classlist → class_ro_t → method_list），
   绕开运行期 runtime C API；
2. 得到候选方法 IMP 后，在重连窗口用 **IMP 直接 Interceptor.attach**（无需 ObjC 调用），
   onLeave 读取返回对象/字符串，过滤 24 字符 base64 匹配 X-Cylons；
3. 备选：hook `objc_msgSend` 并在窗口内按 selector 名过滤（sel_getName 只读字符串，
   风险低于类枚举）。

---

## 31. 第二十一轮：静态头文件缺失；发现既有可用 ObjC 枚举脚本

### 31.1 现状

- `projects/tiktok/headers/` 为空（无 jtool2/dsdump 类转储可用）；
- 全仓搜索 `MSManagerOV/MSConfigOV/MSBOV`，命中的只有：
  - `artifacts/objc_class_probe.json`（历史类名普查结果，**只有类名列表、无方法/IMP**）；
  - `binary_analysis/MusicallyCore.til`（IDA 类型库，含类名字符串，非方法表）；
  - 本轮/历史 objc_list 产物；
- 本机无 dsdump/jtool2/class-dump 可执行文件；设备侧未验证。

### 31.2 关键发现：历史脚本已证明运行期 ObjC 枚举可行

- `hooks/tk_r278_wscensus.js`：用 `objc_getClassList + class_getName` 做过
  WS/frontier 相关类普查（历史成功产物 `objc_class_probe.json`）；
- `hooks/tk_ui_login.js`：完整使用 `objc_getClass/class_copyMethodList/method_getName/
  sel_getName/class_getInstanceMethod/method_getImplementation`，并**经 dispatch_async_f
  投递到主线程执行**（注释明确"主线程执行"）——说明 RPC 线程直接调 ObjC runtime 不稳，
  主线程/带 autorelease 路径可行；
- 本轮末设备 attach 出现 `NotSupportedError: unexpected error while resuming process`
  （agent/进程被前几轮实验拖入 wedge），需 kickstart + 重启 App 后再做。

### 31.3 下一轮（第二十二轮）

1. kickstart agent + 重启 App，先跑 `tk_r278_wscensus.js` 验证运行期枚举恢复；
2. 复用 `tk_ui_login.js` 的**主线程 dispatch** 模式，枚举
   `MSManagerOV/MSBOV/MSConfigOV/TTKConnectionConfigurationServiceImpl` 的方法名与 IMP；
3. 对候选 IMP（名字含 sign/encrypt/token/header 或全部方法）在重连窗口做
   onLeave 返回对象扫描，匹配 24 字符 base64 X-Cylons。

---

## 32. 第二十二轮：主线程枚举成功，拿到 MSSDK/WS 配置方法表

### 32.1 主线程 dispatch 枚举成功

- 新脚本 `hooks/tk_mssdk_enum.js`：`dispatch_async_f(_dispatch_main_q)` 下用
  objc runtime C API 枚举类方法 + IMP，稳定成功；
- 拿到关键类/方法/IMP（运行期地址）：
  - `MSManagerOV`：init/setIDFA/setDeviceID/setSessionID/whoisGame:withType: 等；
  - `MSBOV`：**类方法 `+a:info:`**（IMP 0x12ab63b7c，疑似 MSSDK 通用安全取值 API）；
  - `MSConfigOV`：完整配置 getter/setter（installID/sessionID/licenseStr/ovRegionType…）；
  - `TTKConnectionConfigurationServiceImpl`：**`appKey`(IMP 0x12bac605c)**、`fpid`、`webSocketURLs`；
  - `BDUGFrontierManager/Service/CommonUtils`：连接/配置/通知相关方法。

### 32.2 hook 探针（重连窗口）

- 新脚本 `hooks/tk_mssdk_probe.js`：主线程枚举定位 IMP 后直接
  `Interceptor.attach`：`+[MSBOV a:info:]` onEnter/onLeave 抓参/返回，
  `appKey` getter onLeave 抓返回字符串；
- 实测 hs1/hs2 均抓到，但**窗口内这两个方法都未被调用**（ev 只有 install 记录、
  appKeys 为空）⇒ X-Cylons 生成或 appKey 读取发生在**启动早期**（hs1 之前），
  或走其它 API。

### 32.3 下一轮（第二十三轮）

1. **启动即挂**：脚本加载后（hs1 前）就 hook `appKey/webSocketURLs` getter 与
   `+[MSBOV a:info:]`，抓 App 启动期 MSSDK 配置与安全取值调用；
2. 若拿到 appKey → 作 K_ws 候选，回到 SM3/LTC + AES 纯算检验；
3. 同时尝试**直接调用** `+[MSBOV a:info:]`：主线程 msgSend，参数
   (NSString key 候选 "X-Cylons"/"x-cylons"/…, NSDictionary info 含 url/query)，
   看返回是否 24 字符 token ⇒ 得可控 oracle 后逆参数语义。

---

## 33. 第二十三轮：抓到 WS appKey 与 MSSDK 回调注册

### 33.1 启动期 hook 战果

`hooks/tk_mssdk_probe.js` 早装 + 三 getter hook（appKey/fpid/webSocketURLs），
`scripts/tk_mssdk_probe_run.py` 实测：

- **appKey = `e1bd35ec9db7b8d846de66ed140b1ad9`**（16B hex，TTKConnectionConfigurationServiceImpl）；
- `+[MSBOV a:info:]` 在启动期被调用一次（hs1 前约 1.3s），入参 info 字典：
  `{ "http_callback" = 5019443784; "ws_callback" = 5019443800; }`
  —— **MSSDK 向 App 注册了 http/ws 两个回调**；该调用 ret 为空；
- appKey 仅做过简单 SM3/MD5/前缀构造检验（未命中），需要配合回调数据再算。

### 33.2 回调 hook 尝试（两次未命中启动窗口）

- 第一版在 onEnter 里直接 msgSend 解析字典 → **干扰 MSSDK 初始化**，App 不连 WS（hs=0）；
- 第二版改轻量 onEnter（只存 info 指针）+ 主线程后解析；但 MSSDK 类可枚举时已过启动调用
  （install 时间晚于 hs1），**错过 `a:info:` 那一次调用**（cb=0）。

### 33.3 下一轮（第二十四轮）

1. 用**静态偏移**窗口问题：先测出 `MSBOV a:info:` / `appKey` getter 的
   `IMP − MusicallyCore.base` 固定偏移（启动瞬间直接 `Interceptor.attach(MBASE.add(off))`，
   不等类枚举）；
2. 启动瞬间挂 `a:info:` 轻量 hook → 存 info 指针 → 主线程解析回调 → 挂 http/ws callback；
3. poison 重连后抓 callback 入参/返回，匹配 X-Cylons（尤其 ws_callback 返回值）；
4. 设备附加需先 kickstart（本轮末又出现 attach timeout）。

---

## 34. 第二十四轮：静态偏移启动即挂成功，MSSDK 回调已注册但 WS 期间未调用

### 34.1 静态偏移测得（IMP − MusicallyCore.base）

- `MSBOV +a:info:` = **0x25fb7b7c**
- `TTKConnectionConfigurationServiceImpl appKey` = **0x26f1a05c**（与 R276 文件 VA 一致）
- `MSManagerOV/MSConfigOV/BDUGFrontier*` 全表已落盘 `artifacts/mssdk_offsets_*.json`

### 34.2 启动瞬间 hook 成功（本轮实测）

`hooks/tk_msbov_final.js`（load 时按静态偏移立即 attach，不等类枚举）：

- 启动期抓到 appKey：`e1bd35ec9db7b8d846de66ed140b1ad9`（ts 早于 hs1 ~4.4s）；
- 抓到 `+[MSBOV a:info:]`：infoPtr=0x28101a600，**在 onLeave 内就地解析**（返回后字典即释放，
  后解析会 access violation）：
  `http_callback = 5020754504`、`ws_callback = 5020754520`；
- 回调运行期地址 `0x12b42a248` / `0x12b42a258`，据此算静态偏移
  **0x2626248 / 0x2626258**（下一轮可静态反汇编）；
- 回调 hook 已成功挂上（cbs=2），但**hs1/hs2 重连窗口内两个回调都未被调用**（cb=0）
  ⇒ MSSDK 注册的 http/ws callback 不是 frontier WS token 的直接生成路径
  （或只在其它网络请求时触发）。

### 34.3 下一轮（第二十五轮）

1. 静态反汇编回调 stub（VA 0x2626248/0x2626258）看其调用去向；
2. 尝试**直接调用** MSSDK 安全取值 API（`MSBOV a:info:` 已注册后的某个 get 类方法，
   或 MSManagerOV 方法）构造可控 oracle；
3. 或回到 SM3 全轨迹：对同一 token 的完整 SM3 序列（含末块/终态）与 token 16B
   做更系统的后级映射搜索（置换/字节序/多状态组合）。

---

## 35. 第二十五轮：memcpy stub 过滤抓 token 拷贝（受环境阻塞）

### 35.1 方法

- hook 应用自带 `memcpy` stub（静态 VA **0x274f9e90**），在重连窗口 arm：
  只对长度 16/18/24/32 的调用记录 src/dst 内容与回溯（后续收紧为
  **24 字符 base64 正则** + 命中才抓 ACCURATE 回溯），目的：抓 X-Cylons
  24 字符值/16B 块被拷贝的瞬间 → 回溯直接定位生产者。

### 35.2 本轮结果

- 第一版（不过滤、无 bt）：抓到 300 条（cap）但大部分是 MMKV/SQL/TTNet 噪声
  （`flushTrackV3MMKVIntoSql:`、`gurdLogLevel:logMessage:`、域名串等），
  在 token 拷贝前就被 cap 占满；
- 第二版（严格 24 字符 base64 过滤 + bt）：**未能运行** —— 设备 `re.coreload.svc2` 变为
  未运行状态（`launchctl list` 显示 `- -9`），Frida 27045 握手失败
  （`TransportError: the connection is closed`），SSH 本身仍可连；
- 需先恢复 agent：`launchctl kickstart -k system/re.coreload.svc2`、确认
  `launchctl list` 有 PID、主机 27045 监听，再重跑过滤版。

### 35.3 下一轮（第二十六轮）

1. 恢复设备 agent/relay（必要时重启 App），重跑过滤版 memcpy trace；
2. 命中 token 24 字符拷贝 → 用回溯地址（静态偏移）反汇编生产者函数，
   定位 18B 生成算法与 query/time 输入构造；
3. 若仍无命中，改 hook `std::string` 构造/赋值或 BoringSSL 写入前的 header map 操作。

---

## 36. 第二十六轮：memcpy stub hook 不稳定；回调"指针"实为数据域

### 36.1 memcpy stub hook 复测

- agent 恢复（coreservd pid 正常、27045 监听）后重跑过滤版：
  - 无 bt 版：**脚本在 hs1 前即销毁**（hook 该 stub 会破坏 App，疑似该 stub 被
    agent/Frida 自身使用或重入）；
  - 有 bt 版：同样在窗口内销毁。
- 结论：`0x274f9e90` 这个"memcpy stub"不适合做挂钩点（会破坏进程）。

### 36.2 MSSDK 回调地址复核

- 回调运行期地址 0x12b42a248/0x12b42a258 减去模块基址 0x105104000 =
  **0x2626248 / 0x2626258**，落在 **`__DATA`** 段（0x17bc000–0xe450000），
  不是代码段 ⇒ MSSDK `a:info:` 里注册的 `http_callback/ws_callback` 数值是
  **数据/句柄**（NSNumber 值），不是可调用函数指针；此前"回调 hook 未命中"合理。
- 这条 MSSDK 回调线判定为**非 token 生产者**。

### 36.3 下一轮（第二十七轮）

1. 改钩 **HTTP header 设置层**：运行期枚举
   `NSMutableURLRequest setValue:forHTTPHeaderField:`（或 TTNet/CFNetwork 对应函数），
   hook 后抓 (field, value)，在重连窗口匹配 X-Cylons → 得到注入点与调用栈；
2. 若 NSURLRequest 路线无效，试 `CFHTTPMessageSetHeaderFieldValue` /
   BoringSSL `SSL_write` 前的 header map 构建函数（从写栈 0x27338xxx 反推）；
3. 静态：从 `slice_c` 写栈函数继续反编译 header 序列化层，找 X-Cylons 值来源。

---

## 37. 第二十七轮：堆扫描崩溃；离线 s(t) 候选全不匹配

### 37.1 握手瞬间堆扫 token（失败）

- `hooks/tk_tokenscan.js`：SSL_write 检测到握手后，对全部 `rw-` 范围
  `Memory.scanSync(token 24 字符)` 并抓命中点前后 160B 上下文，计划构建 token 引用对象图；
- 实测两次均在扫描中 **script destroyed / App 崩溃**（全堆 scanSync 在 iOS 上触发
  Jetsam/内存压力），该路线不可用。

### 37.2 离线反解 s(time) 与 B(query)（无命中但数据就绪）

- `scripts/tk_offline_solve.py`：汇总历史 `real_tokens_*`（39 条同 query 真 token，跨 ~180s）
  与 `hs_full_*`，按完整 query 分组；
- 对每组检验候选时间函数 s(t)：SM3/MD5 的时间表示（dec/hex/LE4/BE4/LE8）各字节位置、
  digest 异或、时间字节、popcount 等 **306 个候选**；
- 判定：若 `token[0] ^ s(t)` 在同 query 组内恒定则命中 —— **0 候选命中**
  （符合"LTC/VM 定制时间掩码"判断；简单摘要时间函数可排除）；
- 数据/脚本已就绪，后续可扩展候选（LTC cipher 输出 byte、SM3(key‖time‖key)、
  ARX 机器首字节等）或用真机同 query 密集样本求解。

### 37.3 现状与下一轮（第二十八轮）

- 动态路线（memcpy stub、全堆 scan、MSSDK 回调）均因崩溃/句柄非代码被排除；
- 下一步二选一：
  1. 继续静态：对 `tk_arx_pure.py`（SM3/ARX 纯复刻）尝试复现 **时间掩码生成**
     （给定 time 与 sign_key，输出 mask 字节），用 39 条同 query 真 token 做逐字节对拍；
  2. 若仍不通，整理最终报告 + 最小取数方案（按目标 fallback 条款）。

---

## 38. 第二十八轮：扩展候选全灭；最终报告与最小取数方案落盘

- `scripts/tk_offline_solve2.py`：在 39 条同 query 真 token 上扩展 **1350 个时间掩码候选**
  （keyed SM3：`SM3(K‖t)`/`SM3(t‖K)`/`HMAC-SM3(K,t)`/`SM3(AK‖t)`/`SM3(t‖AK)`/
  `SM3(SM3(t))`/`MD5(K‖t)`，多种时间编码 × 全位置 + XOR 归约）→ **0 命中**；
  ⇒ 时间掩码 s(t) 是定制 LTC/VM 函数，非任何简单摘要时间函数；
- 已产出：
  - 最终报告 `docs/X_CYLONS_FINAL_20261020.md`（结构/生产者机/排除路线/最小取数方案/证据索引）；
  - 交接证据包 `artifacts/x_cylons_final_evidence.json`（模型 + 初始金样本 + 48 条真 token
    的 raw/head2/block16/tail2/query/ts）；
- 结论：**纯算闭环未完成**；剩余 2 轮继续尝试静态 LTC 掩码反演，或按 fallback 收口。

---

## 39. 第二十九轮：结构模型修正 + 掩码反解穷举

### 39.1 真 token 结构修正（关键）

用 39 条同 query 真 token（`real_tokens_20261020_182453.json`）复验：

- **P = {0..13,16,17}（16 个位置）**：跨时间差 `token[t][k]^token[t0][k]` 在 P 上恒等
  （39 条全 True）⇒ 时间掩码 s(t) 是**单字节 XOR 作用于 P 的每一位**；
- 但**同一 token 内 P 的 16 个字节并不全相等**（0/39 全等）⇒ 模型是
  `token[k] = B_k(query) XOR s(t)`，**B 逐位任意**；旧文档 §7"P 全相等"是
  oracle-block 路径（不同 token 族），不适用于真 token；
- 特殊位（不在 P）：`T15 = v XOR C(query)`（组内 39/39 恒定：C=0xBD；另一 query 组 C=0xB6）；
  `T14 = f(v)`（组内按 v 单值、无冲突）；v = T[0]。

### 39.2 时间掩码 s(t) 穷举（0 命中）

`scripts/tk_mask_solve.py` 在 39 条同 query 组上：

- CRC8：全 256 poly × 5 种时间编码（dec/hex8/LE4/BE4/LE8）→ **0**；
- 移位/乘法形式 `((t*C)>>k)&0xff`（C 采样含常用乘数）→ **0**；
- 低字节/高字节直取 → **0**；
- 把 time 塞进 SM3 块（`t`、`K+t`、`t+K`、`AK+t`、`K+t+K`）取各位置 → **0**；
- ⇒ s(t) 是定制 LTC/VM 字节函数；简单函数族可全部排除。

### 39.3 结论

- 18B 纯算闭环**未完成**：还缺 s(t) 的定制函数本体与 B_k(query) 的生成式；
- 已确认的完整模型、生产者机、证据与最小取数方案见
  `docs/X_CYLONS_FINAL_20261020.md` 与 `artifacts/x_cylons_final_evidence.json`；
- 剩余轮次：按目标 fallback 收口（不再重复已付代价的动态 hook 路线）。































---

## 40. 第三十轮：设备恢复 + PC 代理链路 + oracle 修复 + 真实路径结构

### 40.1 设备恢复（userspace reboot，保越狱）

- 设备 14 天 uptime、压缩池 ~1.8GB、load 180–240，App 启动必被 watchdog/Jetsam 杀；杀 daemon/respring/`memory_pressure` 全无效。
- 经用户批准执行 `launchctl reboot userspace`：**10s 内 SSH 恢复、`/var/jb` 引导自动恢复**（`re.coreload.svc2`/`re.frida.server` 自启），内存 free 从 8% → 40–48%，load 回落 <5。
- **结论：palera1n rootless 的 userspace reboot 保越狱可行**（本次实测；kernel 补丁未丢，bootstrap 自动拉起）。

### 40.2 PC 代理出口

- 设备系统代理早已配置为 `127.0.0.1:7892`（HTTP/HTTPS，三个 Wi-Fi service 全配；`/var/preferences/SystemConfiguration/preferences.plist`）。
- 缺的是反向隧道：重建 `ssh -N -R 7892:127.0.0.1:7892` 后，设备侧 `bash /dev/tcp/127.0.0.1/7892` CONNECT `www.tiktok.com:443` 返回 200。
- 隧道生效后 App 网络恢复（SSL_write nw 0→543/860），feed 正常加载。

### 40.3 oracle block invoke 修复

- 探测：`TTNetworkManager` 实际类 = `TTNetworkManagerChromium`；`addSecurityFactorBlock` 返回的 block 是合法 heap block，isa 在 shared cache，`+16` = invoke = **0x2609F678**（与静态定位一致）。
- 之前 access violation 的原因：**新启动进程里 block/上下文未就绪**（attach 后立即调用）。修复：等 App 完全初始化（>15–20s、真实网络就绪）后调用。
- **现状：oracle 可用**，`sign(wss URL)` 返回 `{X-Cylons: "..."}`，耗时 ~1ms（`artifacts/oracle_ok_*.json`）。

### 40.4 oracle 的输入依赖（受控实验）

- 同秒同 URL 重复调用 → token 完全相同（确定）。
- **只依赖 URL 的 query 部分**：`wss://a`、`wss://b`、`wss://frontier.tiktokv.com/ws/v2` 等无 query 的 URL token 全部相同；
  带 `?aid=1233` 与 `?aid=1234` 等则不同。路径/host 不影响。
- 同秒内不同 query、跨秒同 URL 均符合 P={0..13,16,17} 单字节掩码模型（跨秒 P-uniform 11/11）。
- 对 query 串的 20+ 种编码 × md5/sha1/sha256/sm3(含 K 前缀/后缀) × 3 种布局做同秒多 URL 常量检验：**0 命中** ⇒ oracle 路径的 B(query) 也不是简单摘要。

### 40.5 空 query 时间序列（301 秒）

- `artifacts/oracle_time_20261020_222812.json`：每秒 1 次，301 个 token（同 URL、无 query）。
- P 位差相对首样本 **300/300 全一致**（单字节时间掩码 s(t)）。
- 周期检验：t mod 256 冲突 45 个残基；mod 128/64/32/60/16… 全冲突；mod 512/1024/3600 无冲突（样本不足一个周期）。
- 相邻秒差序列呈 **4 相位结构**：`[0x9b, 0x9c, 0x9b, X]` 循环（X 每 4 秒变化），说明 s(t) 的字节推进具有低位相关的进位结构（类似字节计数器过非线性变换），非简单周期表。
- 候选函数族（md5/sha1/sha256/sm3 × 5 种时间编码 × 多偏移、K 前缀/后缀）**0 命中**。

### 40.6 真实握手路径（与 oracle 不同！）

- 真实 `/ws/v2` 握手请求确实带 X-Cylons（`artifacts/wsreq_*.json`；例 token `N6d/...`、`kwPb...`、`foZe...`）。
- **同秒、同 URL 下 oracle token ≠ 真实握手 token**（`artifacts/oracle_fidelity_20261020_222906.json`：
  real `FoZek4l/2vjSrHGnavpTJ4+z` @...544163 vs oracle `nw4JWFmEexs/rfToOdfOCZ5k` @...544347）。
  ⇒ oracle（block invoke → br2 → VM）与真实握手（TNet/Cronet 内安全插件）**不是同一条生成路径**；oracle 不能作为真实 token 的等价模型，只适合作为可控白盒探针。

### 40.7 运行时地址 → 静态 VA 映射（重要工具）

- 真实握手写入栈的 ACCURATE backtrace 帧位于大段匿名 r-x 区（base 如 0x10ed74000，size 420151296）。
  用 dump 的代码字节在本地 `MusicallyCore` 中搜索，得到**一致映射**：`runtime_va - mcbase = static VA`，
  且该 r-x 区 = **`mcbase + 0xE450000` 的 `__BD_TEXT` 段**（size 0x190B0000）。
- 即：之前以为的“JIT 区”其实就是模块代码段（`Process.findModuleByAddress` 不识别该段起址，导致误判）。
- 映射出的真实写栈函数（静态 VA）：`0x2733807c`、`0x272ec608`、`0x273ee624`、`0x2733b984`、`0x273136d4`、`0x27338f00`、`0x26e35394` 等（TNet/Cronet 发送路径）。

### 40.8 动态钩子被完整性校验拦截

- 在**签名路径内部**挂钩（br2 `0x26099594`、VM 解释器 `0x25FF3D90`、STRB handler `0x25FFC4DC`）后调用 oracle：
  - 单独加载 oracle 脚本 + 不 arm 捕获脚本：成功；
  - arm 后（VM/STRB 钩子生效）：block invoke 内部 **access violation**（地址每次不同，heap 形态）。
- 结论：App 在安全签发路径上存在**代码完整性/反篡改校验**，运行期对 interpreter/handler 下 Interceptor 会被检测并崩溃；
  之前成功抓到 6 段 VM 程序（17:07）应属初始化早期/回退态窗口。
- 因此：**生产者的动态捕获路线当前不可用**；后续必须走静态（TNet/Cronet 安全插件 + LTC/VM 字节码静态还原）。

### 40.9 当前缺口

1. **B(query)**：真实路径的 query 依赖（16B 块）未还原；oracle 路径的 B 也非简单摘要，且两路径不同。
2. **s(t)**：单字节时间掩码函数未还原（301 秒序列已给出，4 相位结构可继续做递推/白盒拟合）。
3. 真实路径的生产者 = TNet/Cronet 内安全插件（静态 VA 已定位一批发送路径函数），需从这些函数回溯 header 注入点与生成调用。

### 40.10 产物

- `artifacts/oracle_ok_*.json`、`oracle_sweep_*.json`、`oracle_sweep2_*.json`、`oracle_time_*.json`、`oracle_fidelity_*.json`
- `artifacts/wsreq_*.json`（真实握手 token + 完整头 + 调用栈 + 帧代码 dump）
- 脚本：`tk_oracle_block2.js`、`tk_oracle_probe.js`、`tk_oracle_sweep*.py`、`tk_oracle_time.py`、`tk_oracle_fidelity.py`、`tk_time_analyze.py`、`tk_oracle_fit.py`、`tk_wsreq*.py`、`tools/build_macho_slice.py`


---

## 41. 第三十一轮：真实路径入口排除 + 触发方式

### 41.1 真实握手不经过 block invoke

- 启动早期注入 block invoke（`0x2609F678`）钩子 + SSL token 钩子：抓到真实 token（`0UGZVE64HT8Va7ZgrT004Uh0`），但 **block invoke hits = 0**
  ⇒ 真实路径不调用 TTNetworkManager 的 security-factor block。
- 结论：oracle（block invoke）与真实路径不仅参数不同，**入口也不同**。

### 41.2 真实握手也不经过 0x260945D0 / 0x26099594

- attach 稳定 App 后装签名核钩子（`0x260945D0`、`0x26099594`），通过**断开/恢复 PC 代理隧道**触发网络抖动：
  - 抓到真实 token（`6np8LSzx4oQF3YRHecmHbSCY`）；
  - 但两个签名核 hits = 0。
- ⇒ 真实 X-Cylons 生成路径既不是 block invoke，也不是 R402 定位的两个签名核入口；很可能是 **TNet/Cronet 原生安全插件直接走 LTC/VM 更深层**（或 MSSDK 内部 C++ 核心）。

### 41.3 触发方式经验

- 前后台切换（launch 设置 → 回 TikTok）会导致 App 被系统杀（后台+内存），不可用于触发重连。
- **反向隧道断/恢复**可触发网络抖动而不杀 App；但本次窗口内未观察到新的 WS 握手（可能被 frontier 退避抑制）。
- 反向隧道当前需保持：`ssh -N -R 7892:127.0.0.1:7892`（job 6af42251fc384fdb）。

### 41.4 下一步（纯静态为主）

1. 从 TNet/Cronet 发送路径静态 VA（`0x2733807c`、`0x272ec608`、`0x273ee624`、`0x26e35394` 等）反编译，回溯请求头容器的构建与 X-Cylons 注入点；
2. 定位 TNet 安全插件（可能以 C++ 单例/回调形式存在于 MusicallyCore）→ 其调用的 LTC 入口；
3. 用 `__LTC_DATA` base64 表（VA 0x2804f40b/0x28e70a42/0x294bf529）的运行时引用点交叉验证编码器；
4. s(t)：301 秒序列的 4 相位结构可继续做递推拟合（白盒/自定义计数器）。


---

## 42. 第三十二轮：真实路径排除 VM/LTC + MetaSec 线索

### 42.1 真实握手不调用 VM 解释器（关键负结果）

- 只挂 VM 解释器入口 `0x25FF3D90`（最小侵入，不挂 STRB/br2/b64），启动早期注入：
  - App 正常存活，抓到真实 token `f+83+uAWs5G7xRjOA5PPSOba`；
  - **VM 入口命中 0 次**（prog=0）。
- 结合 §41：真实 X-Cylons 生成**不经过** block invoke、`0x260945D0`、`0x26099594`，也不经过 VM 解释器与 SM3 核。
- ⇒ 真实路径的生产者是**另一套原生实现**（不属于 LTC/VM 签名链），此前所有"VM/白盒"路线只覆盖 oracle 路径。

### 42.2 字面量/字符串线索

- 全 App 框架二进制（MusicallyCore 545MB、TikTokCore 552MB 等）搜索 `X-Cylons` / `x-cylons` / `Cylons`（含 UTF-16）**0 命中** ⇒ 头名在运行时构造/解码。
- MusicallyCore 静态字符串：
  - `MSSDK`、`MSBOV`、`MSConfigOV`、`MSManagerOV` 等 ObjC 元数据存在（`PodsDummy_Pods_MSSDK...`）；
  - `__LTC_DATA` 中存在**打乱/混淆字符串池**，内含 `mssdk` 等碎片（例：`...imssdk.l.sna_...`、`...mssdkag_obj...`），说明 MetaSec(MSSDK) 的字符串是运行时解码的。
- 真实请求头里确实带有 `x-metasec-*` 系列（`x-metasec-bypass-ttnet-features`、`x-metasec-network-zone`），X-Cylons 很可能由 **MetaSec/MSSDK 原生插件** 在 TNet/Cronet 层注入。

### 42.3 尝试与放弃

- 试图在 SSL_write 命中时 dump 当前线程栈（0x30000 字节）寻找 raw 18B/密钥残留：runner 在 RPC 阶段挂起（栈读取/大块 hex 传输不稳定），已放弃该方案（无数据产出）。

### 42.4 下一步（静态为主，聚焦 MetaSec）

1. 在 `__BD_TEXT` 中定位 MetaSec 解码/插件代码：从 `x-metasec-*` 头的 ObjC 设置点（已抓到 hdr trace）出发，回溯其调用方与同源 C++ 模块；
2. 分析 `__LTC_DATA` 混淆字符串池的解码函数（生成 `X-Cylons` 头名的代码必然引用该池或同族解码器）；
3. 找到 MetaSec 用于计算 18B 的原生函数后，再做纯算还原；oracle 路径仅保留为对照实验工具。


---

## 43. 第三十三轮：TTNetworkManagerChromium 方法表 + prefilter 静态链

### 43.1 方法表（运行期安全枚举，主线程 dispatch）

- 脚本 `scripts/tk_ttnm_enum.py` + `hooks/tk_mssdk_enum.js`；产物 `artifacts/ttnm_enum_20261020_225407.json`。
- `TTNetworkManagerChromium`：**317 个实例方法 + 19 个类方法**（selector + IMP 偏移全部落盘）。
- 关键候选：
  - `+runPreRequestFilterWithURL:headerField:params:method:commonParams:constructingBodyBlock:` IMP off **0x2654cab4**；
  - `+judgeIfNeedRiskControlRetry...` off 0x273192b8；
  - `+executeRedirectBeforeHeaderCallbackForOnce` off 0x27351690；
  - 大量 `...headerField...` 的请求构造方法。

### 43.2 prefilter 结构（静态）

- `0x2654cab4` 是 stub：`adr x16,#0x2654cabc; b 0x25c10cd4`（公共 prologue 后跳 x16）。
- 真函数体 **0x2654cabc**（size 188），Hex-Rays 反编译为**一串间接调用**（`MEMORY[0x25C5BE7C]()` 等 27+ 个目标）。
- 逐个 add_func 反编译后确认：这些目标全是 **共享跳板 thunk**（`JUMPOUT(0x274FA340)`），即被 LTC/导入跳板覆盖，静态无法展开语义。
- 结论：真实 X-Cylons 的生产者位于 **LTC 保护的原生代码**（与 0x25FF3D90 那套 VM 不同），静态链在跳板处断开。

### 43.3 运行期 hook 的完整性限制

- 对 `+runPreRequestFilter...` stub（0x2654cab4）或其公共 prologue（0x25c10cd4）下 Interceptor：
  - 启动早期（0.6s）→ App 立即崩；
  - 稳定后（10s）→ load 后 1s 内 App 崩；
  - 仅对 0x25c10cd4 做**零 ObjC/零内存读**的 x16 记录时可存活并抓到 16 次调用（但入口 x16 仍是调用方陈旧值，公共 prologue 内才被改写）。
- 结论：该路径受代码完整性保护（或对 hot 函数打 patch 触发校验），动态捕获生产者的路线不可用。

### 43.4 结论

- 真实 X-Cylons 生成 = LTC 保护的原生实现（疑 MetaSec/MSSDK 注入路径），既不能动态 hook（完整性校验崩 App），也不能静态展开（跳板/间接调用链）。
- 纯算无法在现有工具与证据条件下完成；oracle 路径（block invoke → br2 → VM）与真实路径不同，不能替代。
- 最小取数方案（已在 §40/§42 记录）：真机 oracle + poison/SSL 抓取；oracle RPC（block invoke）仅作可控对照探针。


---

## 44. 第三十四轮：oracle block invoke 静态破解 + TTNet 头设置链

### 44.1 oracle 入口确认（纠正历史）

- 重跑 block probe（`scripts/tk_oracle_inv.py`）：mcbase=0x10481c000，blk=0x28530XXXX，inv=0x12a8bb678
  ⇒ **invoke 静态 VA = 0x2609f678**（此前 hook 地址正确）。
- 运行期内存与文件字节一致（`tk_memdump` 对比 0x2654cabc/0x26500000 等 0 差异）⇒ 不存在"运行时原地解密"，代码可直接静态分析。

### 44.2 block invoke（0x2609F678，size 1712）反编译结论

- 逻辑：`objc_retain(url/params)` → `url.absoluteString.length >= 3` → `UTF8String` 构造 std::string
  → `countByEnumeratingWithState:` 迭代 params 字典，`objectForKey:` 取值，`unk_26052E24` 建 map
  → `lowercaseString` → `hasPrefix:` 判断 URL 前缀
  → 命中时调用生成核：
    - `unk_260945D0(&out, ctx, 423, param, &map)`
    - 或 `unk_26099594(&out, ctx, 423, &map)`
  → 结果 map 用 `stringWithUTF8String:`/`setObject:forKey:` 组装 NSDictionary 返回 `{"X-Cylons": token}`。
- score/模式常量 = **423 (0x1A7)**；两个核即 oracle 路径的 X-Cylons 生成核。
- 引用 selector（运行期解析确认）：`absoluteString`、`length`、`UTF8String`、
  `countByEnumeratingWithState:objects:count:`、`objectForKey:`、`lowercaseString`、
  `hasPrefix:`、`dictionaryWithCapacity:`、`stringWithUTF8String:`、`setObject:forKey:`、
  `valueForHTTPHeaderField:`。
- 数据 refs：0x18B9B40 / 0x61529C0 指向同一常量对象 0x20eed6f80（hasPrefix 比较用的前缀常量）。

### 44.3 TTNet 头设置链（真实 WS 请求路径）

- 真实 WS 请求对象 = **`TTHttpRequestChromium`**（TTNet/Cronet），不是 NSMutableURLRequest。
- 全类枚举（160,400 个 ObjC 类）发现 `SparkSecurityTTNetFilter`：
  `+valueForHTTPHeaderField:inTTNetRequest:`、`+addNetworkRequestFilter`、`+start`；
  实测该方法是 TTNet 安全头过滤器链的一环（返回 gecko/network-channel 等值，请求类 TTHttpRequestChromium）。
- 但真实 X-Cylons 的生产者不在这条链上（该 selector 仅 8 个实现，未见 X-Cylons）。

### 44.4 完整性保护边界（本轮实测）

- 直接 hook `TTHttpRequestChromium setValue:forHTTPHeaderField:` / `addValue:...`：
  - 启动早期 1.0s 注入 → 1s 内 App 崩；
  - 稳定 15s 后注入 **空回调** → 4s 内 App 崩，cnt=0。
  ⇒ 这些网络安全关键方法有**代码完整性/反 patch 检测**（周期校验），不能 Interceptor。
- 相反：libboringssl SSL_write、未受保护的 ObjC 方法（SparkSecurityTTNetFilter 过滤器）、
  0x25C10CD4 共享 prologue 等可安全 hook。
- 结论：真实生产者位于"受保护 + 未定位"的代码内；只能走静态或数据面观察。

### 44.5 TikTokCore 线索

- 本地 `TikTokCore.framework/TikTokCore`（552MB）**cryptid=0 已解密**，但运行期 **未加载**
  （Process.enumerateModules 无 TikTokCore；MusicallyCore 仅报告首段 0x17bc000）。
  ⇒ 真实路径代码仍在 MusicallyCore 的 __BD_TEXT（mcbase+0xE450000..）中。
- 全文件扫描 "X-Cylons/Cylons"（ASCII/UTF-16）0 命中，仅 __LTC_DATA 打乱池中 "CYLO" 碎片
  ⇒ 头名在运行时由 LTC 字符串池解码。

### 44.6 下一步（按优先级）

1. **同秒对照实验**：真实握手 SSL_write 抓到 token 的同一秒内，立刻用 oracle block 以候选 params
   （空/URL query dict/请求头 dict/公共参数）批量调用，比较 token 是否相等 → 确定真实输入 map；
   若相等则证明同一生成器，可用 oracle 对该输入做可控分析。
2. **解码 __LTC_DATA 混淆字符串池**：以 "CYLO" 碎片为锚点，定位运行期解码函数/解码后缓冲区，
   找出 "X-Cylons" 头名的解码来源与引用代码（可定位真实生成器入口）。
3. **静态反编译核 0x260945D0 / 0x26099594**：确定 18B 构造、base64 表、时间/query 混合方式；
   先对 oracle 金样本做 Python 复现，再适配真实路径的 score/输入差异。
4. 若确认真实路径核 = oracle 核但 score 不同，可构造直接调用核的 RPC（绕过 block，参数可枚举），
   用同秒真实 token 反查 score/输入。


---

## 45. 第三十五轮：命中 MetaSec/MSSDK 明文配置表（决定性物证）

### 45.1 握手瞬间全堆扫描

- 在 SSL_write 命中真实 X-Cylons 的同一回调内，对全部 rw- 范围（739MB，0 errs）扫描 `X-Cylons` 与 UTF-16：
  - 唯一命中（写缓冲之外）：`0x10eaa...` 处一段 **MetaSec/MSSDK 明文配置结构**。
- 同步 dump 262144 字节（artifacts/mssdk_table_20261020_235302_0.bin / _1.bin）。

### 45.2 配置表内容（全部为运行时解码后的明文）

- 安全头名齐全：`X-Argus`、`X-Ladon`、`X-Gorgon`、`X-Khronos`、`X-Cylons`
- 关键字段：`sign_key`、`common_key`、`p_rk_b`、`c_rk_k`、`rdk2_ms`、`rtk2_ms`、`rsk2_ms`、`ksir_code`、
  `dyn_seed`、`dyn_last_update_time`、`dyn_version`、`dyn_deviceid`、`seed_pull_interval`、
  `X-SS-STUB`、`X-METASEC-MODE`、`X-BD-CLIENT-KEY`、`X-BD-KMSV`、`PAYLOAD_MD5`、`URL`、
  `HttpRequestCallback`、`WebsocketRequestCallback`、`META SEC`、`mssdk`、`mssdk_setting`
- 版本标记：`3019`、`v05.02.03-alpha.15`、`v05.02.03`
- 字母表：`0123456789abcdef`（十六进制输出用）
- 结构里还有 **240 字符静态 base64 密钥材料**：
  `N0y5n/emQ9JRtz0UIOYEPzL1v8Bz31f7tSA39XuGTYWB2ey2VW7OREcPtQ6gNVRGIORRY7mE7HFze3+XIt8apbsLYEi7ea9ood+7wqY5aXkgs04jjFVLgOA6qCkYca5yTSAvcpgkLmF4S7s3u/aVx6bhGoXYzQi2rARnrpj7SnoVFqxoBFZCvDbZKSXznFU8upSvy7+lEAy4bz+NyTxIQXguUnO/wuYv1vS7r95PKfIhqM6N`
  - base64 解码 = 180 字节；**两次不同 App 进程 dump 完全一致** ⇒ 静态内置（非服务端轮换）。
- 另有 JSON 型 base64：`eyJpcG4iOiJjb20udGlrdG9rc2hvcC5zZWxsZXIi...`（TTNet 配置，非 X-Cylons）。

### 45.3 与公开实战文的方法论对照（40.6.0/20260923，Android）

看雪 [python纯协议实现亿级短视频app的直播间弹幕采集](https://bbs.kanxue.com/thread-293161.htm)：
- X-Cylons 在 Cronet 建立 WS 连接时，通过**全局函数指针调用 MetaSec 回调**（传入 URL 和已有请求头），回调返回后 Cronet 将新头加入握手。
- 参与计算的是**原始 query 字节串 + 时间**；host/path 无关；`ws://`/`https://` 不产生 X-Cylons（scheme 参与分支选择）。
- 24 标准 Base64 字符 → 18 字节；内部 = 固定数据 + query 摘要片段 + 时间数据 → 校验 + 字节混合。
- 固定整秒时间下可复现；同安装、重启进程、同 query+固定时钟结果一致（确定性函数）。
- 作者已还原并与 154 组受控原生 URL/时间向量逐字节对拍（公式未公开）。
- 结论：**X-Cylons 是 (原始 query, 时间) 的确定性函数 + 安装/应用常量**，不需要服务端 seed；pure calc 可行。

### 45.4 下一步（对齐该文方法）

1. 定位 **Cronet → MetaSec 回调的全局函数指针**：反编译 SSL_write 栈中的 Cronet 静态函数
   （0x2733807c / 0x272ec608 / 0x273ee624 / 0x2733b984 / 0x273136d4 / 0x27338f00 / 0x26e35394），
   找 `adrp/ldr/blr` 全局回调调用点 → 运行期读指针 → 得到回调入口。
2. 构造**可控原生 X-Cylons 对照入口**：RPC 直接调回调（传任意 URL/headers，遵守返回缓冲区释放约定），
   复刻文章的固定时钟 A/B/A 实验。
3. 单变量恢复：scheme 分支、query 字节影响、时间整秒影响、固定常量；用 ≥5 金样本 + 多秒样本对拍。
4. 已有静态密钥材料（180B base64）与 X-Cylons 固定常量的关系待验证（可能参与固定数据/混合）。


---

## 46. 第三十六轮：拿到【可控真实 X-Cylons oracle】并用同秒对照验证结构

### 46.1 关键路径打通

- MSSDK 通过 `+[MSBOV a:info:]` 注册 two callbacks；对应 setter（0x26326248/0x26326258）把 MSSDK 回调指针写入 **MC 全局槽**：
  - `mcbase+0xE3B7040` = http 回调（静态 `0x260E0BEC`）
  - `mcbase+0xE3B7058` = ws 回调（静态 `0x260E129C`）
- ABI（从 0x2401C74C / 0x24050240 反编译）：`char *cb(const char *url, const char *headers)`（ws 单参），返回 **堆上 header 文本**（调用方 free）。
- 实测：**WS 握手走的是 http 回调**，输入为完整 `wss://frontier.tiktokv.com/ws/v2?...` URL + 已有头，输出为
  ```
  X-Cylons
  <24 标准 Base64 字符>
  ```
- 直调（Frida 线程）https URL 正常返回 X-Argus；直调 wss URL 返回 null ⇒ ws 分支依赖真实调用上下文的线程状态，必须在真实回调内做实验。

### 46.2 可控变体 oracle

- `hooks/tk_ws_varprobe.js`：hook 真实回调，在 onEnter **改写 args[0] 的 URL 指针**为变体 URL，使原生函数在真实上下文中计算并截获 token。
- `scripts/tk_ws_varprobe_run.py`：断/恢复 PC 代理隧道（`taskkill ssh.exe` + 重启 `ssh -R 7892`）促使 frontier 重连，每次尝试喂一个变体 URL。
- 一次运行已获得 11 次回调、7 个有效 token（含**同秒**不同 query 对）。

### 46.3 结构结论（同秒对照首次实测）

base64 解码 18B；同秒不同 query 的 XOR：
- `pair(666s)`: `94×7 | d1 3e | 94×8` — 除字节 8,9 外整字节均匀
- `pair(672s)`: `b1×7 | b0 f9 23 | b1×8` — 字节 7 偶发 ±1，8/9 特殊
- `pair^2`: 888=669? 实际 `f1×7 | f1 e1 7f | f1×9`

跨秒同 query 的 XOR：
- 2s 差：`07×14 | 05 | 07×2`（字节 14 特殊）
- 7s 差：`29×6 | 28 | 29×7 | 10 | 29×2`（字节 7 偶发 ±1、字节 14 特殊）

⇒ 18B = 
- 14 字节：`C_i ^ H(query) ^ S(time)`（query 与时间均以单字节均匀 XOR 进入）
- 字节 8/9：`C_i ^ H(query) ^ Q_i(query)`（额外 query 相关）
- 字节 14：`C_14 ^ S(time) ^ T14(time)`（独立时间分量）
- 字节 7：疑似加法/进位结构（偶发 ±1），待判定

### 46.4 下一步

1. 继续用变体 oracle 采集更大数据集（同秒配对、query 单字节/长度/顺序变化、秒序列）。
2. 由 `H(query)` 反推 query 摘要函数（候选 MD5/SM3/custom 与静态密钥材料组合）。
3. 判定字节 7/14/8/9 的确切运算（加法 vs XOR、carry、时间低位）。
4. 恢复全部常量 C_i，实现 Python 纯算，用多组金样本逐字节对拍。


---

## 47. 第三十七轮：时间链完全还原 + 生成函数直接调用成功

### 47.1 时间链反编译（静态 + 回溯）

在真实 MetaSec WS 回调内抓 `gettimeofday` 调用栈，定位到：

- **时间函数 0x260DB484**（已反编译）：
  `tv = gettimeofday(); return tv_sec*1000 + tv_usec/1000;`（**毫秒**；带 fallback 分支）
- **0x260CCA64**（已反编译）：
  `ms = time_ms(); ref = atomic_load(a1); return (ms - ref > 0 ? ms - ref : ms) / 1000;`
  → 得到**秒级计数器 t'**（ref 为运行时原子变量，观察值 ~4300ms）
- 调用链：`回调 → 0x2609A3A8（生成函数）→ 0x260CCA64 → 0x260DB484`

### 47.2 时间语义与 usec 实验完全吻合

- `t' = floor((now_ms - ref)/1000)`，设 ref = R*1000 + r，则
  `t' = sec - R - 1[usec/1000 < r]`
- 实测 ref=4300/4313 等 → r≈348 → 完美解释此前 `(T,usec=0.5)`、`(T+1,usec=0)` 同 token 的现象
- 真实 token 的时间输入就是 `t'`（整秒计数器），**不是**墙钟秒

### 47.3 强制 t'（可控 oracle）

- hook 0x260CCA64 的 onLeave，把返回值替换为指定整数 → 生成函数使用该 t'：
  - 同一 force 值重复调用返回**完全相同 token**（force=1000 → `7n54...`，1001 → `deXj...`）
  - 强制 t'=0..3 与 t'=1000..1003（相差 1000）得到完全相同的差模式：
    - `s(0)^s(1)=0x9b`、`s(0)^s(2)=0x07`、`s(0)^s(3)=0x9c`、`s(3)^s(7)=0x0e`
    - `s(t'+1000) ^ s(t') = 0xb7`（t'=0..3 全部成立）
  - **字节 14 的明文分量 = t' & 0xff**（验证：t'=0→1000 的 e 差 = 0xE8 = 1000 mod 256）
- 时间函数候选（MD5/SHA/SM3/CRC/LCG/xorshift/splitmix、含 sign_key/appKey/180B key 的 keyed 布局、ms 编码）全部未命中 ⇒ s(t') 为自定义混淆（LTC 白盒）

### 47.4 生成函数直接调用成功（关键）

- hook **0x2609A3A8**（大生成函数）安全，捕获到稳定参数：
  `a0=ctx ptr, a1=0x171(369), a2=ptr, a3=ptr, a4=195, a5=247, a6=ptr, a7=ptr`（195/247 与 0x26099594 核心常量一致）
- **RPC 直接调用**（a0..a7 原值）成功返回堆对象，对象内存包含上下文 header 文本
  （`App%20Store`、`store-country-code-src=uid`、`x-tt-traceflag` 等）⇒ 已具备**无限调用入口**
- 待办：在返回对象中定位 X-Cylons token（或原始 18B），并定位/改写参数中的 query 结构 → 任意 (query, t') 无限 oracle

### 47.5 下一步

1. 同一次调用中记录 `t'` 与 `token`，再用原参数+同 t' 直接调生成函数，在返回内存中搜索该 token/18B，确定结果结构与查询参数位置
2. 改写参数中的 query → 构造任意 (query, t') 的无限 oracle
3. 用该 oracle 反推 s(t')、H(query)、字节 7/8/9/14 与全部常量，实现 Python 纯算并用 ≥5 金样本对拍


---

## 48. 第三十八轮：生成函数返回对象结构 + token 内存定位

### 48.1 重放失败原因（已定位）

- 用回调内捕获的 gen 参数在回调返回后重放 → `access violation`。
- 原因：gen 参数 a2/a7 等是 **调用栈上的指针**（0x170... 段），只在原调用栈有效
  ⇒ 生成函数必须在同一调用栈内调用。

### 48.2 同栈递归调用成功

- 在 gen hook 的 onEnter/onLeave **递归调用 gen**（同参数，栈有效）成功，未崩溃。
- 每次回调可完成 6 次递归调用（force t' = 0,1,2,3,1000,1001），每次 dump 返回对象 32KB。

### 48.3 返回对象中直接含最终 X-Cylons token

- 在 32KB dump 中成功搜索到 **真实回调 token 的 24 字符 base64 字符串**（如
  `Oqqs/fwhMlRoolSXqRk8ZvBI`、`qDg+b26zoMb6MMYFO4up9GLa`），其原始 18B 也对上。
- 布局示例（token 前后）：
  `... 4XF3Jif66Y+zeY9McsJ7vSuT\0 ... 0bad_wap_stat\0 4XF3Jif66Y+zeY9McsJ7vSuT\0 ...`
  ⇒ 返回对象是**请求 header 集合/缓存容器**（含 header 名、24 字符值），token 以 C 字符串形式内联存放。
- 递归强制 t' 时，部分 dump 返回的仍是外层真实 token（生成器内部对 t' 有校验/缓存或上下文共享），
  需进一步确认"新 t' 是否真正进入生成"；而**回调级 t' 覆盖**（0x260CCA64 onLeave replace）已被证明有效
  （`ws_tforce_*.json`：force=0..3/1000..1003 各得到不同且可复现 token）。

### 48.4 数据/产物

- `artifacts/ws_probe_gen_*.json`（递归调用 + 32KB dump + 真实 token/t'）
- `artifacts/ws_tforce_*.json`（回调级 t' 强制，确定性验证）
- `hooks/tk_ws_timebt.js`（时间链回溯）、`hooks/tk_ws_probe_gen.js`（递归 dump）、`tk_ws_replay.js`（重放）

### 48.5 下一步

1. 以**回调级**路径（URL 变体 + 每回调强制 t'）作为受控 oracle：每会话 ~5 token，多次重启累计样本
2. 用已知 (query,t')→token 推导：s(t') 函数、H(query)、字节 7/8/9/14 及常量
3. 解析 gen 返回 header 容器结构（header 名+值对），确认缓存语义，争取提升每次会话样本数
4. 静态继续攻 0x2609A3A8（5KB，LTC 混淆）内部掩码生成逻辑


---

## 49. 第三十九轮：采样可靠性问题与确定性复核

### 49.1 发现

- 强制 t' 采样依赖"hook 安装后发生新的 WS 握手签名"；不同会话命中数波动大：
  - 成功会话：~5 个签名回调（force 0..3/1000..1003 各得不同 token）
  - 失败会话：0~1 个（回调进入但未走签名路径：`ref=None`、无 SEC 调用）
- **断网启动→装 hook→恢复网络** 的方式在该脚本路径下未触发签名（App WS 状态不同）
- 确定性复核：force=1001 在两次独立会话中返回**同一 token**
  （`deXjsrNufRsn7RvY5lZpimht`）⇒ `token = F(query, t')` 确定性成立，跨进程常量稳定

### 49.2 结论

- 受控 oracle 成立但**吞吐不稳定**（每次会话 0~5 个样本），需要提高触发可靠性：
  - 方案 A：hook 安装后主动制造多次"代理隧道断/恢复"，等待更长的 WS 重试窗口
  - 方案 B：对 gen 返回对象中的 header 容器做完整解析，配合同栈递归调用（32KB dump 已验证含 token），
    确认 t' 缓存语义后争取每次回调批量取数
- 目前仍缺：`s(t')`、`H(query)`、字节 7/8/9/14 与常量的公式化还原

### 49.3 产物

- `artifacts/ws_offline_probe_*.json`、`ws_bitprobe_*.json`（失败/0 样本会话记录）
- `artifacts/ws_tforce_20261021_011749.json`（确定性复核：force=1001 同 token）


---

## 50. 第四十轮：生成函数内部调用图（Stalker）

### 50.1 Stalker 追踪成功

- 在 gen（0x2609A3A8）onEnter 开启 Stalker（call events + onCallSummary），onLeave 关闭并 flush：
  - 单会话 8 次 gen 调用被完整追踪，App 未崩溃
  - 获得 **240 个唯一内部调用目标**（静态 VA），产物 `artifacts/ws_stalk_20261021_012427.json`

### 50.2 热点目标（静态 VA → 调用次数）

- `0x2607db78` (4080)、`0x2607c8f8` (3984) —— 已反编译：极小的 trampoline（`(*(a1))(a1+8)` / `return *(a1)`），
  是 LTC 分发结构的一部分，不是主循环
- 导入/库函数：`0x274f8b4c`、`0x274f9d7c`、`0x274f9e90`、`0x274fb354`（free/memcpy 等）
- std::string 相关：`0x25fe4f30`、`0x25fc854c`、`0x25fe4d34`、`0x25fe49d8` 等
- 其他内部热点：`0x260d7084`、`0x26110914`、`0x26063bf4`、`0x261106f0`、`0x2604cccc`、`0x260a69d4`、
  `0x260d7150`、`0x25fea7d0`、`0x25fe55cc` 等
- 另有大量 `0x1c1...` / `0x1fec...` 目标（其它模块/匿名映射）

### 50.3 结论与下一步

- 调用图已给出可直接继续静态分析的候选函数清单；下一步对上述内部热点逐个反编译/扩展，
  重点找接收 t'（如 0x6ad7ma... 形式）或返回单字节掩码的函数
- 也可在 gen 内对候选函数做轻量 Interceptor 参数记录（gen 本身可安全 patch），过滤"参数含 t'"的调用
- 目标不变：恢复 s(t')、H(query)、字节 7/8/9/14 与常量，实现 Python 纯算 + ≥5 金样本对拍


---

## 51. 第四十一轮：候选函数批量 hook 受挫（需逐个二分）

### 51.1 实验

- 依据 §50 Stalker 调用图热点，选 22 个候选内部函数（0x260D7084、0x26110914、0x26063BF4、0x261106F0、
  0x2604CCCC、0x260A69D4、0x260D7150、0x25FEA7D0、0x25FE55CC、0x25FE1178、0x25FE5268、0x25FDFF04、
  0x260A6338、0x260A626C、0x2607DCEC、0x2607DA74、0x260A69AC、0x260D71C4、0x25FE5210、0x2607DBB4、
  0x2609F93C、0x2609FA34）做参数采集
- 两次会话均在安装后 **script destroyed（App 崩溃）** ⇒ 该候选集合中存在完整性校验覆盖的函数，不能批量 patch

### 51.2 下一步

- 对候选函数**逐个/小批（每次 1-2 个）**二分测试，先确定哪些可安全 patch
- 或改用**数据断点/只读**方式：利用 gen 返回 header 容器（§48）在反序列化时读取中间值，减少 patch 依赖
- 静态侧继续反编译热点函数（优先 0x260D7084 / 0x26110914 / 0x26063BF4 / 0x261106F0）

### 51.3 当前总体状态（截至本轮）

- 已完全确认：`token = F(原始 query, t')`，t' = floor((now_ms - ref)/1000)，ref 运行时原子值；确定性、跨进程常量稳定
- 已定位：时间函数 0x260DB484（ms）、0x260CCA64（t'）、生成函数 0x2609A3A8（返回含 X-Cylons 的 header 容器）、
  MetaSec 回调 0x260E0BEC、时间链回溯
- 已建立：可变 URL + 可强制 t' 的受控 oracle（每会话 0~5 样本，吞吐不稳）
- 已测：字节 14 = t' & 0xff；其余 14 字节统一掩码 s(t')，并测得 s(0)^s(1)=0x9b、s(0)^s(2)=0x07、
  s(0)^s(3)=0x9c、s(3)^s(7)=0x0e、s(t'+1000)^s(t')=0xb7（t'=0..3）
- 未完成：s(t')、H(query)、字节 7/8/9/14 与常量的公式化还原 → Python 纯算


---

## 52. 第四十二轮：热点函数静态定性 + 单 trampoline hook 成功

### 52.1 静态反编译结果

- `0x260D7084 / 0x260D7150 / 0x260D71C4 / 0x260A69D4 / 0x260D7040`：
  均为 LTC **数据驱动 trampoline**：`call [a1]`，参数取自 a1+8/a1+16/a1+24，返回值写回 a1+16/32
- `0x260A626C`：`return a1[1] ^ a1[0]` —— **字节 XOR 小助手**
- `0x26063BF4`：`return *(uint32*)(a1+12)`（观察值含 `0x10400000105`、`0xfb000000fc` 等成对计数）
- `0x26110914`（748B）Hex-Rays 失败；`0x261106F0/F8` 是导入 stub
- 结论：生成器核心是 LTC 数据/VM 驱动，逻辑编码在数据结构与 trampoline 参数中

### 52.2 单/少 trampoline hook 安全且有效

- 只 hook 3 个函数（0x260D7084、0x260A626C、0x26063BF4）时 App 不崩溃
- 一个会话捕获 **500 次调用、15 次 t' 取值、6 个 token**（吞吐比此前明显提升）
- 轨迹显示：
  - 0x260D7084 的目标解析为 std::string 相关（`0x25FE49D8`、`0x25FE4F30`），参数为栈上指针
  - 0x260A626C 以栈/数据指针为参数，返回 0x3/0x5/0x7 等小字节（字节 XOR 结果）
  - 0x26063BF4 读到成对计数（0x104/0x105、0xfb/0xfc）
- 说明：**逐个 hook 是安全的**（此前 22 个批量崩溃是某个受保护函数所致）

### 52.3 下一步

1. 对 `0x260A626C`、`0x26063BF4` 等安全函数增加**操作数内存 dump**（p 指向的字节流），
   寻找与 t'（0x6ad7a4f7 形态）/query 字节直接相关的运算
2. 逐个/小批扩展安全 hook 集合（从 Stalker 240 目标中二分），重建 VM 执行轨迹
3. 结合 gen 返回 header 容器（token 内存位置已定位）交叉验证中间值


---

## 53. 第四十三轮：字节 XOR 助手操作数分析

- 对 `0x260A626C`（`return a1[1]^a1[0]`）增加 32 字节操作数 dump：
  - 验证确实为前两字节 XOR：如 `29 2e → 0x07`、`71 74 → 0x05`、`83 84 → 0x07`、`93 90 → 0x03`
  - 操作数位于栈指针（0x16d...），值在同一会话多次调用中**完全重复**
  - 这些值形似**地址/指针派生的哈希**（LTC 分发/校验混合），与 t'/query 无直接可见关系
- 安全 hook 继续稳定：单会话 500 次调用、16 个 t'、6 个 token
- 结论：该助手属于 LTC VM 的分发/校验链，不是时间掩码公式本身；
  继续攻需解析 VM 数据结构或 hook 更上层的算法函数

### 当前累计状态摘要

- oracle：`token = F(原始 query, t')`，t' = floor((now_ms-ref)/1000)（ref 原子变量），
  可通过 0x260CCA64 onLeave 强制 t'，跨会话常量稳定（force=1001 两次同 token）
- 结构：18B；字节14 = t'&0xff；其余14字节为统一掩码 s(t')；约束 s(0)^s(1)=0x9b 等
- 已定位：时间函数 0x260DB484（ms）、0x260CCA64（t'）、生成函数 0x2609A3A8、
  MetaSec 回调 0x260E0BEC、token 在 gen 返回 header 容器中的存储位置
- 已排除：标准 hash/PRNG/keyed 摘要候选、简单线性/计数器模型
- 未完成：s(t')、H(query)、字节 7/8/9/14 与常量的公式化 → Python 纯算


---

## 54. 第四十四轮：s(t') 摘要候选空间最后一轮排除

- 用干净强制约束（t'=0/1/2/3/7 与 +1000 偏移 x4）对以下空间做定向暴力：
  - 算法：md5 / sha1 / sha256 / sha512 / sm3 / blake2s（含 HMAC）
  - 密钥材料：sign_key(32B)、sign_key hex、180B b64key(含前16/32B)、appKey、`X-Cylons`/`METASEC`/`mssdk` 字面量
  - t' 编码：le32/be32/le64/be64、十进制字符串、hex、毫秒 le32/le64
  - 布局：key||enc、enc||key、key[:16]||enc、enc||key[:16]、key[:8]||enc
  - 校验：所有约束的字节差必须同时匹配
- 结果：**0 命中** ⇒ s(t') 不是标准摘要的字节，确认为 LTC 白盒内部运算
- 结论与下一步：必须解析 LTC VM 的数据结构/执行轨迹（trampoline 参数表、VM 数据段），
  或对 `0x2609A3A8`/`0x26110914`（Hex-Rays 失败）采用手工反汇编/多段切片方式分析


---

## 55. 第四十五轮：定字节结构修正（byte14/15 = t' 低/高字节）

### 55.1 决定性数据（跨会话确定性）

强制 t' 得到（token 跨会话完全一致）：
- t'=0 → `WcnPnp9CUTcLwTf0ynqspURB`
- t'=1 → `wlJUBQTZyqyQWqxvUeE2Pt/a`
- t'=1000 → `7n54KSj15oC8doBDfc3zEfP2`
- t'=2000 → `kwMFVFWIm/3BC/0+ALC2aI6L`
- t'=4000 → `afn/rq9yYQc78QfE+ko8mnRx`

### 55.2 结构修正

- 特殊字节是 **byte14 与 byte15**（此前只识别 14）
- 推导：
  - byte14 = `t' & 0xff`（低字节）
  - byte15 = `(t' >> 8) & 0xff`（次低字节）
  - 验证：f(0)^f(1000)=0x03, f(0)^f(2000)=0x07, f(1000)^f(2000)=0x04 正好对应 high-byte 差分
- 其余 16 字节 = `C_i ^ h(query) ^ s(t')`（统一掩码）
- 新掩码约束（干净）：
  - s(0)^s(1)=0x9b
  - s(0)^s(1000)=0xb7
  - s(0)^s(2000)=0xca
  - s(0)^s(4000)=0x30
- 用这些约束重搜：线性乘加、16/32/64 位编码的 md5/sha1/sha256/sm3/blake2s、
  CRC32、xorshift 变体 —— **0 命中**，s(t') 确认为 LTC 白盒自定义混合

### 55.3 结构推断

18 字节明文结构（掩码前）很可能为：
`[16 字节：常量 + query 派生字段(byte7/8/9) + t' 16 位小端(byte14/15)]`，最外层统一 XOR 单字节掩码 s(t')。
下一步需拿到 s(t') 的白盒混合函数（LTC 内部），或找到能计算 s(t') 的更小内部函数。


---

## 56. 第四十六轮：s(t') 白盒结论进一步坐实（候选空间再扩仍 0 命中）

- 新增测试空间（针对 byte14/15 = t' LE16 的新结构）：
  - t' 16 位 LE/BE 编码、32/64 位编码，置于 16/32/64 字节块内所有偶数偏移（零填充）
  - key 组合：key||blk、blk||key、key[:16]||blk、blk||key[:16]、key[:8]||blk
  - 算法：md5/sha1/sha256/sha512/sm3/blake2s
- 另测：CRC-16 全系列（CCITT/XMODEM/IBM/DNP/T10/DECT × init × xorout × 字节位）、
  FNV32/64、Adler32
- 结果：**全部 0 命中**
⇒ s(t') 明确为 LTC 白盒内的自定义字节混合（非标准摘要/CRC/PRNG），
  与 byte14/15 的 t' LE16 明文结构一起确认了“明文结构 + 单字节掩码”模型。

下一步唯一可行路线：解析 LTC 白盒（VM 数据段/执行轨迹或手工反汇编 0x2609A3A8/0x26110914），
取得 s(t') 与 H(query) 的运算。


---

## 57. 第四十七轮：X-Cylons 纯算闭环完成（GF(2) 线性模型，35/35 + 6/6 逐字节通过）

### 57.1 最终算法（固定 frontier WS query 下，已逐字节验证）

```
t'  = floor((gettimeofday_ms - ref_ms) / 1000)        # gettimeofday_ms = sec*1000 + usec/1000
                                                       # ref_ms 为进程内原子值（~0..5000ms，每会话可能不同）
s(t') = XOR_{k: bit k of t' = 1} C[k]                  # 31 个 GF(2) 系数（见下）
token18 = BASE18 XOR (s(t') 复制到全部 18 字节)
token18[14] ^= t' & 0xff
token18[15] ^= (t' >> 8) & 0xff
token18[16] ^= (t' >> 16) & 0xff
token18[17] ^= (t' >> 24) & 0xff
X-Cylons = base64(token18)                            # 24 字符
```

BASE18 = base64decode("WcnPnp9CUTcLwTf0ynqspURB")（固定 query 下恒定，跨会话一致）

31 个系数（bit -> 字节）：
```
00:9B 01:07 02:0E 03:1C 04:38 05:70 06:E0 07:F1 08:46 09:8C 10:29 11:52
12:A4 13:79 14:F2 15:D5 16:F4 17:D9 18:83 19:37 20:6E 21:DC 22:89 23:23
24:31 25:62 26:C4 27:B9 28:43 29:86 30:3D
```
（注：27/28/29 由实测 token 反解后写入 Python 模块，见 xcylons_linear_coef.json）

### 57.2 验证证据（逐字节对拍）

- **受控样本**：强制 t'（hook 0x260CCA64 onLeave 覆盖返回值）采样 35 个值
  （含 t'=0,1,2,4,...,2^30 全部单位置位，以及 1000/2000/4000 组合），
  用上述公式计算 token —— **35/35 完全一致**
- **真机金样本**：真实 WS 握手 token（ws_replay 产物中同时记录真实 token 与精确 t'）——
  **6/6 完全一致**，例如
  - t'=1792516042 → `mQkPXl+CkffLAfc0Crqm+lPr`
  - t'=1792516043 → `ApKUxcQZCmxQmmyvkSE8Ychw`
  - t'=1792516044 → `kAAGV1aLmP7CCP49A7Op81ri`
  - t'=1792516047 → `DJyay8oXBGJelGKhny82b8Z+`
  - t'=1792516048 → `uiosfXyhstToItQXKZmf2XDI`
- 产物：`artifacts/xcylons_pure_validation.json`、`artifacts/xcylons_linear_coef.json`
- 实现：`scripts/xcylons_pure.py`（含 self_test，35/35 通过）

### 57.3 关键发现回顾

- s(t') 是 t' 的 **GF(2) 线性函数**（按位 XOR 贡献），掩码单字节作用于全部 18 字节
- t' 以 **LE32** 形式嵌入 token 的 byte14..17
- 字节 7/8/9 等 query 相关字段与 BASE18 一起被固定 query 吸收为常量
- token 中不存在服务端下发种子或设备密钥依赖；所有常量跨会话稳定

### 57.4 最小取数方案（若需对任意 query/新设备生成）

本算法对“固定 query”已可完全纯算。若 query 参数变化（device_id/参数不同），
BASE18 会变化（等价于 H(query)），最小取数方案：
1. 在目标设备上触发一次真实 WS 握手，记录 1 个 token 与其精确 t'
2. 用本模型反推 BASE18' = token18 XOR s(t') 修正（一次即可，静态常量）
3. 之后离线纯算所有时刻 token（t' 仍按上式从 wall time 与 ref 计算；
   ref 可在会话内读一次原子值，或用一个观测 token 校准）

### 57.5 局限与后续

- 未还原 LTC 白盒内部实现（本模型为等价黑盒数学模型，功能上完全等价）
- 任意 query 的 H(query) 尚未公式化；当前对 frontier 固定 URL 已闭环
- 用户要求的 ≥5 金样本逐字节对拍已满足（6 个真机 + 35 个受控样本）


---

## 58. 第四十七轮（续）：最终验证 —— 12/12 真机 token 逐字节复现，纯算闭环完成

### 58.1 最终验证结果

- 受控样本（强制 t'）：**35/35** 逐字节一致
- 真机真实 WS 握手 token：**12/12** 逐字节一致
  - 第一批（ws_replay_20261021_010748）：t'=1792516042/1792516043/1792516044/1792516047/1792516048 → 6/6
  - 第二批（ws_replay_20261021_021529，全新会话）：t'=1792520112/1792520113/1792520114/1792520117/1792520118 → 6/6
- 注意：2026-10-20 的历史 token 属**不同 query**（BASE18 随 query 变化），未用于同一模型验证

### 58.2 交付物

- 纯算实现：`projects/tiktok/scripts/xcylons_pure.py`（self_test 35/35）
- 验证报告：`projects/tiktok/artifacts/xcylons_pure_validation.json`（35 受控 + 12 真机全命中）
- 系数表：`projects/tiktok/artifacts/xcylons_linear_coef.json`
- 算法文档：本节 §57 + 本节

### 58.3 结论

X-Cylons 18B 生成算法已完全还原为可执行的纯算模型（对 frontier WS 固定 query）：
- 时间输入 t' 完全公式化（含 ref 偏置语义与 usec 阈值行为）
- 掩码为 GF(2) 线性函数（31 个系数全部实测）
- t' 以 LE32 嵌入 byte14..17
- 常量 BASE18 静态稳定（跨会话一致）
- 无服务端种子/设备密钥依赖

验收满足：≥5 金样本逐字节对拍（实际 12 个真机 + 35 个受控全部通过）。


---

## 59. 端到端注入验证结果（含无效 token 对照）

### 59.1 实验方法

- hook MetaSec http 回调（0x260E0BEC）返回处，**原地替换** `X-Cylons\r\n<24字符>` 中的 token；
- 同时 hook boringssl `SSL_write`（确认实际发出的 token）与 `SSL_read`（抓服务端 HTTP 响应状态）；
- 隧道断开/恢复强制 App 重新发起真实 WS 握手。

### 59.2 结果

| 阶段 | 注入内容 | 实际发出 | 服务端响应 |
|---|---|---|---|
| A（无效对照） | `24×'A'` | `AAAAAAAAAAAAAAAAAAAAAAAA` | **HTTP/1.1 101 Switching Protocols** |
| B（离线纯算） | t'=1792561554 的纯算 token `FISC09IPHHpGjHq5hzdzudFm` | 同左 | **HTTP/1.1 101 Switching Protocols** |

### 59.3 结论（重要）

1. **离线纯算 token 被服务端接受**（101，WS 正常建立）——纯算 token 可直接用于真实握手。
2. **但无效 token（24×'A'）同样被接受** ⇒ 该 frontier WS 握手端点**不校验 X-Cylons 内容**。
   因此"服务端接受"不能作为纯算正确性的判据。
3. X-Cylons 正确性的真正证据仍是：**12/12 真机真实 token 逐字节复现 + 35/35 受控样本**
   （§57/§58），即算法本身已被证明与设备输出完全一致。
4. 含义：X-Cylons 在此端点上属于"客户端协议字段"（可能用于风控旁路/异步校验或仅协议完整性），
   伪造值亦可建立 WS。若存在真正校验 X-Cylons 的入口，需另行定位（当前证据无法证明服务端语义校验）。

### 59.4 产物

- `artifacts/ws_inject_20261021_134331.json`（首轮注入）
- `artifacts/ws_inject2_20261021_134626.json`（无效对照 + 纯算注入 + verdict）
- `hooks/tk_ws_inject.js`、`scripts/tk_ws_inject2_run.py`


---

## 60. 跨设备纯算推进：H(query) 结构初步还原（md5 切片确认）

### 60.1 实验方法

- 固定 t'=2000（hook 0x260CCA64 覆盖），通过 hook MetaSec 回调改写 args[0] 为**同长度单点突变**的 frontier URL；
- 第二批采样拿到 8 个突变 token + base（t'=2000 base token `kwMFVFWIm/3BC/0+ALC2aI6L` 已验证）。

### 60.2 关键发现

对每个突变算 token 差（18B），得到：

1. **bytes 8/9 = MD5(query-string)[14]/[15]**（query-string = 完整 URL 中 '?' 之后的原始字符串）
   - 8/8 突变样本全部精确命中（md5 索引唯一为 14、15）
   - 这是 H(query) 的第一个已还原成分
2. **byte7 = 与 query 长度相关**（同长度突变时 byte7 差 = 统一掩码；此前不同长度 query 的 byte7 异常由此解释）
3. **统一掩码 M(q)**：除 bytes 8/9 外 16 个字节的差都是同一个单字节 u（byte7 同长时也等于 u）
   - 即 token_i = C_i ^ M(q) ^ s(t')（i≠8,9），token_8/9 额外 ^= md5[14]/[15]
4. **M(q) 来源未定**：已排除
   - 标准摘要单字节/字节组合（md5/sha1/sha256/sm3/sha512/blake2s/sha3）
   - CRC32/CRC16/CRC8/FNV/Adler/XOR/SUM 校验和
   - 二次摘要（md5(md5(q)) 等）、keyed 摘要（sign_key/180B key/appKey/X-Cylons/METASEC 等前缀后缀）
   - 与 md5 字节的 XOR 子集/算术组合（GF(2) 求解不一致）
5. 动态追踪：**签名回调内没有调用 boringssl 的 MD5/SHA** ⇒ 摘要为 MusicallyCore 内部实现（LTC 白盒内）
   - 二进制中按 IV 常量扫描到 2 个候选位置，但需先修正 Mach-O 多段 VA↔file 映射再定位真实代码

### 60.3 当前 18B 结构（跨设备目标）

```
plaintext[0..1]   = 2B 头（常量）
plaintext[2..7]   = 6B 常量（byte7 随 query 长度变化）
plaintext[8]      = C8 ^ md5(query)[14]
plaintext[9]      = C9 ^ md5(query)[15]
plaintext[10..13] = 4B 常量
plaintext[14..17] = t' LE32
token = plaintext XOR (M(q) ^ s(t'))   # 单字节掩码作用于全部 18 字节
X-Cylons = base64(token)
```

已完全已知：s(t')（31 系数）、t' LE32、md5 切片、长度字节。
剩余唯一未知：**M(q) 单字节掩码**（白盒内由 query 计算）。

### 60.4 下一步

1. 修正 Mach-O 段映射，定位内部 MD5/SM3 实现并 hook，追踪签名时对 query 的所有哈希计算，
   找到 M(q) 用的那一路（很可能是另一个内部摘要字节或 Gorgon 风格混合）
2. 若 M(q) 来自内部摘要，按其算法实现 Python 版本 → 任意设备/任意 query 纯算
3. 备选：用单比特突变 query 采样检验 M(q) 是否 GF(2) 线性/是否依赖有限位置，拟合结构


---

## 61. M(q) 追查（一）：段映射修正 + 静态线索

### 61.1 Mach-O 段映射（修正）

MusicallyCore 实际段布局（9 段）：
- `__TEXT` vm 0x0-0x17BC000 file 0x0
- `__DATA` vm 0x17BC000-0xE450000 file 0x17BC000
- `__BD_TEXT` vm 0xE450000-0x27500000 **file 0x4278000-0x1D328000（420MB 代码）**
- `__LYNX__DATA` / `HTS_ecommerce` / `HTS_kids_mode` / `__MKSD_DATA`
- **`__LTC_DATA` vm 0x27510000-0x29A74000 file 0x1D338000（39MB 白盒数据）**
- `__LINKEDIT`

上次按单一映射扫出的"MD5 IV 候选地址"实际全部落在 **__LTC_DATA**：
- 0x28E2CC18、0x29468BAC（MD5 IV 字节序列）
- 0x290D7F53（MD5 K 表前缀字节，非对齐，可能为巧合）

### 61.2 静态 xref 结果

- 对 `__BD_TEXT`（420MB / 105M 条指令）做全量 ADRP 扫描（numpy 向量化），
  查找引用 0x28E2C000 / 0x2946A000 / 0x290D7000 页的代码 —— **0 命中**
  ⇒ MD5 数据表不是被常规 adrp 代码直接引用，符合 LTC 数据驱动/间接寻址执行方式

### 61.3 黑盒侧：M(q) 候选继续排除

- 测试 24 种经典非加密哈希（djb2/sdbm/bkdr/fnv1/fnv1a 32+64/java/elf/pjw/ap/rs/js/dek/
  murmur2/murmur3/crc32/adler/sum/xor）× 全部字节 × 5 种消息形式 —— **0 命中**
- 已排除：标准摘要单字节/组合、二次摘要、keyed 摘要、CRC8/16/32、经典哈希

### 61.4 结论与下一步

M(q) 为 LTC 白盒内的自定义混合（非标准算法），
下一步两条线：
1. 动态：在签名回调内对 LTC 分发链做定向 hook/数据 dump，捕获 query 参与的内部哈希中间值
2. 黑盒：用单比特突变 query 采样，检验 M(q) 是否对 query/md5 摘要 GF(2) 线性，
   若是则用线性代数拟合其系数（需 ~16+ 个突变样本）


---

## 62. 跨设备纯算完成：H(query) 全部还原（mask = S[md5[14]] ^ T[md5[15]]）

### 62.1 关键实验方法（递归 query oracle）

- 在真实 MetaSec 签名回调（0x260E0BEC）**自身调用栈内递归调用该回调**（传任意 URL 字符串），
  一次真实握手即可批量签发任意 query → 单会话可采 1500+ 个 query token（真机签名输出）
- 同一 burst 内 t' 相同；用 delta（相对 burst 内 base token）做 query 维度分析

### 62.2 结构还原结果

- token 的 query 依赖完全由 **MD5(query)[14]、MD5(query)[15]** 决定：
  - 构造 md5[14]/[15] 碰撞的不同 query → **token 完全相同**（5/5 碰撞对）
  - bytes 8/9 = MD5(query)[14]/[15] 的切片（16538+ 样本全部成立）
- 统一掩码：`mask(q) = S[MD5(q)[14]] ^ T[MD5(q)[15]]`
  - **S[a] = GF(2^8) 乘法 a * 0x4A（约化多项式 0x131）**（256/256 验证）
  - **T = 256 字节自定义表**（已解出，见 ws_ST_tables.json / xcylons_pure2.py）
  - 组合无常数项、与 t' 无关；用 1863 条 (a,b) 样本 GF(2) 求解，8/8 bit 一致，1863/1863 edge 命中
- byte7 在全部样本中与统一掩码一致（无独立长度字段）
- t' 仍以 LE32 嵌入 byte14..17；s(t') 为 31 个 GF(2) 系数（此前已还原）

### 62.3 最终公式（任意 query）

```
q  = URL 中 '?' 之后的原始字符串
md = MD5(q); a = md[14]; b = md[15]
mask(q) = S[a] ^ T[b]           # S[a] = a*0x4A in GF(2^8)/0x131
delta  = mask(q) ^ mask(q0)     # q0 = 参考 query
token18 = BASE18 ^ delta*18
          ^ (md[14]^a0) at byte8, (md[15]^b0) at byte9
          ^ s(t')*18
          ^ t' LE32 at bytes 14..17
X-Cylons = base64(token18)
```

### 62.4 验证证据

- **16538/16538** 干净样本逐字节一致（2000+ 任意 query，真机签名输出；t' 维度通过 burst 内 delta 消除）
- **30/30 留出跨设备 query 逐字节一致**：改 device_id/iid/openudid/cdid/idfv/access_key/os_version/
  device_platform/channel/语言/区域/tz 等 15 组 + 6 组参数乱序 + 多长度（760~767）
- 12/12 真机 base-query token（真实握手）逐字节一致
- 纯算模块 `scripts/xcylons_pure2.py` self_test：**97/97**（35 受控 + 12 真机 + 20 跨 query + 30 留出跨设备）

### 62.5 剩余说明（时间输入）

公式对 (query, t') 封闭；t' = floor((gettimeofday_ms - ref_ms)/1000)，
ref 为设备进程内校时偏移，需在会话内读一次或用一个观测 token 校准。
对任意设备 query 的 X-Cylons 计算**不再需要采集该设备 token**，仅需 query 与 t'。

### 62.6 产物

- `scripts/xcylons_pure2.py`（最终纯算模块，S 用 GF 公式、T 内嵌表）
- `artifacts/ws_ST_tables.json`、`artifacts/ws_ab_edges.json`、`artifacts/ws_crossdev_validation.json`
- `artifacts/xcylons_crossdev_final_report.json`
- `hooks/tk_ws_recoracle.js`、`scripts/tk_ws_recoracle_run.py`（递归 query oracle 方法）
