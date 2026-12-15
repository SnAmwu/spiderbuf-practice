# 懂车帝 iOS 签名 — 动态注入笔记

> 目标：`com.ss.ios.auto` / AutoMobile v9.1.6 · 设备 UDID `RETIRED_DEVICE_UDID`  
> 工具：项目 `.venv` frida **17.15.3**，**spawn 优先**，裸 `create_script`（无 ObjC bridge → 纯原生 Interceptor + objc C API）  
> 日期：2026-07-15 · **不覆盖** `SIGN_STATIC_ENTRY.md`（留给静态 Agent）

---

## 1. 可复现命令

```powershell
# 推荐：MSManagerML 最小 oracle 短采（≤25s）
.\.venv\Scripts\python.exe projects\dongchedi\scripts\sign_oracle_spawn.py 18

# 模块/字符串/CF 写头侦察（第一轮）
.\.venv\Scripts\python.exe projects\dongchedi\scripts\sign_dynamic.py 20 sign_header_hook.js

# 离线公式对拍（不打业务）
.\.venv\Scripts\python.exe projects\dongchedi\scripts\verify_sign_formulas.py
```

产物：`artifacts/dynamic_*.jsonl` / `dynamic_*_summary_*.json` / `dynamic_formula_verify.json`

---

## 2. 模块表（扩过滤）

| 模块 | 基址（例） | 大小 | 角色 |
|---|---|---|---|
| **AutoMobile** | `0x102054000` | ~322 MB | **主战场**：MSSDK/TTNet/签名串全链进主二进制 |
| **boringssl** | App 内置 | ~0.8 MB | h2 TLS（抓包已用；本轮不重跑全量 SSL） |
| **isecgm** | framework | ~0.3 MB | 导出 `JNI_OnLoad` / `Java_native_IsecBase_*`（安卓移植残件），**未见参与 x-gorgon 写头** |
| libboringssl.dylib | 系统 | — | 系统 TLS，业务 API 多走 App boringssl |
| MetaSec / MSSDK / TTNet / Cronet **独立 dylib** | — | — | **未枚出**（类名在主 image：`MSManagerML` / `MSConfigML` / `TTNetworkManagerChromium`…） |

冷启动模块数 ~719→746；过滤 `meta|msec|mssdk|ttnet|cronet|isec|boring|…` 时除主二进制外多为 Metal/Security 误伤，**真正相关 = AutoMobile + boringssl + isecgm**。

---

## 3. 字符串命中（AutoMobile RVA，ASLR 无关）

| needle | RVA（file/runtime off） |
|---|---|
| `x-khronos` | `0x12183dab` |
| `x-gorgon` | `0x12183db5` |
| `x-ladon` | `0x12183dbe` |
| `x-argus` | `0x12183dcf` |
| `x-ss-stub` | `0x1216e4bc` |
| `x-ss-dp` | `0x11c72a31` |
| `MSManagerML` | 多处，如 `0x11875daf`… |
| `initMSSdk` | `0x1335290a` |
| `BDMetaSecInterface` | `0x1204006a` / `0x136e6736` |

> 静态交叉：对这些 VA 做 xref，优先找 **写入 HTTP header map** 的 C++/ObjC 调用点（见 §7）。

---

## 4. 动态挂点（已钉）

### 4.1 MSManagerML（ObjC，C runtime 取 IMP）

| 方法 | RVA | type encoding | 动态观察 |
|---|---|---|---|
| `-getFeatureHash:Body:` | **`0xea7c7dc`** | `@32@0:8@16@24`（ret id，两参 id） | **冷启动业务请求期间未被动命中** |
| `-getReportRaw:customInfo:mode:` | `0xea7c3e8` | `@36@0:8@16@24i32` | 未在签名路径见到 |
| `-initWithConfig:` | `0xea78c2c` | `@24@0:8@16` | ✅ 冷启动命中；lr ≈ `AutoMobile+0x11104444` |
| `-setDeviceID` | `0xea7b138` | 返回 block | ✅ did=`4210465718185671` |
| `-setInstallID` / `-setMsSettingConfig` | `0xea7b40c` / `0xea7b92c` | — | ✅ 初始化链 |

