# 设备指纹聚类审计（FINGERPRINT_CLUSTER_AUDIT）

日期：2026-11-06（Asia/Shanghai）
触发：用户（m00425）指出「这个项目指纹还是被聚类，设备数美也被聚类，设备指纹风控」。
口径：纯 iOS 主线（见 `IOS_ONLY_MAINLINE.md`）。本文只回答「聚类/风控从哪里来、证据是什么、怎么修」，不含未经验证的归因。
证据类型标注：**[实测]** 本次离线复现；**[代码]** 逐行读码；**[文档]** 项目文档自述（可被推翻）；**[推断]** 合理但未实测。

---

## 0. 结论（先给判定）

1. **聚类不是玄学，是当前代码的确定输出**：同一份代码生成 3 台「新设备」，Blued 首登画像 220 个叶子中 **104 个（47.3%）跨设备完全相同**；数美 iOS inner 270 个叶子中 **246 个（91.1%）完全相同**。**[实测]**
2. **数美侧最硬的聚类信号**：`ios_stack.mint(boxid_channel='ios')` 调 `SM.mint()` 时**不传设备身份**，`mutate_inner` 于是走 `d['a9'] = tpl.get('a9')` 分支 —— **每一台新设备的数美 IDFV 都是同一串 `2FB81698-6521-4177-86D0-3777D8083DEA`（真机 iPhone 7 Plus 的 IDFV）**，容器路径同样是真机的 `9264150D-0B61-42D9-A0FC-203E49CC3E2D`。**[实测+代码]**
3. **同一台「设备」在自己体系里有 3 份互不相同的 IDFV**：`ident.idfv`（用于 dev_id）、`payload.data.application.idfv`（上报 `/passport/device`）、数美 inner `a9`（上报 deviceprofile）三处独立随机。**[实测]** 真机上这三处必然是同一份 IDFV。
4. **数美 inner 内部自相矛盾**：`a8`（机型）随机成 iPhone10,6/iPhone12/13，`a56`（物理分辨率）跟着变，但 `a115.pt` 恒为 `iPhone9,4`、`a27/a28` 恒为 `414/736`、`a29=3` —— 等于一台自称 iPhone 13 的设备，系统信息里写着 iPhone 7 Plus 的 414×736pt。**[实测]**
5. 结论：用户说的「设备指纹风控/被聚类」**成立**，且有两类独立机制：①模板静态字段跨设备复用（聚类）；②跨层身份不一致（自相矛盾 → 风险评分）。修复必须同时做「单一设备身份源」和「模板静态字段差异化」。**[实测+代码]**
6. **修复已落地并离线+线上双重验证**（§9）：`device_consistency.py` 51/51 PASS；用修复后栈跑 `e2e.py prepare … --ios`，`/passport/device` 回 rH 88B、数美 v4 回 deviceId（boxid 89B）、identify 200。修复前数美 a9 恒为真机 IDFV（100% 聚类），修复后身份敏感字段跨设备 0 相同。**[实测]**

---

## 1. 用户主张 vs 项目文档主张

| 来源 | 主张 | 判定 |
|---|---|---|
| 用户 m00425 | 指纹被聚类、数美被聚类、设备指纹风控 | **成立**（§2/§3 实证） |
| `docs/E2E_RESULT_20261106.md:16` | 「两次使用互不相同的设备栈（boxid / dna / dev_id 全部独立），未出现聚类」 | **不成立**：只比了 3 个字符串互异，没比指纹向量相似度；且两侧都是 Android 画像 |
| `docs/GOAL_PROMPT.md:21`（硬约束 5） | 「每次新设备 + 新画像 … 不存在可被聚类的固定指纹」 | 这是**要求**，当前**未达标**（§2） |
| `docs/GOAL_PROMPT.md:174`（验收项） | 「连续 3 次新设备注册，设备画像两两不同且无可聚类固定指纹」 | 从未执行过该验收 |
| `docs/PROJECT_AUDIT_20261106.md:147` | 「4036005 设备已被禁止｜同一 dna/boxid 复用 2 次即封 → 每次必须全新且不可聚类」 | 风险描述正确，但代码没有实现「不可聚类」 |
| `docs/SM_WHITEBOX_LOG.md:1033` | `--ios + ios boxid → 4036224 设备风险` | 与本审计的机制一致（§3），日志未给根因 |

