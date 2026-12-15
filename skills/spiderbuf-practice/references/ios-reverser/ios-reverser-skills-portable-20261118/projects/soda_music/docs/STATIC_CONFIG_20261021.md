# 汽水音乐 v21.1.0 设备侧 MSSDK/TTNet 配置离线解密分析（task-5）

- 日期：2026-10-21（Asia/Shanghai）
- 目标：离线解密设备上下发的 MSSDK/TTNet 配置（`tt_net_config.config`、`Library/.iphonems/mssdk/ml/*`），并验证 **X-Medusa / X-Helios 是否来自服务端配置**。
- 输入（soda-dynamic 只读导出，未改动）：`projects/soda_music/dynamic/device_ms_files/`（MANIFEST.md 24 文件，含 sha256；本报告核对 `tt_net_config.config` sha256=a1941f10… 与 MANIFEST 一致）。
- 静态基线：`projects/soda_music/ipa/SchubertAppStore`（sha256 2479fc36…，未改动）。
- 复现脚本：`scripts/static_config_ttnet.py`；产物：`binary_analysis/config_decrypt/`（`tt_net_config_records.json`、`tt_net_config_meta.json`、`mssdk_ml_inventory.json`、`mssdk_ml_sha1_map.json`、`VERDICT.md`）。

## 0. 判定摘要（先给结论）

| 问题 | 结论 | 置信度 |
|---|---|---|
| `tt_net_config.config` 能否离线解析/解密 | **能**。文件是自研 KV 文本（非加密），分隔符 `&#*`（字段）/`@$*`（记录），已 100% 解析出 9 条记录 | 高（明文可读+静态 Save/Load 对齐） |
| `.iphonems/mssdk/ml/*` 能否离线解密 | **不能（缺运行期 key）**。命名规则已破解：`.<type>_sha1(<setting key>)`；除 2 个明文文件（1 个是 31×16B hex key 材料）外为高熵加密缓存 | 高（命名规则有 sha1 命中） |
| X-Medusa/X-Helios 名称是否来自服务端配置 | **不是**。`tt_net_config.config`、ml 文件内均无这些名字；V1/V2/V3 混淆字符串全镜像 0 命中；名称是客户端内置/派生的运行期常量表 | 中高（多重反证；名称确切生成点未解，见 §5） |
| 服务端配置是否参与 x-medusa/x-helios **值** | **可能**。服务端下发的 key/会话材料（`client_key` 64B、`.mss` 31×16B key 表、加密 ml 缓存）可作为签名密钥输入；需 dynamic 确认 | 中（待 §6 验证） |

## 1. `tt_net_config.config` —— 格式与解析（离线闭环）

### 1.1 文件格式（已由文件内容 + 静态代码双向确认）
- 大小 1,942 B；UTF-8 文本。
- 记录分隔符 **`@$*`**，字段分隔符 **`&#*`**；每条记录 `key&#*value@$*`。
- 静态对应（main Mach-O，VA=fileoff+0x100000000）：
  - 路径串 `tt_net_config.config` @ **0x10f41339c**（`net/tt_net/.../engine.cc` 清缓存处，func 0x10d1072fc）
  - 构造器/加载入口 **0x10d36e974**（拼 `<sandbox>/tt_net_config.config` 后调 **0x10d36ea84** Load）
  - **Load 0x10d36ea84**：读文件（0x10d36ef9c）→ 按 `@$*`/`&#*` 分割（0x10d36f854，内层记录解析 0x10d155e64）→ 写入配置 map
  - **SaveConfig 0x10d36f128**：反向序列化（append `&#*`/`@$*`，源码文件 `../../net/tt_net/idc/tt_net_config.cc` @0x10f42e878）
  - 分隔符常量：`__TEXT,__const` **0x11090c8bb="@$*"**、**0x11090c8bf="&#*"**（脚本已重新读取校验）
  - 调用者：0x10d1046e4（`TTNetConfig` 初始化，含 `-init` 场景）与 0x10d545384（网络上下文初始化，后续接 client_key/config 初始化）

### 1.2 解析结果（9 条，`config_decrypt/tt_net_config_records.json`）

