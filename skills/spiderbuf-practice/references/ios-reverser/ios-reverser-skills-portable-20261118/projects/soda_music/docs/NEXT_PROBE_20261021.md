# task-9 单次 probe：B2 遗留（SecKey/HMAC/SecItem）+ B1（0x10cd7e690 / 0x10cdb9218 / XOR helper）

- 时间：2026-10-21 22:11–22:12（单次 spawn，45s 窗口，`dynamic/runs/20261021_221115_np1`）
- 设备/通道：iPhone X（arm64e）/ iOS 16.7.15 / 魔改 Frida 17.15.3 → 27045；未点业务按钮、未改 tunnel/代理、未导出私钥
- 脚本：`scripts/dyn_np_probe1.js`（hook）+ `scripts/dyn_np_report2.py` / `scripts/dyn_np_verify.py`（离线核算）
- 证据：`dynamic/nextprobe/summary.md`、`dynamic/nextprobe/np1.events.jsonl` / `.meta.json`

---

## 0. 结论速览

| 编号 | 结论 | 置信度 |
| --- | --- | --- |
| **NP-01** | **`req_sign_ree` 完全闭环**：`base64(HMAC-SHA256(K, "ticket=<x-tt-token>&path=<path_without_query>&timestamp=<unix>"))`，运行期 `K = 5ff8076116373bc88372273c686915b7ef882a686aa688a4f96a214d88e8577d`（32B 常量）；**抓包 3/3 like 请求复算 PASS** + 运行期自校验 16/17 对 PASS | **高（可复现）** |
| **NP-02** | `req_sign`（ECDSA P-256/SHA256 DER 70–71B）的**被签数据同步抓到**：461/477/479B，内容与 HMAC 同一 `ticket=<x-tt-token>&path=...&timestamp=...` 字符串（与 `TG_OFFLINE` 离线还原一致） | 高 |
| **NP-03** | `req_sign_ree` 的 content 完整格式观测（含 token 内 `-3.0.4` 段）：`ticket=<x-tt-token>-<sdkver>&path=<path>&timestamp=<unix>`；path 为**无 query** 的路径（如 `/passport/user_info/get_sec_ts/`、`/api/byte/config/v5/`） | 高 |
| **NP-04** | 安全 filter `0x10cdb9218` **每请求运行**（45s 内 ≥30 次，采样封顶）；`0x10cd7e690`（B1 CFF 核心）启动窗口 **0 次调用** | 高 |
| **NP-05** | `0x10cc5eb1c`（XOR helper）**Interceptor 无法挂载**（`unable to intercept function at 0x10f6cab1c`）→ 需 HWBP；本轮未取得运行期解密串 | 高（失败事实） |
| **NP-06** | `SecItemCopyMatching` 运行期调用 10 次；`SecKeyCopyAttributes` 返回 **CFDictionary(count=20)**，但本轮 `CFGetTypeID` 导出解析失败 → **kSecAttrTokenID（SE/REE）未判定** | 中（部分） |
| **NP-07** | 程序侧对 `K` 的来源：二进制原始字节 & V1_ror 加密形态均 **0 命中** → 运行期派生/加密（待查 V3_lcg/.mss key 材料） | 中 |

---

## 1. B2：req_sign_ree 公式闭环（NP-01/NP-03）

### 1.1 运行期捕获（CCHmacOneShot）

- `CCHmacOneShot`（CommonCrypto 导出）hook 成功；45s 内 in/out 各 20 次（采样封顶）。
- 关键调用样本（`dynamic/nextprobe/summary.md §1`）：
  - alg=**2**（`kCCHmacAlgSHA256`），key_len=**32**，key 恒定：
    `5ff8076116373bc88372273c686915b7ef882a686aa688a4f96a214d88e8577d`
  - data（ASCII，len=484）：
    `ticket=003f9d81f85f62e51e2ed57a89a2d742520407d8c49ac07c670404dee9965b4b…-3.0.4&path=/passport/user_info/get_sec_ts/&timestamp=1792591878`
  - 客户端输出 mac（32B）与本机 `HMAC-SHA256(key,data)` **逐字节一致**（自校验 16/17 对 PASS；1 对为嵌套/重入导致的事件配对歧义，非算法不符）
  - 调用者：`SchubertAppStore+0x9ee5598`，栈 `+0x9ef9b40`（TicketGuard 域）

### 1.2 抓包 3/3 复算（`scripts/dyn_np_verify.py`）

```
content = "ticket=<x-tt-token>&path=<path_without_query>&timestamp=<unix>"
req_sign_ree = base64( HMAC-SHA256(K, content) )
K = 5ff8076116373bc88372273c686915b7ef882a686aa688a4f96a214d88e8577d
```

| like | content_len | 抓包 req_sign_ree | 本地复算 | 结果 |
| --- | --- | --- | --- | --- |
| #1 | 478 | `FxFVW4gNJHjVWDwZ7Jac0+RnxG73TOcT+/EIkNsh1VQ=` | 同 | **PASS** |
| #2 | 478 | `w7VUZm2reYXKTV9oxiMhPiqz+jalD9ncy0f9LGp3y3g=` | 同 | **PASS** |
| #3 | 478 | `OnbTPjf8yH/Bfe9Rcd66hL7XM8yzUBSV39P1a4xExrw=` | 同 | **PASS** |

→ **B2 的 `req_sign_ree` 缺口闭合**：算法/内容/密钥三元组全部确定（密钥来源见 NP-07）。

### 1.3 副产物：signed content 真实格式