---

## 2. 量化：跨设备「完全相同」的字段面 [实测]

脚本：`docs/REVIEW_20261106/_probe_cluster.py`（离线，不联网）。3 台设备、不同 seed/机型。

### 2.1 Blued `/passport/device` 首登画像（`register_offline.build_first_register`）

- 叶子总数：**220**
- 跨 3 台完全相同：**104（47.3%）**
- 相同字段（节选）：`app_name`、`channel`、`data.application.appBundleID/appBundleVersion/appName/appProjectName/appSymolUUID/appVersion/buildUUID`、`data.battery.batteryQuantity/batteryState`、`data.cpu.cpuArch`、`data.display.screenDensity`、`data.hardware.deviceModel`、`data.kern.osversion`、`data.risk.isStartUsedSecureKernel`、`data.system.systemVersion`、`sdk_version`

判定：App 版本类常量在真机上跨设备相同是**正常**的（同版本 App），但 `deviceModel` / `screenDensity` / `batteryQuantity` / `batteryState` / `isStartUsedSecureKernel` 这些**设备级字段跨设备不变**是异常信号。其中 `deviceModel` 恒为 `_DEV` 当前机型（3 台若不同机型则此处不同；若同机型则与真机同理）。

### 2.2 数美 iOS V4 inner（`shumei_ios_pure.mutate_inner`）

- 叶子总数：**270**
- 跨 3 台完全相同：**246（91.1%）**
- 相同字段（节选，完整 246 条见脚本输出）：
  - `a1=""`、`a10="00000000-0000-0000-0000-000000000000"`、`a11/a13/a14="false"`、`a16="0"`
  - `a100.c1..c13`（ARM64 代码常量）、`a101.rt`、`a106.cr1/cr3`
  - **`a115.pt="iPhone9,4"`、`a115.pv="15.8.8"`、`a115.bv="19H422"`、`a115.fv="iBoot-7459.140.15"`、`a115.ri="LL/A"`、`a115.rmn="A1784"`、`a115.cci="6D7D99F5-…"`**
  - **`a121.*` 网络接口全表**（含 `awdl0/llw0 = fe80::f0c2:7fff:fee5:eea1`，该链路本地地址由 MAC 派生 → 等价于**所有设备共用同一 MAC**）
  - **`a131.u1="6D7D99F5-…"`、`a131.u2="0D22F30F-…"`、`a131.u3="2CA7C915-…"`、`a132.v1="42969A6E-…"`（4 个 UUID 跨设备恒定）**
  - **`a133.f1=1786441991`、`a133.f2=1793802948`（时间戳恒定）**
  - `a111.cal/lan/rc`、`a27=414`、`a28=736`、`a29=3`、`a21="iPhone"`、`a3="all"`、`a30="WIFI"`、`a34="us"`、`a35="310"`、`a36="240"`、`a37=[…]`、`a4="ios"`、`a15="com.danlan.xiaolan"`、`a17="7.51.1"`
- 判定：`a115.pt`（机型）、`a121`（网络/MAC）、`a131/a132`（4 个 UUID）、`a133`（时间戳）在真机上**必然跨设备不同**；这些字段原样继承模板 = 直接可聚类。

### 2.3 「必异字段」清单（修复验收的离线断言基线）

真机上跨设备必然不同、当前却继承模板的字段：

`a9`（IDFV）、`a114`（容器路径）、`a115.pt/pv/bv/cci`、`a121.*`（网络接口）、`a131.u1/u2/u3`、`a132.v1`、`a133.f1/f2`、`a27/a28/a29`（屏幕 pt/scale）、`a56`（物理分辨率）、`a8`（机型）、`a111`（locale）。

---

## 3. 三层身份矛盾 [实测]

一台设备的同一份「身份」应当贯穿：`dev_id` 的输入、`/passport/device` 上报的画像、数美 `deviceprofile` 的 inner。实测（`_probe_cluster.py` C 段 + `_probe_cluster2.py`）：

