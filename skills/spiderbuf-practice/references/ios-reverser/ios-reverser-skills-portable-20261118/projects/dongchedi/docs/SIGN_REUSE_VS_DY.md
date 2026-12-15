# 懂车帝 iOS vs 抖音安卓「七/八神」复用结论

日期: 2026-07-15  
安卓源: `E:\PythonCodeObject1\APPCodeObjectdemo1\projects\tiktok`（`docs/EIGHTGOD_FINAL.md`，`libmetasec_ml.so`）  
iOS 源: 抓包 `artifacts/h2_apis.json` + 静态 `docs/SIGN_STATIC_ENTRY.md`

## 1. 头名对应

| 头 | 安卓抖音 | 懂车帝 iOS | 可复用？ |
|---|---|---|---|
| `X-Khronos` / `x-khronos` | epoch 秒字符串 | 同 | ✅ 公式可抄 |
| `X-Argus` / `x-argus` | `base64(LE_u32(khronos))` | **88/88 同公式** | ✅ 公式可抄 |
| `X-Ladon` / `x-ladon` | VM rolling-hash + 双堆盐 → BE32 → b64 | **88/88 = `base64(BE_u32(khronos))`** | ❌ 语义已证伪同源；用 **iOS 公式** |
| `X-Gorgon` / `x-gorgon` | RC4 @`0x2c29dc`，magic `8404`，pad 常 `0000` | 52 hex，前缀 `8404`；pad `0000` 或 `0801` | ❌ 同族形态；**算法须 iOS 重做** |
| `X-Helios` / `x-helios` | 36B，sign-VM | 36B；**二进制无明文串** | ❌ iOS 重做 / RPC |
| `X-Medusa` / `x-medusa` | ~215–271B | **589–701B 长度族不同**；无明文串 | ❌ iOS 重做 / RPC |
| `X-Perseus` | 有 | 抓包 **0/88** | iOS 可忽略 |
| `X-SS-STUB` | `UPPER(hex(MD5(body)))` | 同形态（含空 body `D41D8CD9…`） | ✅ 语义可抄；对拍一次即可 |
| `x-ss-dp` | — | `"36"` = aid | ✅ 透传/配置 |
| `x-tython` | 未见强调 | iOS TTNet 白名单有字面量 | 待抓包确认是否发出 |

## 2. 静态入口差异（核心）

| | 安卓 | iOS（懂车帝） |
|---|---|---|
| 载体 | `libmetasec_ml.so` | **主二进制 AutoMobile**（无独立 MetaSec so） |
| 签名入口 | **`sub_2C7148(char* url, char* header_block)`** | **`MSManagerML` + TTNet `security_callback` 管线**；初始化 `initMSSdk` IMP `0x110d76924` |
| 挂头 | `libsscronet.so` / TTNet | 内置 TTNet（`ttnet_version=…-douyin`）+ 头名白名单 `0x10f117ef4` |
| 偏移复用 | — | **禁止**把 `sub_2C7148` / VM `sub_2BA620` / Gorgon `0x2c29dc` 搬到 iOS |

iOS 上 `x-gorgon` 等字符串的 **ADRP xref 落在白名单初始化**，不是安卓那种「单一 sign(url,headers) 入口函数」的直接锚点。

## ③ 分类（沿用全局心法）

| 头 | 类 | 说明 |
|---|---|---|
| Khronos / Argus /（iOS）Ladon | ① | 纯时间公式，主机可离线 |
| Gorgon | ①（+ 可能堆盐） | 客户端纯算；须 iOS 还原或 RPC |
| Helios / Medusa | ①+② | 长令牌/遥测；长度已与安卓分叉 |
| `x-ss-stub` | ① | MD5(body) |
| `x-ss-dp` / mssdk 配置 | ③ | 透传或下发 |

## 4. 策略清单

| 策略 | 结论 |
|---|---|
| 搬 `eightgod_pure.py` / unicorn 跑安卓 so 出 iOS 头 | ❌ |
| 搬头名 checklist + stub/khronos/dp 形态 | ✅ |
| 抄 Argus / Khronos / iOS-Ladon=BE / stub=MD5 | ✅ |
| 安卓字节级对拍 iOS Gorgon/Medusa | ❌ |
| 安卓当「短令牌 gate / 长令牌遥测」语义参考 | ✅ |
| iOS：Frida RPC @ `MSManagerML` / `security_callback` | ✅ 主路径 |

## 5. 下一步（静态已清后）

1. Frida 挂 `initMSSdk` + `security_callback` 区，dump 写出头  
2. 枚举 `MSManagerML` 方法 → RPC `sign(...)`  
3. 短令牌先落地 Python；Gorgon 注意 `0801` vs `0000` 两支  
4. Medusa/Helios 后置或长期 RPC 中继  
5. IDA MCP 就绪后补 `MSManagerML` 方法 IMP 表回 `SIGN_STATIC_ENTRY.md`
