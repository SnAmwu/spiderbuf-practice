# ALGO_DEVICEHASH —— anti-token 34B shortData 的 `device_hash`（8B）纯算化

> 任务：task-11。上一轮（task-8）把 wire anti-token 封装层 ① 还原后，34B 偏移 26..33 的 8B
> 只能以观测常量 `484d985c7632aebf` 表示（标 ② 未解）。本轮**已把该常量纯算化**：
>
> **`device_hash = CFStringHash64(device_uuid)` 的 8B 小端（little-endian u64）**
> - `device_uuid` = `-[AMDevice deviceID]` = 注册 payload `/api/galen/app_device/record` body
>   `user_trace_vo.ext.uuid` 的 36 字符 UUID（客户端生成/持久化的 `__DEVICE_ID__`，不是服务端下发秘密）；
> - hash 算法 = CoreFoundation 经典 CFString hash，**64-bit CFHashCode 口径**（抓包设备 arm64/iOS 15.8.8 不按 32-bit 截断）；
> - 验证：35/35 wire token 解密出的 device_hash + 57/57 flows 历史 token，**纯算逐字节相等**；
>   32-bit 截断口径/其它设备画像值（IDFV、install_token、pdd_id）均不命中（区分性）。
>
> 判定：**① 纯算**（依赖客户端可控的 uuid，见 §5）；旧 ALGO_ANTITOKEN §8.1「② 未解」**SUPERSEDED**。
> build `202610181455` / iPhone 7 Plus iOS 15.8.8 观测样本（10-21 抓包）。

---

## 1. 观测事实（动态，强）

| 项 | 值 | 来源 |
|---|---|---|
| wire token 形态 | `1ac` + 64 标准 base64 = 67 字符 | 35 条 `artifacts/antitoken_wire_samples.json` |
| 解密（`risk_antitoken.decrypt_anti_token`） | 34B，`08 f0` + pdd_id(8) + server_time(8) + random(8) + **device_hash(8)** | 35/35 可解 |
| device_hash（内存字节） | **`48 4d 98 5c 76 32 ae bf`**（LE u64 = `0xbfae32765c984d48`） | 35/35 恒定；run⑤ hook 的 26 条 34B 亦同 |
| flows 历史去重 token | 57/57 device_hash 同值；pdd_id 唯一 `imjn1yym` | `risk_common.anti_tokens()` |
| 注册 payload uuid | `0C3C3726-7974-4611-8A25-A8702C447E4A`（36 字符，两次抓包 transcript 一致） | `transcript_20261021_171507/165530.json` 的 `app_device/record` body |

> 注意：样本只有**一台设备/一个安装**（uuid 唯一），因此「不同 pdd_id 的 token」交叉验证不适用；
> 阳性证据是 8B 精确命中（误配概率 2^-64），阴性证据见 §4 区分性。

---

## 2. 静态证据：8B 字段的生产链（实测静态，强）

RVA 基准 `__TEXT vmaddr 0x100000000`；反汇编工件见 `artifacts/algo_devicehash/disasm_*.txt`。

### 2.1 shortData 内 device 字段块（`-[TMRiskManagement shortDataWithParams:cost:]` RVA `0x1a2972c`）

```text
0x101a2981c  x2 = CFSTR "device_id" ; [params objectForKeyedSubscript:]
0x101a29834  x25 = dict["device_id"]
0x101a29838  x8  = CFSTR ""                       ; 空值兜底（csel）
0x101a29840  (device_id ?: @"") → retain
0x101a29848  x0 = classref TMKeychainHelper
0x101a29850  x3 = CFSTR "__TM_SECURITY_DEVICE__"
0x101a29858  x2 = device_id 字符串
0x101a2985c  bl +[TMKeychainHelper checkDeviceId:keyPrefix:]     ← 见 §2.3
0x101a29874  cbz x25 → skip
0x101a29878  bl length ; cmp x0,#0x24 ; b.ne skip                ← **仅 36 字符才 hash**
0x101a29888  bl objc_msgSend:hash                                 ← 见 §3
0x101a2988c  w8 = w28|0x10（flags 的 device_id 位）
0x101a29890  bl 0x1023a2ef4 → 0x1a2b69c：str x0,[sp,#8]; dataWithBytes:&value length:8 → appendData
```

