# 懂车帝 iOS — 签名静态入口图

日期: 2026-07-15  
二进制: `projects/dongchedi/ipa/AutoMobile.decrypted`（cryptid=0，imagebase=`0x100000000`）  
方法: Mach-O 段映射 + ADRP/ADD 字符串 xref + Capstone 反汇编 + ObjC method_list 解析  
对照: [TIKTOK_ANDROID_VS_DONGCHEDI_IOS.md](TIKTOK_ANDROID_VS_DONGCHEDI_IOS.md) / [SIGN_REUSE_VS_DY.md](SIGN_REUSE_VS_DY.md)

## 0. IDA / ida-pro-mcp 状态

| 项 | 状态 |
|---|---|
| Cursor `ida-pro-mcp` | 已实际调用：AutoMobile 曾在 `:13338`（`select_instance` 成功）；`find` 命中 `x-gorgon@0x112183db5`；`xrefs_to` 空（分析未完）；`decompile` 当时失败（函数未定义） |
| AutoMobile IDA | PID ~29804，`.id0` 持续增长（分析中）；MCP 插件间歇 ConnectionRefused → 分析完后 **Ctrl+Alt+M** 重开再选 13338 |
| 离线 xref | `scripts/scan_gorgon_xrefs.py` → gorgon 仅白名单 `0x10f118140` 一带（与文档一致） |
| 纯算进度 | 见 [SIGN_PURE_IOS.md](SIGN_PURE_IOS.md) |

**不要空等**：下列入口已由离线静态扫出，可直接挂 Frida；Hex-Rays 就绪后补 CFF `0x10ea81374`。

---

## 1. 入口地址表（VA，imagebase `0x100000000`）

### 1.1 签名头字符串（字面量）

| 符号 | VA | 角色判定 |
|---|---|---|
| `x-khronos` | `0x112183dab` | TTNet **头名白名单**字面量（与 gorgon 同簇） |
| `x-gorgon` | `0x112183db5` | 同上 |
| `x-ladon` | `0x112183dbe` | 同上 |
| `x-tython` | `0x112183dc6` | iOS 白名单多出的头名（抓包未强调） |
| `x-argus` | `0x112183dcf` | 同上（**≠** Hybrid `Argus*` 类） |
| `x-ss-stub` | `0x11216e4bc` | 白名单成员 |
| `X-SS-STUB` | `0x1118759fc` / `0x111eeaa9c` | 另一处大小写形态 |
| `x-ss-dp` | `0x111c72a31` | 白名单；抓包值=`"36"`=aid |
| `x-medusa` / `x-helios` | **二进制无明文**（ASCII/UTF16 均无） | 运行时拼装或混淆；只能从抓包确认 |

同簇邻近还有：`x-ss-req-ticket` / `x-tt-bypass-dp` / `x-client-ip-v4` / `x-tt-trace-id` 等 TTNet 头。

### 1.2 关键代码点（真伪已分）

| VA | 名称/角色 | 真签名生成？ | 说明 |
|---|---|---|---|
| `0x10f117ef4` | TTNet 头名集合初始化（SUB SP 入口） | **否** | 把 ~0x23 个头名（含八神短头）塞进 `std::string` 表，再 insert |
| `0x10f118140`–`0x10f118188` | 上函数内 ADRP 引用 gorgon/ladon/argus | **否** | 仅取 C 字符串指针 |
| `0x10f117dcc` | 字符串构造辅助 | 否 | allowlist 循环调用 |
| `0x10f0650fc` | 集合 insert 辅助 | 否 | allowlist 尾部 |
| `0x110d76924` | ObjC IMP **`initMSSdk`** | **初始化入口（是）** | method_list `@0x117acd1d8` 第 0 项；同表含 `initMssdkStart/End` 计时 |
| `0x10f130840` 一带 | TTNet 管线阶段（含 `security_callback`） | **挂头路径上（强相关）** | 字符串 `security_callback`/`mssdk_post`/`oec_callback` |
| `0x10f13456c` | `mssdk_mode` / `mssdk_native` 引用点 | 配置/分支 | MetaSec 原生路径开关 |
| `0x10f1358d8` | security 路径子例程 | 辅助 | 从 `0x10f130d90` 调用 |

### 1.3 ObjC / 类（oracle 候选）

| 符号 | 证据 | 备注 |
|---|---|---|
| `MSManagerML` | 类型编码 `@"MSManagerML"...`；ivar `T@"MSManagerML",&,N,V_ml` | **主算法 oracle 类**；本次未扫到 DATA 绝对 `class_name*`（可能相对指针/延迟），IDA 就绪后补 classref |
| `MSConfigML` | 同上 block 类型编码簇 | 配置 |
| `BDMetaSecInterface` | 字符串 VA `0x11204006a`；DATA ptr `@0x114d3e870` | 接口层 |
| `initMSSdk` | sel VA `0x11335290a` → IMP `0x110d76924` | MSSDK 启动 |
| `TTNetworkManager` / `TTNetworkManagerChromium` / `TTNetworkManagerImpl` | 字符串+C++ RTTI | 网络栈宿主；近旁有 `ByteDance-MSSDK` |
| `ArgusInitializer` / `ArgusStrategyManager` / `ArgusLynx*` … | `BDXSecureKit/.../Argus*.m` 路径串 | **Hybrid/Web 策略，不是 x-argus 头算法** |

---