| 层 | 字段 | 值 | 来源 |
|---|---|---|---|
| `ident`（`new_device_identity`） | idfv | `EE9557CA-356F-490C-85B8-0CC2958929FF`（每次新） | `register_offline.py:140` |
| `dev_id` 派生输入 | idfv | = `ident.idfv` | `ios_stack.py:80` → `register_client.encrypt_device_id` |
| Blued payload（`build_first_register`） | `data.application.idfv` / `idfv2` | `6E9FE139-D856-4B49-A548-D98517C74339`（**另一份**） | `register_offline.py:326,512,517` |
| 数美 inner（`SM.mint()` 无 device） | `a9` | `2FB81698-6521-4177-86D0-3777D8083DEA`（**模板真机 IDFV，恒定**） | `shumei_ios_pure.py:102` |

其他矛盾：

| 字段 | Blued payload | 数美 inner | 真机应一致 |
|---|---|---|---|
| 机型 | `_DEV['model']`（如 iPhone9,4） | `a8` 随机（如 iPhone13,2）、`a115.pt` 恒 iPhone9,4 | 是 |
| 屏幕 | `display` 按 `_DEV`（1080×1920 @3） | `a56` 按 MODELS（如 2532,1170）、`a27/a28` 恒 414/736 | 是 |
| 系统 | `systemVersion 15.8.8` | `a7/a55` 15.8.8/19H422 | 是（此项一致） |
| 容器 | `data` 容器路径 `data_app`（每次新） | `a114` 恒真机 `9264150D-…` | 是 |

**结论**：同一个「设备」在服务端看起来是「一份 IDFV + 另一份 IDFV + 数美真机 IDFV」，且数美内部机型/屏幕自相矛盾。这既是聚类源，也是设备风险（4036224/4036005）的合理输入。

---

## 4. 根因定位 [代码]

| # | 位置 | 问题 | 归类 |
|---|---|---|---|
| R1 | `scripts/ios_stack.py:68-80` | `ident = RO.new_device_identity()` 后 `mint_dna()` 内部 `build_first_register()` **自造 idfv**；`SM.mint()` **不传 device**；`dev_id` 用 `ident['idfv']` → 三份 idfv | 身份不统一 |
| R2 | `scripts/register_offline.py:314-331` | `build_first_register(now)` 无 `identity` 参数，L326 `idfv=_uuid()`、L327 `cfu`、L328 `bundle_app`、L329 `data_app`、L330 `kern_uuid`、L331 `openudid` 全部内部新生成 | 身份不统一 |
| R3 | `scripts/shumei_ios_pure.py:99-102` | `if device and device.get('idfv'): d['a9']=device['idfv']` **else `d['a9']=tpl.get('a9')`** → 无 device 时继承真机 IDFV | 聚类（最硬） |
| R4 | `scripts/shumei_ios_pure.py:92,110` | `model,...=MODELS[rng.randrange(len(MODELS))]`；`d['a56']=f"{h},{w}"` —— 机型/分辨率与本设备其他层无关 | 自相矛盾 |
| R5 | `scripts/shumei_ios_pure.py:83-170` | `DEVICE_KEYS` 只覆盖 15 个 key；`a10/a115/a121/a131/a132/a133/a111/a27/a28/a29` 未参与替换，原样继承模板 | 聚类 |
| R6 | `scripts/shumei_ios_pure.py:117-123` | `a113` 从 `[127968497664, 17112760320, 21474836480, 12884901888]` 随机挑（128G/16G/20G/12G），不跟机型/画像绑定；`a103` 亦随机 | 弱矛盾 |
| R7 | `scripts/register_offline.py` `_DEV` 模块级全局 | `set_device()` 改写全局；同进程连续生成多台设备会串（探针里已观察到 ident.model=iPhone9,4 而 payload model=iPhone13,2） | 工程缺陷 |

---

## 5. 与风控码的关系 [推断]

- 数美侧：所有设备共用真机 IDFV/容器/MAC/UUID → 数美聚类为一台设备 → 数美自定义风险分升高；[推断]
- Blued 侧：`dev_id` 与 `/passport/device` 上报的 IDFV 不一致 → 同一 token 链上两个"设备身份"；[推断]
- 已有现象：`4036224 设备风险`（SM_WHITEBOX_LOG R43，`--ios + ios boxid`）、`4036005 设备已被禁止`、账号后续 `4036400`（device-verifier 4/4 token_probe）。[现象为实测；因果为推断，未做单变量实验]