- `ticket` 字段 = `x-tt-token`，其值在本会话为 `003f9d81…-3.0.4`（即 token 串尾部带 SDK 版本段）；`path` 无 query；`timestamp` 为 unix 秒。
- 与 `TG_OFFLINE` 的离线还原一致；本轮进一步确认 **`path` 在不同请求分别取 `/passport/user_info/get_sec_ts/`、`/api/byte/config/v5/`、`/service/2/app_alert_check/` 等**（即每个请求独立签名）。

## 2. B2：SecKeyCreateSignature 被签数据（NP-02）

- stub `0x10e995830` hook 成功；45s 内 **3 次**（ticket/证书周期，与 `TG_DYNAMIC` 结论一致）。
- 被签数据长度 **461 / 477 / 479B**，内容与 §1.3 同一 `ticket=…&path=…&timestamp=…` 字符串（`summary.md §2` 全文）。
- 返回 **DER ECDSA**：长度 70–71B（`30 45 02 21 00 …` / `30 44 02 20 …`）。
- `SecKeyCopyAttributes(key)` 返回 CFDictionary，**count=20**；`kSecAttrTokenID`/`kSecAttrApplicationLabel` 本轮未读取（见 §3）。

## 3. B2：Keychain / TEE 判定（NP-06，未完成）

- `SecItemCopyMatching` 10 次（query 为 CFDictionary，count 3–6），返回 `-25300(errSecItemNotFound)` 与 `0(success)`；
- `SecKeyCopyAttributes` 的字典 **count=20** 说明拿到完整属性表，但本轮 `CFGetTypeID` 导出未解析成功 → 类型门控导致 `tkid/labl` 读取为空；
- **TEE(SE) vs REE 仍未判定**。下一轮：跳过 `CFGetTypeID` 门控，直接 `CFDictionaryGetValue(attrs, CFSTR("tkid"))`→`CFStringGetCString`；`labl` 用 `CFDataGetBytePtr`；并 hook `SecKeyCreateRandomKey`/`SecKeyCopyPublicKey` 观察密钥生成/公钥导出。

## 4. B1：签名核心与 filter（NP-04/NP-05）

| 目标 | 运行期结果 |
| --- | --- |
| `0x10cd7e690`（switch-CFF 核心） | **启动窗口 0 次调用**（hook 已装；与 V3 静态推断一致：不在启动请求路径） |
| `0x10cdb9218`（安全 filter invoke） | **每请求运行**（45s ≥30 次，采样封顶）；入参为非 ObjC C++ 对象（a1=request、a2=固定上下文） |
| `0x10cc5eb1c`（XOR helper） | **Interceptor 挂不上**（`0x10f6cab1c`；混淆/重定位限制，符合 SIGN_CORE 描述的热点 helper）→ 需 HWBP 或 Hooking 替代 |

## 5. 与既有结论的差异/更新

1. `req_sign_ree` 从"疑 HMAC、225 组变体不匹配"→**公式确定并 3/3 复算通过**（此前 225 组未覆盖正确 key/格式组合；正确 key 为运行期 32B 常量，非 ticket 派生简单值）。
2. `req_content` 字符串（`"ticket,path,timestamp"`）确认为**字段顺序说明**；实际被签数据是 `ticket=…&path=…&timestamp=…`（与 TG_OFFLINE 一致，本轮提供运行期直接证据）。
3. `0x10cd7e690` 在启动流量中不触发 → B1 运行期需业务动作或其它调用入口。

## 6. 未解项 + 下一步最小动作

| 编号 | 未解 | 下一步 |
| --- | --- | --- |
| C-NP-01 | **HMAC key `5ff80761…` 的来源**（硬编码/服务端下发/MSSDK 派生） | ①V3_lcg 加密形态扫描 + `.mss_64750e04`/`.msf3_*` 的 16B 材料做 KDF 组合测试；②`CCHmac` 调用者 `0x9ee5598` 静态回溯 key 来源；③`SecItem`/CF 字典里找 32B data |
| C-NP-02 | `tkid`（SE/TEE vs REE 软件密钥） | 直接 `CFDictionaryGetValue(attrs, "tkid"/"labl")`，不依赖 `CFGetTypeID`；补 hook `SecKeyCreateRandomKey`、`SecKeyCopyPublicKey` |
| C-NP-03 | `0x10cd7e690` 调用入口/输出 0x28B | 业务触发窗口（进入播放/点赞）短时 hook；或静态逆其唯一调用者链 |
| C-NP-04 | `0x10cc5eb1c` 运行期解出的字符串（cdi/sh 模板、32hex 常量、medusa/helios 头名） | HWBP（`Thread.setHardwareBreakpoint` / `setHardwareWatchpoint`）+ 手读 fp 栈 |
| C-NP-05 | verify_pub_key/App Attest 在何种条件下发生（本轮 0 次） | 证书缓存对照（需 Lead 批准）或服务端错误码触发实验 |

## 7. 复现

```powershell
# 单次 probe
.\.venv\Scripts\python.exe projects\soda_music\dynamic\dyn_run.py `
  --spawn --js projects\soda_music\scripts\dyn_np_probe1.js --duration 45 --outname np1

# 汇总（事件配对 + 运行期 HMAC 自校验 + 抓包 3/3）
.\.venv\Scripts\python.exe projects\soda_music\scripts\dyn_np_report2.py
.\.venv\Scripts\python.exe projects\soda_music\scripts\dyn_np_verify.py
```

## 8. 边界

- 单次 spawn、最小 hook；`SecKeyCreateSignature`/`SecItem` 只做 CF API 读取，未导出私钥；
- 本轮无崩溃（对照：上一轮 tg4 崩溃根因=对 `CFTypeRef*` out-param 误调 objc_msgSend，本轮已修正为二次解引用 + CF API）；
- 未点业务按钮；未改设备 tunnel/代理/未重装；`0x10cc5eb1c` hook 失败属 Interceptor 限制，已记录不改道。