| key | value（截断） | 说明 |
|---|---|---|
| `client_key` | `a5e2423e9ff317cbc8d626fc91bf6d641c1a07c3ed3796e0538eb3969e2839a484609486196db2930052c33d23c14e2f7ff21463cb983c77898fe100b34a3cd8`（128 hex = 64B，2×32-hex 段） | **TTNet client key 材料**，供 `client_key_manager` 使用 |
| `device_id` | 3147246402805212 | 与抓包 `x-common-params-v2.device_id` 一致 |
| `kms_version` | 1 | |
| `session_id` | `sessionid=3f9d81f85f…; Path=/; Domain=qishui.com; Max-Age=5184000; HttpOnly` | 与抓包 `x-ss-cookie` 的 sessionid 一致 |
| `session_time` | 1790672781421 | |
| `session_url` | `https://api5-lq.qishui.com/passport/mobile/sms_login/?sec_sdk_version=67700993&…&aid=8478…` | 会话获取 URL（1491B） |
| `tnc_cmd` | 10000 | |
| `tnc_etag` | f2e9a15c-7db8cc2b-50505e8a-ac2a7b45 | |
| `tnc_version` | 20260923113150 | TNC 配置版本（2026-09-23） |

- 全部 value printable=1.00 → **文件本体无任何加密/压缩**。
- `client_key` 消费链（静态，VA 级）：`net/tt_net/client_key/client_key_manager.cc` @0x10f42abb0；`InitClientKeyAndSessionInfo` **0x10d331620**（引用 " client key: "/" kms version: "/" session cookie: "/" session url: "/" session time: "/"client_key_config"/"client_key_sign_enabled"）；config 解析 **0x10d332154**。TTNet 自身加解密实现另在 `net/tt_net/netlog/tt_encrypt_util.cc` @0x10f42e8b9：decrypt **0x10d36fa74**（620B，key 在 ctx+8/+0x10）、encrypt **0x10d36fe3c**（664B），核心 0x10d441c2c；用于 netlog/ticket 加密（调用者 0x10d3b9310/0x10d3b8e3c，字段 id/type/ticket/r_exp/expire/key），**不是本 config 文件的解密器**。
- 因此任务背景里「tt_net_config.config 由 client_key 加密」应理解为：**client_key 是 TTNet 的会话/签名密钥材料，存放在该明文配置中**；配置文件本身不需要解密。

## 2. `.iphonems/mssdk/ml/*` 与 `.iphonems_Pgl-mssdk/tb_ml/*` —— 命名规则与加密判定

### 2.1 命名规则（已破解，有直接命中）
- 文件名格式 `.<type>_sha1(<setting key>)`，`type ∈ {msf3, msp, mss}`；`.iphonems_.ms` 为 0 字节根文件。
- **验证**：`sha1("mssdk_setting") = 9b8ed9956d7e60469912dd239a0251f93cd1e80d`，与两处导出文件完全同名：
  - `.iphonems_mssdk_ml/.mss_9b8ed9956d7e60469912dd239a0251f93cd1e80d`（247B）
  - `.iphonems_Pgl-mssdk/tb_ml/.mss_9b8ed9956d7e60469912dd239a0251f93cd1e80d`（109B）
- 静态字符串来源（soda-vm 已解，本报告复核）：
  - `mssdk_setting`：`__TEXT,__const` 0x1108c6e68，V3_lcg 解码器 **0x10cd9bc90**（call site **0x10cd95c14**）→ 加载函数 **0x10cd958a4**（含 pthread mutex/路径/配置读取逻辑）
  - `mssdk_riskapp_db`：0x1108c6e90，V1_ror 解码器 **0x10cd9bb20**（call site **0x10cd973f4**）→ 加载函数 **0x10cd970b4**（含容器/列表遍历）
  - 解码算法（soda-vm 还原）：V1=`ror32(dword^0xDEADBEEF,23)`；V3=LCG `key=key*0x08088405+1` 逐 dword 异或；V2=链式异或；尾字节同 keystream。
- 说明：设置名是「sha1(名字)→文件」的键值缓存；名字可由客户端常量列表枚举（不需要服务端给名字），值/缓存由服务端配置下发。