写入点 `0x1a2b69c` 展开（8B append，实测静态）：`str x0,[sp,#8]` → `x2=sp+8`（helper 0x1023073f8）
→ `w3=8` → `[NSData dataWithBytes:x2 length:8]` → `appendData:`。**即把 hash 返回值的完整 64-bit
按小端内存布局写入 8B**。

### 2.2 device_id 来源：`+[PDDDeviceUtil deviceID]` RVA `0x41ff4`

```text
+[PDDDeviceUtil deviceID] 0x41ff4 = [[AMDevice sharedInstance] deviceID]  ; AMDevice
-[AMDevice deviceID]      0x1b620 = +[AMDevice deviceID]（类方法；实例方法与 AMDeviceInfo deviceId 同源）
+[AMDevice deviceID]      0x1b630 : dispatch_once →
    block 0x10001b684:
      [AMStorage sharedStorage] getSecureThisDeviceOnly:CFSTR "__DEVICE_ID__"
      if (nil || value == "00000000-0000-0000-0000-000000000000") → 清空
      if (nil):
          if AMDevice.enableCutIdfa → ... else ASIdentifierManager.isAdvertisingTrackingEnabled
          if (ASIdentifierManager 可用 && 允许): advertisingIdentifier.UUIDString
              → 正则 CFSTR "[^0-]" 校验，不通过则清空
          if (still nil): [NSUUID UUID].UUIDString            ← 纯本地随机 UUID
          [AMStorage sharedStorage] setSecureThisDeviceOnly:@"__DEVICE_ID__" value:<uuid>
      return uuid
```

要点：该 uuid 是**客户端生成并本地持久化**的值（`__DEVICE_ID__`，AMStorage secure-this-device-only；
缺失时优先 IDFA 文本，否则 `NSUUID` 随机），既非服务端下发，也非 Keychain 里不可导出的密钥材料。
它随注册请求上报：`app_device/record` body 的 `user_trace_vo.ext.uuid`（既有静态深挖结论：注册 payload
`uuid` = `-[AMDevice deviceID]`；`vender_id` = IDFV 是另一个字段）。

### 2.3 checkDeviceId 只做「非空原样返回 + keychain 兜底」（`+[TMKeychainHelper checkDeviceId:keyPrefix:]` RVA `0x1a26108`）

```text
x19 = retain(deviceId)
x20 = retain(keyPrefix)
if (x19 != nil && [x19 length] != 0) return x19;       ← **原样返回输入**（本样本路径，强）
else:
    log metric "anti_token_no_device_id"
    → +[TMKeychainHelper enGeDRUD:keyPrefix:]（0x1a260fc → impl 0x1a26200）读 keychain 兜底
```

因此在正常安装上 **hash 输入 = `[PDDDeviceUtil deviceID]` 的 36 字符 UUID 原样**。
（短数据块还要求长度恰为 0x24=36；UUIDString 天然 36 字符，含大写与横线。）

---

## 3. 算法：CoreFoundation 64-bit 字符串 hash

### 3.1 公式（与 Apple `CFString_Hash.c` 的经典算法同式，但按 64-bit 运算）

```text
result = len(s)
for 每 4 个字符（c0..c3）:
    result = result*67503105 + c0*16974593 + c1*66049 + c2*257 + c3
余下不足 4 个:
    result = result*257 + c
result = result + (result << (len & 31))          # 64-bit wrap
device_hash = result.to_bytes(8, "little")
```

