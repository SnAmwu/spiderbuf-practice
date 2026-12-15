# IUNI duId 协议闭合（2026-11-05）

## 一句话

`duId` = IUNI `/i/mdna/report` 返回的 `rid`。**请求/响应加解密、参数、新设备 body 生成全部纯算打通**，不依赖真机。

---

## 1. 协议规格

```
POST https://global-iuni.checktrustworthiness.com/i/mdna/report
     ?v=1.0&p=<P>&r=<R>&n=1&l=200&h=<H>
Content-Type: application/x-www-form-urlencoded
sdkVer: 4.0.6
appname: com.danlan.xiaolan
```

| 参数 | 公式 | 值 |
|---|---|---|
| `P` | `MD5("com.danlan.xiaolan.dafqw4k1.4.0.6")` | `d6df9aeba39aad4c29053f93962245b6` |
| `H` | `MD5("0.psgS79lU")` | `5af0472a133986b3acd15621f31aa920` |
| `R` | 随机 32 hex | 服务端不校验（纯 nonce） |
| `n` / `l` | 常量 | `1` / `200` |

**body**：`JSON(67 字段) → zlib.compress → PKCS7 → AES-128-ECB(key="6E48A7D2"+8×0x00)` → 1168~1200B

**响应**：`208B → AES-128-ECB(同一 key) → unpad → 196B JSON`（无 zlib）

```json
{"err":"0","rid":"<duId>","cdd":"<同 rid>","dlab":"Vbpvj/npm6JR0X8rYijenw==",
 "isem":"1","denv":"0","mts":"604800"}
```

**注意**：`619242F5` 是 idcc/idaa 旧通道的 key；mdna 请求/响应统一用 `6E48A7D2`。

---

## 2. 67 字段的两类结构（两次抓包 diff 得出）

| 类别 | 数量 | 说明 |
|---|---|---|
| **跨请求不变** | 48 | 常量（版本/包名/语言）+ 设备态（Zy4/ny4/磁盘） |
| **每次变** | 19 | 时间戳、浮点统计、**混淆串** |

### 混淆串定性（关键）

`FU2` / `IA8` / `gy8` / `XE3` / `uD1` / `GI7` / `hr1` / `lH8` / `zk4` / `tf8.js2`：

- **长度固定**：9 / 111 / 36 / 9+12 / 39 / 24 / 25 / 36+13+13+12 / 20 / 35
- **内容每次全变**（两次抓包无一位相同）
- **字符集 57 个**（受限字母表，非全可打印）
- **服务端不校验语义**：随机化后 rid 不变、err=0

→ 它们是**每请求的随机噪声**，新设备只需生成等长随机串。

---

## 3. 新设备生成器

`scripts/iuni_new_device.py`：

```
模板 = 真机 body（48 字段保留）
替换：
  Zy4  新 UUIDv4           ny4  新机型板号（D22AP/N104AP/D63AP）
  EX5  <rand>-<rand>-<rand>-<R>
  时间戳类（th1/tJ3/fr8/YM1/TV5/VR1/Ej1/TX9/ff3/hs9）按当前时间重算
  浮点统计（Be8/fJ7/Dg2）随机（注意：必须是字符串形式的浮点）
  整数统计（bk6/at9）随机
  混淆串 等长随机（字符集 57）
  tf8.sj2s 随机 7 hex
→ body_encrypt → POST → 解出 rid
```

**字段类型陷阱**：`fr8`/`Be8`/`YM1`/`fJ7`/`Dg2`/`Ej1` 在模板里是**字符串**（浮点的文本形式），改成 float 会 400。

---

## 4. 验收证据

| 项 | 结果 |
|---|---|
| 原样重放对照 | `rid = D2ki6WVt87KXF6oi5Cpq1rBGmL0Kpeq04uZOmSL0/UTnI21a`，与真机**逐字符一致** |
| 稳定性 | 同一 body 连发 3 次，rid 完全相同 |
| 新设备 #1 | `D2X7E1J7/T3IjBmd0+eXna6lTtCCk/wD+FZOmSL0/UTnI250`（err=0） |
| 新设备 #2 | `D2lqLwjsp4BA1+fjD9SdlYca4g/IqU5d54ZOmSL0/UTnI219`（err=0） |
| 位置关系 | 只改 Zy4 / ny4 / EX5 / 6 个混淆串 → rid 不变；改 31 字段组 → rid 变 |

---

## 5. 复现

```bash
.venv/Scripts/python.exe -I projects/blued/scripts/iuni_client.py --dry       # 加解密自检
.venv/Scripts/python.exe -I projects/blued/scripts/iuni_probe.py --what none --send   # 对照
.venv/Scripts/python.exe -I projects/blued/scripts/iuni_new_device.py --model iPhone10,2 --send
.venv/Scripts/python.exe -I projects/blued/scripts/iuni_bisect.py             # 种子字段二分
```

产物：`artifacts/iuni_mdna_plain.json`（真机模板）、`iuni_mdna_plain2.json`（第二次）、
`iuni_new_device_body.json`、`iuni_new_device_result.json`

---

## 6. 剩余

- 67 字段的**语义词典**未做（当前靠模板 + 随机，够用但不优雅）
- 新 rid 是否被 **Blued 注册服务端**认可，需真实号码验证（duId 只保证 IUNI 侧有效）