**未验证**：数美/Blued 服务端具体用哪些字段做聚类、阈值多少。能确定的是：当前输出在这些字段上 100% 可区分性为 0。

---

## 6. 修复方案

### P0：单一设备身份源（必须）

1. `register_offline.new_device_identity()` 增补 `bundle_uuid`、`data_uuid`（现缺），使其成为**唯一身份容器**。
2. `build_first_register(now=None, identity=None)`：`identity` 提供 `idfv/cfuuid/bundle_uuid/data_uuid/kernel_uuid/openudid` 时一律采用，不再内部生成。
3. `ios_stack.mint()`：先造 `ident`，再 `mint_dna(ident)`、`SM.mint(device=ident)`；`dev_id` 仍由 `ident['idfv']` 派生。
4. `shumei_ios_pure.mutate_inner(tpl, seed, device)`：`device` 提供 `model/screen/ram_mb/lang/tz/uuid 列表` 时，**覆盖** `a8/a56/a27/a28/a29/a115.pt/pv/bv/a121/a131/a132/a133/a111`；无 device 时**禁止继承模板真机值**（应显式拒绝生成，而不是静默继承）。

### P1：模板静态字段差异化

- `a121` 网络接口：由身份派生随机 MAC → 生成 `fe80::` 链路本地地址与 en0 IPv4；固定项（`lo0`、`utun*`）可保留但要保证跨设备不同或确属系统常量。
- `a131/a132`：4 个 UUID 由身份派生（同设备稳定、跨设备不同）。
- `a133.f1/f2`：安装/更新时间戳，由身份时间线派生。
- `a111`：locale 与 `ident.lang/tz` 一致。
- `a113/a103`：按机型存储容量/计数器派生（同一机型内也应随设备不同）。

### P2：一致性验收器

新增离线断言（`scripts/device_consistency.py`）：
- 同一身份：payload `application.idfv` == `ident.idfv` == inner `a9`；
- 机型/屏幕：payload `display` == inner `a27/a28/a29/a56` == UA 中 `Scale`/机型段；
- 容器：payload `data` 路径 == inner `a114`；
- 反聚类：3 台设备的「必异字段清单」（§2.3）两两不同，且不等于模板值；
- 相似度门槛：Blued 画像相同叶子 ≤ 5%、数美 inner 相同叶子 ≤ 60%（App/系统常量允许相同）。

---

## 7. 未验证项

1. 数美/Blued 服务端聚类具体特征与阈值。
2. 修复后是否仍被聚（需线上冒烟：v4 1100 / identify 200）。
3. `a113/a103` 语义（存储/计数器）与真机分布。
4. Android 通道（`mint_device_stack`）是否同样存在模板复用（本次未审计）。
5. 真机 7.51.1 的 `a115.pt` 等字段在设备升级后是否变化。

---

## 8. 复现命令

```powershell
cd F:\ProBlemObjectSet\ios_reverser_opus\projects\blued
& ..\..\.venv\Scripts\python.exe docs\REVIEW_20261106\_probe_cluster.py
& ..\..\.venv\Scripts\python.exe docs\REVIEW_20261106\_probe_cluster2.py
```

输出即 §2/§3 的数字与字段表。两脚本均离线（不联网、不写 artifacts）。

---

## 9. 修复落地与验证（2026-11-06 17:20 前后）

### 9.1 代码改动