- 经典 Apple 源（32-bit `UInt32` 口径）见 CFString_Hash.c：
  `hash(-1)=length; hash(n)=hash(n-1)*257 + unichar(n); Hash = hash(len-1)*((len&31)+1)`
  （[CoreFoundation CFString_Hash.c 镜像](https://github.com/DmitrySkiba/itoa-cleancf/blob/9e20484344430008a8b1a0e7c0f29aa06eac3d1e/src/CoreFoundation/CFString/CFString_Hash.c)）。
- **抓包设备（iPhone9,4 / iOS 15.8.8）实测是 64-bit 口径**（`CFHashCode` = unsigned long；不按 32-bit 截断）：
  同一个 uuid 的 32-bit 截断 hash = `0x5c984d48`，若按 32-bit 写出 8B 应为
  `48 4d 98 5c 00 00 00 00`；**观测为 `48 4d 98 5c 76 32 ae bf`（upper32=0xbfae3276≠0）**
  → 必须是 64-bit 结果 `0xbfae32765c984d48`。

### 3.2 样本计算

```text
uuid = "0C3C3726-7974-4611-8A25-A8702C447E4A"     (len=36, shift=36&31=4)
cfstring_hash64(uuid) = 0xbfae32765c984d48
device_hash = 0xbfae32765c984d48 .to_bytes(8,"little") = 48 4d 98 5c 76 32 ae bf   ✔ 与 wire 解密值一致
```

实现：`projects/pdd/tools/proto_client/device_hash.py`
（`cfstring_hash64` / `device_hash(uuid)` / `compute(profile_inputs)` / `--selftest`）。

---

## 4. 验证（纯离线，35/35 + 57/57）

工具：`projects/pdd/scripts/verify_device_hash.py`（报告 `artifacts/algo_devicehash/verify_device_hash_report.json`）。

| 层 | 检查 | 结果 |
|---|---|---|
| L0 | uuid 36 字符；从注册 payload 自动解析 | `0C3C3726-…`，transcript `171507` 与 `165530` 一致 |
| L1 | `CFStringHash64(uuid)` 8B 小端 == 纯算 | `484d985c7632aebf` |
| L2 | **35/35 wire token** 解密 device_hash == 纯算 | 35/35 |
| L2 | flows 历史 token（去重） | **57/57** |
| L2 | wire 侧 device_hash 唯一（安装级） | 唯一 |
| L2 | **纯算全链复现 wire[0]**：uuid→hash→34B→AES→token | 与真机 token 逐字符相等 |
| L3 | 区分性：IDFV / install_token / pdd_id 计算值 ≠ 观测 | 全部不命中（idfv=`31016463816c2465`、install=`30fc7c20602a687e`…） |
| L3 | 32-bit 口径预测 ≠ 观测（证明 64-bit） | 32bit_pred=`484d985c00000000` ≠ 观测 |
| 静态 | hash 输入 = 36 字符才进分支（`cmp length,#0x24`） | 与 UUIDString 长度链一致 |

复跑：

```powershell
Set-Location E:\PythonCodeObject1\ios_reverser_opus
.\.venv\Scripts\python.exe projects\pdd\tools\proto_client\device_hash.py --selftest        # PASS
.\.venv\Scripts\python.exe projects\pdd\scripts\verify_device_hash.py                       # PASS
```

> 交叉验证边界：样本仅一台设备（uuid 唯一），无法做「不同 pdd_id 的安装」阳性交叉验证。
> 若后续有第二台设备/第二个安装的 token，直接 `verify_device_hash.py --uuid <该安装注册 uuid>`
> 即可复用同一公式再次验证（无需改代码）。

---

## 5. 纯协议获取路径（为什么是 ① 而不是 ②）

| 项 | 说明 |
|---|---|
| uuid 的生产者 | **客户端**：`+[AMDevice deviceID]` 首次运行时生成（IDFA 文本或 `NSUUID` 随机），存 `__DEVICE_ID__`（AMStorage secure-this-device-only） |
| 是否服务端下发 | **否**（服务端只在注册回包里记录；没有证据表明它下发 uuid） |
| 是否 Keychain 不可导出密钥 | **否**（是普通字符串标识，本地持久化；不是密钥/凭证） |
| 是否随协议上报 | **是**：`POST /api/galen/app_device/record` body `user_trace_vo.ext.uuid`（同一安装被抓包观测 2 次一致） |
| 纯协议客户端怎么拿 | 自选一个规范 UUID（大写、含横线、36 字符），持久化，注册时作为 `uuid` 上报，并在 anti-token 的 `device_hash` 用同一值计算 —— 全程离线，无需读设备环境 |
| 一致性要求 | `device_hash` 必须与**同请求/同身份**上报的 `uuid` 一致（同一请求里 device record 与 anti-token 都基于该 uuid）；改 uuid 需同步重算 device_hash |

封装层集成（示例）：

```python
from tools.proto_client.device_hash import compute as device_hash_bytes
from tools.proto_client.risk_antitoken import make_anti_token
uuid = "0C3C3726-7974-4611-8A25-A8702C447E4A"     # 你注册/使用的 device uuid
token = make_anti_token(pdd_id="imjn1yym", server_time_ms=..., random_number=...,
                        device_hash=device_hash_bytes(uuid))
```

（`risk_antitoken.make_anti_token` 已加可选 `uuid=` 参数，传 uuid 时内部调用本模块计算，见 §7。）

---

## 6. 未验证 / 边界（诚实标注）

1. **单安装样本**：阳性对只有 1 个 install（35 + 57 token 同 uuid）。公式的 8B 精确命中很强，但严格意义上
   「第二个安装的独立阳性对」未做；服务端是否会校验 uuid 与注册记录/风控历史的一致性**未测**。
2. **IDFA 分支**：若某安装的 `__DEVICE_ID__` 来自 IDFA（ATT 允许时），uuid 形态仍是 36 字符 UUIDString，
   公式不变；纯协议客户端自选 UUID 时不需要模拟 IDFA。
3. **大小写/格式敏感**：hash 输入是 **大写 UUIDString（含横线）**；小写或去横线会得到不同 hash
   （实测 `0xefc7c9a8…` / `0xeda53c45…`），纯协议必须用与上报 uuid 完全一致的字符串。
4. **长度=36 门**：静态 `cmp length,#0x24`，非 36 字符不会进入 hash 分支（flags 0x10 位也不置）；
   自选 uuid 必须保持 36 字符标准形态。
5. **checkDeviceId 的 keychain 兜底分支**（device_id 为空时用 `__TM_SECURITY_DEVICE__` 的 keychain 值）
   未观测到；正常安装不走该分支。
6. 只针对 build `202610181455`；换版本须重核 §2 的 RVA/CFString 与 §3 算法（CF hash 算法跨版本稳定，
   但 32/64 位口径随 OS 可能变化——抓包设备 iOS 15.8.8 实测 64-bit；换设备/OS 需重新确认）。

---

## 7. 交付与复现

| 路径 | 内容 |
|---|---|
| `tools/proto_client/device_hash.py` | 纯算实现：`cfstring_hash64` / `device_hash(uuid)` / `compute(profile_inputs)` / `--selftest` |
| `scripts/verify_device_hash.py` | L0–L3 校验器（wire 35 + flows 57 + 区分性 + 纯算全链复现 wire[0]） |
| `artifacts/algo_devicehash/probe_devicehash_static.py` | 静态探针（反汇编/方法表/xref） |
| `artifacts/algo_devicehash/disasm_*.txt` | `PDDDeviceUtil deviceID` / `AMDevice deviceID` 生产块 / `checkDeviceId` / 8B 写入点 反汇编 |
| `artifacts/algo_devicehash/probe_devicehash.json` | 方法表、字符串 xref、selector 调用点 |
| `artifacts/algo_devicehash/verify_device_hash_report.json` | 最近一次验证报告（PASS） |
| `docs/ALGO_ANTITOKEN.md` §8.1 | 状态更新：② 未解 → ① 纯算（指针到本文件） |

```powershell
Set-Location E:\PythonCodeObject1\ios_reverser_opus
.\.venv\Scripts\python.exe projects\pdd\artifacts\algo_devicehash\probe_devicehash_static.py
.\.venv\Scripts\python.exe projects\pdd\tools\proto_client\device_hash.py --selftest
.\.venv\Scripts\python.exe projects\pdd\scripts\verify_device_hash.py
```