同 image 相关类（`objc_copyClassNamesForImage`）：`MSConfigML`、`TTNetworkManager` / `TTNetworkManagerChromium`、`BdmsControlUtil`、`CJPayMetaSecManager` 等。  
运行时 **`BDMetaSecInterface` 不是 ObjC 类**（`objc_getClass` 失败 → 更像协议名/符号串）。

### 4.2 写头 API（未命中签名头）

| hook | 结果 |
|---|---|
| `CFHTTPMessageSetHeaderFieldValue` | 挂上，**0 次** `x-gorgon*` |
| `CFURLRequestSetHTTPHeaderFieldValue` | 同上 |
| `NSMutableURLRequest setValue:forHTTPHeaderField:` | 同上 |

结论：签名头在 **TTNet/Chromium 内部** 组装（或 h2 HPACK 路径），**不经过** CF/NSURL 写头 API。与安卓「cronet 侧挂头」同构。

### 4.3 SSL 过滤 `x-gorgon` 字面量

短采内 **0 命中**（h2+HPACK 常不落明文 header name）。全量 SSL 已有 `artifacts/h2_apis.json`，本轮不重复。

---

## 5. RPC oracle 状态

脚本：`hooks/sign_msm_rpc.js` + `scripts/sign_oracle_spawn.py`

| 项 | 状态 |
|---|---|
| 拿到 `MSManagerML` 实例（`initWithConfig:`） | ✅ |
| 被动观察 `-getFeatureHash:Body:` | ❌ 冷启动未调用 |
| 主动 `rpc.featureHash(url, body)` | ❌ `access violation accessing 0x0`（实例在，调用即崩） |

**推断**：请求签名主路径可能是 **TTNet native**（主二进制内 C/C++），`getFeatureHash` 为旁路/旧 API/需特定线程或完整 URL+cookie 上下文；不能当已可用的稳定 oracle。下一步应：静态 xref `x-gorgon` 串 → 找真正 `sign(url, headers)`，再包 RPC。

---

## 6. 公式对拍（基于 `artifacts/h2_apis.json`，离线）

脚本输出见 `artifacts/dynamic_formula_verify.json`：

| 头 | 动态/抓包结论 | 分类 |
|---|---|---|
| `x-khronos` | epoch 秒 | ① 纯算 |
| `x-argus` | **88/88** = `base64(LE_u32(khronos))` | ① |
| `x-ladon` | **88/88** = `base64(BE_u32(khronos))` | ①（**与安卓 Ladon VM 不同**） |
| `x-gorgon` | 一律 `8404…`；pad hex`[8:12]` 见 `0000`/`0801` 两支（历史统计） | ①，算法未还原 |
| `x-ss-stub` | 37 条有 stub；其中 3 条 = `MD5("")`；**本 HAR 无 body，非空 stub 未对拍** | ① 语义同 MD5(body)，待带 body 短采 |
| `x-ss-dp` | `"36"` = aid | ③/配置 |
| `x-medusa` / `x-helios` | 已见形态，本轮未动态钉写入点 | ①+② 倾向 |

---

## 7. 建议与静态交叉验证的点

1. **IDA 打开** `ipa/AutoMobile.decrypted`，字符串 `x-gorgon` @ `0x12183db5` → xref → 写 header 的函数（优先于 ObjC `getFeatureHash`）。  
2. 反编译 **`MSManagerML -getFeatureHash:Body:` @ `0xea7c7dc`**：看是否调同一 native sign；若只是薄封装，找 callee。  
3. `initMSSdk` @ `0x1335290a`、初始化链 lr `0x11104444` / `0x11104134`：对齐 MSSDK 启动与 TTNet `setRequestFilterBlock:`。  
4. `TTNetworkManagerChromium` 的 `setRequestFilterBlock:` / `build*HttpTask*`：静态看 header 字典合并点。  
5. **勿搬** 安卓 `libmetasec_ml.so` 偏移；只对齐协议字段语义。  
6. 带 body 的 POST 再采 1 次 stub（单次，忌刷）完成 MD5 对拍。