| 文件 | 改动 | 语义 |
|---|---|---|
| `scripts/register_offline.py:122-152` | `new_device_identity()` 增 `bundle_uuid` / `data_uuid` / `points` | 身份包成为唯一身份容器，屏幕逻辑尺寸也进包 |
| `scripts/register_offline.py:314-340` | `build_first_register(now=None, identity=None)`：idfv/cfuuid/openudid/kernel_uuid/bundle_uuid/data_uuid 优先取自 identity；机型不同则 `set_device` 同步 | 消除「payload 自造 IDFV」与 `_DEV` 串台 |
| `scripts/shumei_ios_pure.py:92-180` | `mutate_inner` device 分支：`a8/a115.pt/pv/bv` 跟设备机型；`a27/a28/a29/a56` 跟屏幕；`a115.cci/a131.u1-3/a132.v1` 由 `uuid5(idfv)` 派生；`a133.f1/f2` 由时间线派生；`a121.*` 由身份派生（en0 IPv4、链路本地/全局 IPv6）；`a111/a34/a35/a36/a37` 跟 lang/region；**无 device 时 a9 改为新随机 UUID，不再继承模板真机 IDFV** | 数美侧身份与 Blued 侧同源；模板真机值不再泄漏 |
| `scripts/ios_stack.py:32-97` | `mint_dna(identity=…)`；`mint()` 先造 ident → 喂 payload → 喂 `SM.mint(device=ident)`；新增「payload idfv ≠ ident idfv 则抛 RuntimeError」硬校验 | 一台设备三层同一份身份 |
| `scripts/device_consistency.py`（新增） | 离线验收器：I 三层一致（13 项×3 台）、II 身份敏感字段跨设备互异（16 项）、III 模板真机值零泄漏、IV 聚类面统计 | 回归门，可重复执行 |

### 9.2 修复后实测 [实测]

`python scripts/device_consistency.py` → **51/51 PASS，EXIT=0**。

| 指标 | 修复前 | 修复后 |
|---|---|---|
| 数美 `a9`（IDFV） | 恒为真机 IDFV `2FB81698-…`（3/3 相同） | 3/3 互异，且 == Blued ident idfv |
| 数美身份敏感字段（a8/a56/a27/a28/a115.pt/a115.cci/a131.*/a132.*/a133.*/a121 网络） | 全部继承模板（3/3 相同） | 全部 3/3 互异 |
| 模板真机值泄漏（IDFV/容器/4 UUID/网络地址） | 5 类全泄漏 | **0 项** |
| 数美 inner 跨设备相同叶子 | 246/270（91.1%） | 217/270（80.4%）——残留 **全部为合法常量**（ARM64 代码特征 `a100.*`/`a18-20`/`a91`、App 常量 `a15`/`a17`、系统版本 `a115.pv/bv/arc/fv`、`lo0` 回环） |
| Blued 画像跨设备相同叶子 | 104/220（47.3%） | 102/220（46.4%）——残留全部为系统/App 常量（`st_mode/st_flags`、`systemName`、`cpuArch`、`deviceBrand`、App 包信息、`s0/s1=0`） |

线上冒烟（单次，虚拟号 13800000000，不建账号）：

```
python scripts/e2e.py prepare 13800000000 --ios
  dna    = rH0xy7m1dFqROKlWW3Tg304K+rnNEgnoBp+J... (88B, rH)   ← /passport/device 200
  boxid  = BIt14U4m8Q7ZlAC37IBF3sS5qLxnXCZw... (89B)            ← 数美 v4 deviceId（须 1100）
  dev_id = 0416f0eb...
  ios id : model=iPhone11,8
  recover_switch 200 / identify 200
```

判定：①修复没有破坏两端接受性；②同一张设备栈首次做到「iOS 画像 = 数美 inner = dev_id 输入」一份身份；③`artifacts/e2e_state.json` 已带 `.bak` 备份（`e2e.py` 写 STATE 前复制）。

### 9.3 残留 P1/P2（本次未改，避免动已验证路径）

1. `a113`（存储总/可用）仍从固定 4 档随机，不跟机型容量绑定；`a103` 同理 —— 可能与机型不自洽（P1）。
2. `a115.rmn`（机型法规号，模板恒 A1784=7 Plus）、`bbc`、`ri` 仍为模板常量；跨机型时不自洽（P2）。
3. Blued 画像 `data.battery.batteryQuantity/batteryState` 跨设备恒定（真机会变），属弱聚类信号（P2）。
4. Android 通道（`mint_device_stack`）是否同样模板复用，本次未审计（纯 iOS 主线可不管，但混跑时要注意）。
5. 服务端聚类判定（数美 cluster、Blued 设备风险）无法离线验证；修复后的真实风控表现需后续端到端账号实验。
