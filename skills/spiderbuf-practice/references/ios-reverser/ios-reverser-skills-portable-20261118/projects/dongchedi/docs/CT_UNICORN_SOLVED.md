# Medusa CT —— unicorn 离线全 VM 模拟已复现(2026-08-07)

## 结论(已多次稳定复现 + 三重验证)

**懂车帝 Medusa `x-medusa` CT 密文体，已用 unicorn 纯 CPU 模拟离线复现，字节级 613/613 = 100% 对拍真机。** 这是 prior 259-iteration 差分 campaign（试 AES/SM4/RC4@key20 全证伪、S盒差分卡 220/256）**算不出**的东西——改用**整套 VM + libSystem 环境全模拟**跑通。

主脚本：`scripts/_solve_ct.py`（一把梭：HW断点抓态 → unicorn on-demand 跑 cipher → 内容法对拍 → 离线/雪崩验证）。

### 三重验证（`artifacts/solve_ct.json` verdict）
1. **on-demand CT = 100%**：unicorn 落笔字节 ∩ device-leave 找到 **4096B 连续高熵匹配**（H≈6.9），对齐 CT payload(613B)= **613/613 逐字节相同**。W=24 窗口高熵精确匹配概率≈0 → 真复现。
2. **OFFLINE(无设备) = 100%**：从抓过的 `used` 页纯离线复跑 → `reached_ret=True`、CT 仍 613/613、且 `offline_CT == ondemand_CT`。→ **device-independent 成立**。
3. **真算非回显**：CT 匹配随 shim 完善 **333B → 613/613(100%)** 增长（补 `operator new`/`__toupper`/`tlv_get_addr`/`_vsnprintf`）。回显的话应恒 100% 与 shim 无关 → 证明 unicorn 在**计算** CT 而非搬运设备内存。

## 技术要点(踩坑史见 memory `dongchedi-medusa-ct-vm`)

- **cipher = eabf0a0 CFF-VM**（`br x8` 派发，opcode handler 在 0xeacxxxx；调用边界 `bl` @ea5afbc）。**不是纯 crypto**：跑中调 std::string / objc_msgSend / pthread mutex / TLS / malloc / __toupper / chrono / mach_vm_allocate。原「全在__TEXT/唯steady_clock非纯」判断错误。
- **抓态**：HW 断点 @ea5afbc（内联 hook 在混淆代码报 unable-to-intercept；HW bp 不改码更隐蔽）。抓易变 per-request 闭包(~1500页,栈+frame+R5/R6表)；app 死阈值~5200页故不抓全静态闭包。
- **内存模型**：代码(FETCH+__TEXT)→file；__DATA/GOT/堆(运行期 rebase/bind 真值)→ on-demand rpc readpage 从活设备现取（离线时从 used 快照取）。坑：unmapped hook 用 `UC_MEM_FETCH_UNMAPPED` 非 `UC_MEM_FETCH`。
- **libSystem shim(~40)**：alloc→bump;mem*/str*/toupper/memchr→真算;tlv_get_addr→每descriptor零页;lock/objc_retain/release→noop;**objc_msgSend→nil**(返self会500K死循环);chrono/rand→单调;svc→UC_HOOK_INTR 处理 mach_vm_allocate。**std::string/sprintf/vsnprintf 选择性 let-run**(设备取码真跑,纯无objc);别 let-run 全部(拖入 objc storm 崩)。

## 离线引擎(phase2 基建,已成)

`scripts/ct_offline.py` —— 纯离线无设备加载 `cipher_entry_snap_full.json`(regs+used页+**sym_cache**+all_reports)复跑 cipher,CT 仍 100%;`TRACK_READS=1` 找输入区。可反复迭代不碰设备。

## phase2 已摸清 cipher 内部

- **key/crypto 上下文 @ 0x11598c730**(设备固定):16B 设备指纹 `2d4b4fca49750d43...` + `0123456789abcdef`/`fedcba9876543210`(IV) + 32B 高熵密钥料 + ±小整数 delta 表。**一次性静态可提**(§4A 设备绑定=指纹,非硬件墙)。
- **P(明文,pkcs7 592)cipher 内部 malloc 构建**(bump 0x22xxx ~568-608B):cipher 内部做 `report→P→CT`。
- **CT request-bound**:report 尾含请求参数(JSON-ish `"d":13404`…),不同签名 report 长度都变 → **不能重放**,须按新请求重算。
- report_setbin(eaaa7c4)protobuf report ≠ cipher 输入表示(快照只有裸 16B 指纹 @0x11598c730,无 protobuf 头)。

## 剩余(生产签名器,较大工作量,非可行性墙)

1. **report 构建**:复刻 report_setbin(指纹[静态]+URL/params+时间戳 → report)。
2. **report→cipher 注入点**:定位 cipher 从 frame 读 report 处(读序/敏感度 avalanche),塞新 report。
3. **接 `sign_ios.py`**:关 `MEDUSA_CT_RANDOM_LEGAL`,unicorn 真 CT → `x_medusa_pure/medusa_assemble` 拼 x-medusa。
4. **e2e**:单次零设备 follow 发真 CT → code=0(纪律:单次/间隔久/先存基线/连败即停,防风控软封)。

> 判定(per reverse_signature_principles):key=设备指纹静态提取(§4A 可复现),report 可离线构建 → 仍属纯协议可离线;剩余是工作量非墙。