---

## 8. Blocker（当前）

| # | Blocker | 影响 |
|---|---|---|
| B1 | 签名头不经 CF/NSURLRequest | 写头 Interceptor 看不到 gorgon |
| B2 | 冷启动不调用 `getFeatureHash:Body:` | 被动 oracle 无样本 |
| B3 | 主动 RPC `getFeatureHash` AV | 尚不能设备侧造签 |
| B4 | 无独立 MetaSec/.so 导出 | 只能主二进制 RVA + 字符串 xref |
| B5 | h2 HPACK | SSL 字面量过滤不可靠（已有 h2 解析产物可复用） |

---

## 9. 与抖音安卓七神差异 / 可复用点

对照文档：[TIKTOK_ANDROID_VS_DONGCHEDI_IOS.md](./TIKTOK_ANDROID_VS_DONGCHEDI_IOS.md)（安卓工程勿搬 so）。

### 动态观察下的差异

| 点 | 抖音安卓 | 懂车帝 iOS（本轮） |
|---|---|---|
| 引擎载体 | `libmetasec_ml.so` + `libsscronet.so` | **全部在 AutoMobile 主 Mach-O**；无独立 metasec dylib |
| 挂头位置 | cronet 组装 | TTNet Chromium **内部**（绕过 CF/NSURL） |
| `x-ladon` | VM rolling-hash + 盐 | **纯 `base64(BE_u32(khronos))`**（动态 88/88） |
| `x-argus` | `base64(LE_u32(khronos))` | **同公式**（88/88） |
| `x-gorgon` | VM/RC4，`8404`+pad`0000` | 同 magic `8404`，pad 有 `0000`/`0801`；**实现不可搬** |
| `x-medusa` 长度 | ~215–271 | 抓包更长族（589+）；未动态钉 |
| ObjC 入口 | — | `MSManagerML` 在，但 **请求路径未走 `getFeatureHash`** |
| isecgm | — | 有 framework，JNI 符号，**不像主签名** |

### 可复用（协议层，非 so）

- 头名集合与分工：短令牌（Khronos/Argus/Ladon/Gorgon/stub）vs 长令牌（Medusa/Helios）。  
- **Argus / Khronos /（iOS）Ladon=BE / stub=MD5(body)** 可直接写进离线拼头。  
- 「先拿 MSSDK 实例 / 设备 id，再签名」的生命周期（`initWithConfig` → `setDeviceID`）可对齐安卓「采指纹再 sign」。  
- 排查手法：扩模块过滤 → 字符串 RVA → 写头 API 是否绕过 → RPC 包统一 `sign`。

### 明确不可复用

- 安卓 `sub_2C7148` / VM / Gorgon RC4 **偏移与常量**。  
- 安卓 Ladon 算法。  
- 用安卓设备 oracle 对拍 iOS Gorgon/Medusa 字节（aid/设备报告空间不同）。

---

## 10. 产物索引

| 路径 | 说明 |
|---|---|
| `hooks/sign_header_hook.js` | 模块+字符串+CF/NSURL 写头 |
| `hooks/sign_access_hook.js` | 字符串读监控 + SSL 过滤 + MSManager 初探 |
| `hooks/sign_oracle_hook.js` / `sign_oracle_v2.js` | 方法枚举 / 类型编码 |
| `hooks/sign_msm_rpc.js` | **最小 RPC 入口** |
| `scripts/sign_dynamic.py` | 通用短采驱动 |
| `scripts/sign_oracle_spawn.py` | **推荐一条命令** |
| `scripts/verify_sign_formulas.py` | Argus/Ladon/stub 离线对拍 |
| `artifacts/dynamic_*` | 各轮 jsonl/summary |
| `artifacts/dynamic_formula_verify.json` | 公式统计 |
