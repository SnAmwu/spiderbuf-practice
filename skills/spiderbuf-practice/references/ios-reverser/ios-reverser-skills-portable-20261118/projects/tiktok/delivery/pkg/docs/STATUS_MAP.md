# TikTok 项目状态总图（避免重复工作的单一索引）

> 更新：2026-10-16 21:2x（R320 后）；**2026-10-18 增补"最新快照"（见下）**。
> Argus 逐轮微观进展以 `GOAL_ARGUS_PURE.md` 为准；谱系细节以 `SIGNATURE_LINEAGE.md` 为准；新设备档案 `NEWDEV_IPHONEX.md`。
> 运行期/白盒逐轮记录以主仓 `docs/VM_WHITEBOX_20261018.md` 与 `docs/TC_WHITEBOX.md` 为准。

## 0. 最新快照（2026-10-18）

- **纯算四神（lane-B 208B 族）已闭环并可被服务端接受**：设备只提供材料（frame/counter/r3tail），
  Argus+Ladon+Gorgon+Khronos 全离线生成 → api22 follower/list **HTTP 200 / status_code=0 / total=12**
  （control 与 pure 响应逐字节相同；`artifacts/pure_nokh_20261018_190730.json`）。
- **交付包 v1.1**：`verify_all.py` 6/6；RPC SDK v1.1（refresh/sign/sign-live）；README 增补服务端 e2e 复验与边界。
- **传输层（注册链）已复刻**：族 A ClientHello/JA3n 对拍通过（md5 aa50c12a…），TLS1.3+h2 连通 TikTok log-boot（404 真实边缘）；
  代码 `scripts/tk_tls13*.py` / `tk_h2.py`，见 `docs/TLS_FINGERPRINT.md`。
- **身份画像**：`device_properties` 哈希 **6/8 精确破解**（device_model/resolution/sl/stz/disk_size/memory_size），
  `tk_identity_gen.py` 支持虚拟身份 + body/dsign 一致性；剩 disk_mount_id/lftu。
- **注册链 did=0**：虚拟/真实身份控制组（含模板 cookie、离线四头、族 A 传输）均 200 但 did=0 ⇒ 服务端环境/风险门
  （越狱/注入/平台证明/出口 IP 候选）；协议复刻面无阻塞。
- **零真机 tc 白盒**：结构模型定论（6B 头 + ENV32 + ENV64/CT + PKCS7 长度律）与 **ENV32 公式定论**
  （Park–Miller(time 整秒) 低字节；146/146 含边界修正）；ENV64/CT 由 r2 自研 SHA-512 状态机生成，
  Unicorn 仿真已复现到输出前 38B 逐字节一致，剩余表页补齐后进行中（`docs/TC_WHITEBOX.md`）。

## 1. 主线任务与业务接口（原点：`artifacts/tiktok需求.MD`）

**需求**：给定 `device_info` + `cookies`，离线产出 `x-gorgon` / `x-ladon` / `x-argus` 三签名头，供业务接口调用。

| 接口 | 类型 | 角色 | e2e 现状 |
|---|---|---|---|
| `/aweme/v1/user/follower/list/` | GET 读 | 低风险验收代理 | ✅ 已过（r248/r272：HTTP 200 + `bd-tt-error-code: 0` + 379B 同构；纯算 Ladon + oracle 其余头同样通过） |
| `/aweme/v1/commit/follow/user/` | **POST 写（带 body）** | 需求样本 2；**最终判官候选** | ❌ 从未 e2e（技能 S-11：读接口过 ≠ 写接口硬校验） |
| `/v1/message/send/` | **写（私信）** | 判官样本 `send_message.json`；**写验收候选**（需求本体=产签名头、未指定接口；"用写接口当判官"是我们按 S-11 的推断） | ❌ 从未 e2e；其样本 Gorgon 差异已定性=构建/配置差，勿再当算法撕 |

**签名头分级（当前证据口径）**：

| 头 | 级别 | 状态 |
|---|---|---|
| X-Khronos | ① | ✅ 闭合（epoch 秒） |
| X-Gorgon | ①（空body）/①*（有body） | 空 body：8/8 oracle + 3 判官样本；**有 body：仅 1/1 样本（需求POST）符合**——按 ≥3 组纪律交付前还差 2 条带 body 样本 |
| X-Ladon | ① | ✅ 闭合（24/24 + 表外 3/3 + e2e 服务端接受） |
| X-Argus | **②→① 进行中** | 信封/变换/律全闭；**卡装填构造式**（见 §3） |

## 2. 已完成工作（勿重做；证据已在案）

**算法层**
- Gorgon 空 body 全链闭合；body 槽=`MD5(body)[:4]`（1/1 样本）。**勘误（R321 自查）**：先前"pad 随签变化 a8/a0/e0"是**误标**——变化字节是 CE0[7]/CE0[3]（nonce，本应逐签随机）；4 签实测 **CE0[1]/CE0[6]（pad）恒 `a8,80`** ⇒ pad 仍是会话级常量（旧记录 0080 / 本次 a880），按可配置常量交付即可。
- Ladon 全离线公式 + LTC AES 套件（T 表/密钥/派发器）。
- Argus 已闭各环：信封（AES-128-CBC + 静态 K/IV + b64 + `parse/sign` 22/22，holdout 3/3）、`head2/wvar=LE(rand2)`、`rand3field`、`L=16-|X|`（新值 1/13/16 外推成立）、长度族步长 16、**keystream=`SM3(sign_key‖LE32(rand2)‖sign_key)`（活机三验；设备按 LE 字存，比较须逐 4B 反转）**、SM3 核身份、**S1 变换/逆 864 项全通**、**机器输入=`[2B]+pieces`**。
- 装填循环**活体已定位**：JIT 循环头 `0x12a939d10`/小函数 `0x12a93b33c`（**每 boot 变**，重定位法=Stalker call 迹）。**推断级（非证明）**：循环头命中时 `x1` 指向 query 串、`x2`=长度——未证明该缓冲确被此循环消费（假设(c)"此环非装填"仍开放）

