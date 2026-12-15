# 安卓抖音八神 vs 懂车帝 iOS 签名对照

> 只读对比笔记（2026-07-15）。安卓源：`E:\PythonCodeObject1\APPCodeObjectdemo1\projects\tiktok`；iOS 抓包：`artifacts/h2_apis.json`（88 条带 `x-gorgon`）。

## 1. 安卓项目地图（抖音 / TikTok）

| 项 | 值 |
|---|---|
| App | `com.ss.android.ugc.aweme` v39.4.0，`aid=1128` |
| 签名入口 | `libmetasec_ml.so` → **`sub_2C7148(char* url, char* header_block)`** |
| 核心 VM | `sub_2BA620`（sign-VM）；Gorgon RC4 `@0x2c29dc` |
| 挂头 | `libsscronet.so`（TTNet）组装；`x-ss-stub` 在 cronet 侧 `MD5(body)` |
| 可调用 | `scripts/eightgod_pure.py` → `eightgod_sign(url, header, clock=...)` |
| 引擎 | `scripts/metasec_vm.py`（unicorn 跑真 so）；文档 `docs/EIGHTGOD_FINAL.md` / `USAGE.md` |
| 设备 oracle | `hooks/eightgod_uprobe_oracle.sh`（Frida 在抖音常死时的 fallback） |

**输入**：完整 URL + CRLF header block（须含 Cookie / `X-SS-STUB` / `X-Khronos`）。  
**输出**：`X-Gorgon` / `X-Ladon` / `X-Argus` / `X-Khronos` / `X-Helios` / `X-Medusa` / `X-Perseus`（八神；口语「7神」常略 Perseus）。

### ①②③ 分类（安卓已钉死）

| 头 | 类 | 说明 |
|---|---|---|
| Khronos / Argus | ① 纯算 | 时间；Argus=`base64(LE_u32(khronos))` |
| Gorgon / Ladon | ① + 自选堆盐 | 请求签名；盐可任意（服务器接受） |
| Helios / Medusa / Perseus | ① 序列化 + ② 设备报告 | 遥测；字节级需设备态 |
| `x-ss-stub` | ① | `UPPER(hex(MD5(body)))` |
| `.msdata` mssdk 配置 | ③ 透传 | 服务器下发，采一次喂引擎，别当算法撕 |

## 2. 懂车帝 iOS 现状

| 项 | 值 |
|---|---|
| Bundle | `com.ss.ios.auto`，`aid=36`，`app_name=automobile`，v9.1.6 |
| 业务域 | `api5-normal-sinfonlinec.dcarapi.com` 等，`/motor/...` |
| 网络栈 | App 内置 `boringssl` + h2；query 可见 `ttnet_version=4.2.243.17-douyin` |
| MSSDK | 有 `mssdk5-normal-lf.zijieapi.com` 流量（引擎在，但模块名尚未在 hook 过滤里枚出） |
| 已见签名头 | `x-gorgon`/`x-khronos`/`x-argus`/`x-ladon`/`x-medusa`/`x-helios` + `x-ss-dp`/`x-ss-stub`/`x-tt-trace-id` |
| **未见** | `x-perseus`（88/88 为 0） |
| 产物 | `scripts/capture.py` + `hooks/net_capture.js`；解析 `artifacts/h2_apis.json` |

### 样本形态统计（88 条）

| 头 | iOS 形态 | 与安卓对照 |
|---|---|---|
| `x-gorgon` | 52 hex，前缀一律 `8404`；中间 4 字节 `0000`(53) 或 `0801`(35) | 同族 magic；**pad 不恒为 0000**（安卓文档固定 `0000`） |
| `x-khronos` | epoch 秒 | 一致 |
| `x-argus` | **88/88** = `base64(LE_u32(khronos))` | **公式一致，可直接复用** |
| `x-ladon` | **88/88** = `base64(BE_u32(khronos))` | **与安卓完全不同**（安卓=VM rolling-hash+双堆盐） |
| `x-helios` | raw 36B | 长度同；内容算法未证同源 |
| `x-medusa` | raw **589/605/669/701** | 安卓约 215–271；**长度族不同** |
| `x-ss-stub` | 32 hex（含空 body `D41D8CD9…`） | 语义同 MD5(body)，待 iOS 对拍 body |
| `x-ss-dp` | `"36"` | = aid，透传/配置型 |

## 3. 可否复用结论

| 策略 | 适用 |
|---|---|
| **直接搬安卓 `eightgod_pure.py` / `libmetasec_ml.so` 偏移** | ❌ 平台/so/aid/版本不同；Ladon 语义已证伪同源 |
| **只搬协议形态（头名、stub、khronos、dp、8404 族）** | ✅ 当 checklist / 抓包过滤器 |
| **搬纯公式：Argus / Khronos /（iOS）Ladon=BE / stub=MD5** | ✅ Argus+Khronos 跨端一致；**iOS Ladon 用本端公式，勿用安卓 Ladon** |
| **安卓当字节级 oracle 对拍 iOS Gorgon/Medusa** | ❌ 输入空间（aid/设备报告/VM 常量）不同，对不上 |
| **安卓当「家族语义」参考（短令牌 gate / 长令牌遥测）** | ✅ 指导分诊，不替代 iOS 还原 |
| **iOS 侧重：Frida RPC + 找 MetaSec/TTNet 入口** | ✅ 主路径 |

**核心判断**：协议头名同源（字节系 MSSDK/TTNet），**实现不能直接复用**。iOS 上 Ladon 已退化为纯时间 BE，说明同名头在不同端/版本可换算法——Gorgon/Medusa/Helios 更须按 iOS 二进制重走。

## 4. 静态入口已更新（2026-07-15）

详见：

- [SIGN_STATIC_ENTRY.md](SIGN_STATIC_ENTRY.md) — iOS VA / 调用链 / Frida 挂点  
- [SIGN_REUSE_VS_DY.md](SIGN_REUSE_VS_DY.md) — 与安卓 `sub_2C7148` 的复用边界  

要点：`x-gorgon` 等字面量的代码 xref 落在 TTNet **头名白名单** `0x10f117ef4`（非生成器）；真路径看 `initMSSdk` IMP `0x110d76924` + `MSManagerML` + `security_callback` 管线。**禁止**搬安卓 so 偏移。

## 5. 下一步最小动作

1. **Frida（P0）**：Interceptor `base+0x10d76924`（initMSSdk）+ `base+0xf130840`（security_callback 区）；枚举 `MSManagerML` 方法做 RPC oracle。  
2. **验 stub**：对带 body 的 POST，主机算 `MD5(body).hex().upper()` 对拍 `x-ss-stub`（单次，忌刷）。  
3. **IDA MCP**：AutoMobile `.i64` 分析完并注册 MCP 后，补 `MSManagerML` 方法 IMP 表。  
4. **短令牌优先**：Argus/Khronos/（iOS）Ladon + stub → 再拆 Gorgon（`0801` vs `0000`）；Medusa/Helios 后置。  
5. **e2e**：有 code=0 基线后再测自造签名；失败即停，防软封。