## 2. 调用链（请求发出 → 签名头）

```
App 业务请求
    │
    ▼
TTNetworkManager / TTNet (Chromium 栈)
    │
    ├─ 启动期: ObjC initMSSdk  ──IMP──► 0x110d76924
    │            └─ 计时字段 initMssdkStart/End（同 method_list）
    │
    ├─ 配置/白名单: 0x10f117ef4
    │     注册头名集合 { x-ss-stub, x-khronos, x-gorgon, x-ladon, x-tython, x-argus, x-ss-dp, ... }
    │     ※ 这是「允许/识别这些头」，不是算 Gorgon
    │
    ├─ 请求管线阶段串: security_callback / mssdk_post / mssdk_native / oec_callback
    │     代码区 ≈ 0x10f130840 … 0x10f1345xx
    │     ※ MetaSec 在 TTNet 回调里介入；此处是挂头观测窗口
    │
    └─ MSSDK 核心: MSManagerML (+ MSConfigML / BDMetaSecInterface)
          ※ 真正产出 x-gorgon / x-medusa / x-helios 的函数体
          ※ 本次静态：类名与类型编码已钉死；**具体 -[MSManagerML xxx] IMP 待 IDA ObjC 解析或 Frida 枚举**
          │
          ▼
     HTTP/2 请求头: x-gorgon / x-khronos / x-argus / x-ladon / x-medusa / x-helios / x-ss-stub / x-ss-dp
```

### 真生成 vs 同名串（必读）

| 类别 | 例子 | 处置 |
|---|---|---|
| TTNet 头名白名单 | `0x10f117ef4` 对 `x-gorgon` 等 | 可作字符串锚点，**勿当 oracle** |
| Hybrid Argus* | `ArgusLynxSecurityHandler` 等 | **与 x-argus 无关** |
| MSSDK 初始化 | `initMSSdk` @ `0x110d76924` | 生命周期入口 |
| MSSDK 管理器 | `MSManagerML` | **Frida RPC 主目标** |
| 管线阶段名 | `security_callback` @ `0x10f130ce4` | 挂头前后观测 |

---

## 3. 建议 Frida 挂点（frida17 裸注入 / 纯 Interceptor）

> 设备侧常无 ObjC bridge → **优先绝对地址 Interceptor**（ASLR：用模块基址 + 文件内 RVA）。  
> RVA = VA − `0x100000000`。

| 优先级 | Hook | RVA | 用途 |
|---|---|---|---|
| P0 | `Interceptor.attach(base+0x10d76924)` | `0x10d76924` | `initMSSdk`：确认 MSSDK 初始化时机与参数 |
| P0 | 枚举/扫描导出或符号含 `MSManager`/`MetaSec`；或 hook `objc_msgSend` 过滤 sel `initMSSdk` | — | 无 ObjC bridge 时的兜底 |
| P1 | `base+0xf130840` 一带（`security_callback` 引用函数） | `0xf130840` | 请求进入 MetaSec 回调前后 dump 头 map |
| P1 | `base+0xf13456c` | `0xf13456c` | `mssdk_native` 分支 |
| P2 | `CC_MD5` / `CC_MD5_Update`（系统或内置） | — | 对拍 `x-ss-stub` = `UPPER(hex(MD5(body)))` |
| P2 | 字符串比较目标 `"x-gorgon"`（若有 `strcasecmp`） | — | 追到真正 `setHeader` 写点 |
| 避免 | `0x10f117ef4` allowlist | — | 噪声大、非算法 |

**RPC oracle 目标形态**（静态清晰后最小验证）：

```text
sign(url, header_block_or_dict, khronos?) → {x-gorgon, x-ladon, x-argus, x-khronos, x-medusa?, x-helios?}
```

优先在 `MSManagerML` 实例方法上包一层；若一时找不到 IMP，先在 `security_callback` 站点 dump 已算好的头值当黑盒对照。

---

## 4. 与安卓抖音入口的差异（摘要）

| | 安卓抖音 | 懂车帝 iOS |
|---|---|---|
| 主入口 | `libmetasec_ml.so` `sub_2C7148(url, header_block)` | **无独立 so**；链进主二进制 `MSManagerML` / TTNet 回调 |
| 可搬偏移 | ❌ | ❌ |
| 短公式 | Argus/Khronos 一致；Ladon=VM | Argus/Khronos 一致；**Ladon=BE(khronos)** |
| 长令牌 | Medusa/Helios/Perseus 有明文与 VM | Medusa/Helios **无明文串**；无 Perseus |

详见 [SIGN_REUSE_VS_DY.md](SIGN_REUSE_VS_DY.md)。

---

## 5. IDA 就绪后补做（MCP）

1. `select_instance` 切到 AutoMobile  
2. `find` / `xrefs_to`：`x-gorgon`、`MSManagerML`、`initMSSdk`  
3. 确认 `0x10f117ef4` 函数名；给 `0x110d76924` 命名 `initMSSdk`  
4. ObjC 窗口拉 `MSManagerML` 方法列表 → 标出可能的 `sign`/`getToken`/`securityBody` IMP  
5. 回填本表「具体生成函数」一行  

---

## 6. 风险

- e2e 验证自造签名：**单次 / 长间隔 / 先存 code=0 基线 / 连续失败即停**  
- 勿把 Hybrid `Argus*` 当 x-argus  
- 勿搬安卓 `sub_2C7148` 偏移进 iOS