**接口/判官层**
- 最终接口模板核查：IM/follow/feed **同模板**（4/4 CT 反解成功）⇒ 无需按端点分支。
- `send_message.json` 异常定性：构建级配置差（联合反解 3/20 不收敛；其 `version_code=4380`/iOS 26.6.x 与目标构建不同代）。
- 判官样本四份的 Gorgon 对拍：3 MATCH + 1（send_message）构建差。

**设备/工具层（iPhone X / iOS 16.7.15 / palera1n）**
- 通道全套：SSH 免密（mobile=alpine→推公钥）、魔改 coreservd@27045（P3 产物部署成功）、标准端口 relay 2222/27045、MCP 五处 UDID 同步（checker PASS 363）。
- 目标身份：MusicallyCore 与基线**逐字节同构**（仅签名段 5B/9616B 差）⇒ 全部文件偏移/VM 地址直接适用。
- 活体工具箱：`tk_live_sign.py`（连签）、`tk_live_stalker.js`（call 迹定位）、`tk_live_pair.js`（同签配对）、`tk_fastfind.js`（字节搜索）、判定器 `tk_argus_fill_verdict.py`。
- attach 行为学：后台挂起实例 attach 必失败（先 `tidevice launch`+等初始化）；App 自身会偶发 nanov2 堆损坏崩溃（与注入无关）。

## 3. 当前卡点（唯一实质算法缺口）

**Argus 装填构造式**：已知输入=(query 串, keystream)，输出≈pieces（`[2B]+pieces`），**但 byte→byte 映射式未知**。

- 待验假设（按序）：(a) 装填带**滚动状态**（跨迭代内部状态）；(b) 输入先经**哈希/变换**（SM3(query) 链式）；(c) `0x12a939d10` 非装填环（另找）。
- 采样三坑（每条都付过代价，勿再踩）：**R318** HWBP 命中必须每次解除（否则同址反复陷阱）；**R319** 异常处理器内禁 `Stalker.follow`（挂 RPC）；**R320** **禁全线程 arm HWBP**（guarded mach port → `EXC_GUARD` SIGKILL；单线程 arm 须在 ARX 入口 onEnter 对当前签名线程）。
- 当前态：App 崩后自拉起（pid 18823，后台挂起）⇒ **JIT 地址已失效**，下轮先重定位。

**非算法类挂起项（等用户输入，非我方可闭）**
- e2e 写接口判官（关注/私信）：需确认账号/目标对象（写操作有真实副作用）。
- 登录链：网络出口（Shadowrocket 当前在跑）可用性未复核；R307 历史卡点为代理侧掐 TikTok 域。

## 4. 后续推进队列（按优先级）

1. **Argus 装填构造**（自动化每 30 分钟进行中，队列见 `GOAL_ARGUS_PURE.md`）：单线程 arm 采样 → 判定滚动状态 → 抽构造 → 判定器 100% → 纯算实现 + ≥3 未见 token holdout → 回灌 ⇒ **②升①，三件套全闭**。
2. **e2e 判官换写接口**（等用户点头）：`commit/follow/user`（已有其逐字节对拍签名）优先；通过后 `message/send`。
3. **交付打包**：`tk_sign_offline.py`（Khronos+Gorgon+Ladon ① 已可跑）+ Argus（闭合后并入）；Gorgon 交付把 **VER4/pad 参数化**（pad 活机非常量）；`delivery/` 目前为空。
4. 低优先：send_message 构建差解释（需同代样本）；设备注册 16 面 / 登录 UI / App Attest·DeviceCheck·SE 服务端强制 / X-Cylons 金样本 —— 均为**保持未知**清单，非本主线必须。

## 5. 勿重复清单（每条=已付代价的否定结论）

- `SIGNATURE_LINEAGE.md` §9 十七条死路（unicorn 全机回放、电池拟合、ARX 试喂、静态 xref 随机源……）。
- 10-16 收官普查四连：仓库内**不存在**现成纯算公式（452 py 清点/赋值/等式/静态算式全 0）。
- 内存搜索路线全死：1.5GB 全扫 `varint(2kh)`/pieces 0 命中（且触发 Jetsam）；`466012054` 命中全为静态模板；帧/pieces 不在寄存器邻域与签名线程栈。
- 装填映射穷举：1152 组合全随机（判定器在库，新假设先用它）。
- 帧非 protobuf；重放 197B"帧"只是参数的另一种序列化。
- 全线程 arm HWBP（R320 EXC_GUARD）；异常处理器内 Stalker（R319）；JIT 地址 Interceptor（illegal instruction）；`scanheap`/hex 全扫（卡 agent + Jetsam）。
- 把 `send_message.json` 当模板异常去撕（已定性构建差）。
- attach 系统守护进程（powerd 曾被打崩）；对挂起实例 attach（必失败且可能触发反调试陷阱）。