### 2.2 文件清单分类（脚本输出 `mssdk_ml_inventory.json`）
- 合计 21 个（mssdk_ml 13 + Pgl tb_ml 8；另有 manifest 列出的空 `.iphonems_.ms`）。
- **明文 hex key 材料（1）**：`.mssdk_ml/.mss_64750e04a9a148327d6c1be46d348587266888df`，992B = **992 hex = 31 × 32-hex(16B) 值**（如 `27189120c6e8a714bc4299c40f14dbc7`…）。与 soda-dynamic 观测的运行期表「尾部 32-hex key 材料 + 0xff 哨兵」形式吻合，**高度疑似服务端下发的 16B key 表**（待 §6 对拍）。
- **极小明文标志（每命名空间 1）**：`.mss_1f149f2d…`（1B，内容 '5'/'0'）。
- **高熵加密缓存（3）**：如 `.msf3_b76293c7…`(204B, entropy≈7.9)、`.msp_092fde7a…`(420B)、`.msp_589c2233…`(79B) 等（其余小文件也多为不可打印二进制）。
- 两命名空间（`mssdk_ml` / `Pgl-mssdk/tb_ml`）同 key 文件内容不同 → 每命名空间独立密钥/上下文。

### 2.3 加密判定
- 导出文件内**无** X-Medusa/X-Helios/sign_key/common_key 明文（Lead 已 grep + 本脚本按命名/内容复核）。
- 非 hex 文件高熵且非压缩特征（无可识别 magic/plist/JSON）→ 需运行期 key/算法解密；离线**不能**闭环（缺 key，且设置文件解密函数未在导出物中暴露密钥）。

## 3. 与 X-Medusa / X-Helios 来源的关系（核心结论）

**已排除的路径：**
1. `tt_net_config.config`：9 条记录全部为 TTNet IDC/session 数据，无任何 MSSDK 头名或 sign_key/common_key（`contains_mssdk_header_names=false`）。
2. `.iphonems/mssdk/ml`：文件名是 sha1(设置名)，内容无明文头名；未出现以 sign_key/X-Medusa/X-Helios 命名的文件（sha1 候选比对仅 `mssdk_setting` 命中）。
3. main Mach-O 明文：全二进制 ASCII/UTF-16 扫描无 `x-medusa`/`X-Medusa`/`X-Helios`（前次静态报告已证）。
4. main Mach-O V1/V2/V3 混淆字符串：soda-vm 全解码器调用点扫描 561 条明文，无这些名字；本报告复核其 `decrypted_strings.json`。
5. ARM64 立即数构造扫描（本报告新增）：对 `MOVZ #0x2d58`（"X-" 小端）起始的 MOVZ/MOVK 序列做全 __text 扫描，重建出的字符串只有 `X-SS-Coo…/X-Sessio…/X-TT-ENV/X-Tt-Ext/X-Tt-Log/X-Tt-Tra/X-USE-BO/X-USE-PP` 等，**未发现 X-Medusa/X-Helios**（即它们不是 X- 前缀立即数直构）。

**结论（置信度中高）：**
- `X-Medusa`/`X-Helios`（以及运行期表里的 `sign_key`/`common_key`/`X-Cylons`/`%u-%s-%s`/`iOS`）**不是服务端配置文件中的明文/直接下发项**；名称属于**客户端内置/运行期派生的常量表**（soda-dynamic 观测到的 16B entries `[name[12]][u32=1]` 由客户端初始化的数据结构，可能来自未覆盖的代码路径/内存构造，非本任务导出文件）。
- 服务端下发物更可能是 **密钥材料/缓存**：`tt_net_config.config` 的 `client_key`（64B）、ml 目录 `.mss_...` 的 31×16B hex key 表、以及加密的 msf3/msp/mss 缓存。这些可参与 x-medusa/x-helios **签名值**的生成（例如 header 名的值 = 用内置算法 + 下发 key 材料计算），但**名称/字段表本身是客户端的**。
- 未解：这些名称的**确切静态生成点**（若存在未扫到的编码变体、或由运行时 AES 解出的设置内容、或 Swift/其他组件提供）→ 需 dynamic 补证。

## 4. 离线产物

| 文件 | 内容 |
|---|---|
| `binary_analysis/config_decrypt/tt_net_config_records.json` | 9 条 KV 记录（含 client_key 的 2×16B 分段） |
| `binary_analysis/config_decrypt/tt_net_config_meta.json` | 格式/分隔符/大小/sha256/离线判定/不含 MSSDK 头名结论 |
| `binary_analysis/config_decrypt/mssdk_ml_inventory.json` | 21 个 ml 文件的类型/熵/printable/hex 判定/命名规则/sha1 命中 |
| `binary_analysis/config_decrypt/mssdk_ml_sha1_map.json` | 候选设置名 sha1 ↔ 文件匹配 |
| `binary_analysis/config_decrypt/VERDICT.md` | 判定摘要（脚本自动生成） |

复现：
```powershell
.\.venv\Scripts\python.exe projects\soda_music\scripts\static_config_ttnet.py
# 单点反汇编证据：
.\.venv\Scripts\python.exe projects\soda_music\scripts\static_scan.py func --va 0x10d36ea84   # Load
.\.venv\Scripts\python.exe projects\soda_music\scripts\static_scan.py func --va 0x10d36f128   # SaveConfig
.\.venv\Scripts\python.exe projects\soda_music\scripts\static_scan.py func --va 0x10d36fa74   # tt_encrypt_util decrypt
.\.venv\Scripts\python.exe projects\soda_music\scripts\static_scan.py func --va 0x10cd958a4   # mssdk_setting loader
```

## 5. 未解清单

| 编号 | 未解 | 说明 |
|---|---|---|
| C-01 | X-Medusa/X-Helios/sign_key 等名称的**静态生成点** | 明文/混淆字符串/立即数均未命中；可能在未扫编码变体、运行时解密的设置、或非 ARM64-const 构造 |
| C-02 | `.msf3_/.msp_/.mss_` 二进制缓存的加密算法与 key | 缺运行期 key；加载函数 0x10cd958a4/0x10cd970b4 内的解密调用未闭合 |
| C-03 | `.mss_64750e04` 31×16B hex key 表与运行期表尾 key 材料是否同一份 | 需 dynamic 对拍内存 |
| C-04 | `client_key` 64B 的用法（是否拆成 key+sign_key/是否派生 16B AES key/IV） | 需 hook client_key_manager 0x10d331620 |
| C-05 | `17/19` 之外是否还有其它命名空间（如 `Pgl-mssdk` 对应哪个功能） | 仅静态目录名，语义未定 |

## 6. 交给 soda-dynamic 的精确输入（若要把 C-01..C-04 闭环）

1. **MSSDK 设置加载/解密**（最高优先）：
   - hook **0x10cd958a4**（`mssdk_setting` 加载函数）：记录入参、读取的**文件路径**、解密前后 buffer（文件 247B/109B 对应 `.mss_9b8ed995…`）。
   - hook **0x10cd970b4**（`mssdk_riskapp_db` 加载函数）：同上。
   - hook 解码器调用点 **0x10cd95c14** / **0x10cd973f4** 之外的**新变体**（若设置文件解密走独立函数，会在这里暴露）；dump 解密 key/IV 及其来源（MSConfigML 实例字段 / Keychain）。
2. **TTNet client_key**：
   - hook **0x10d331620**（InitClientKeyAndSessionInfo）：dump 传入的 client_key 原文（应为配置里的 128 hex 解码后 64B）与派生出的 16B/32B key。
   - hook **0x10d36fa74**（tt_encrypt_util decrypt, x0=ctx）：dump `ctx+8`/`ctx+0x10` 指向的 key/IV 与输入输出 → 决定能否离线解 TTNet ticket/netlog。
3. **运行期 16B 表**：dump 表基址、完整字节（含 `0xff` 哨兵与尾部 key 材料），与 `.mss_64750e04` 的 31 个 32-hex 值逐段比对；并记录表被写入前的来源（backtrace + 数据来源指针）。
4. 若 dynamic 已能读到 MSSDK 解密后内存：直接 dump **`mssdk_setting` 键对应的解密内容**（247B 明文）——这是判定「设置值里是否含 sign_key/common_key/X-Medusa」的终极证据。
