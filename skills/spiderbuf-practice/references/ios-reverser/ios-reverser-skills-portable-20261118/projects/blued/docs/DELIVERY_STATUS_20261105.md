# Blued 纯协议纯算客户端 — 交付状态（2026-11-05）

> 只写当前有证据支撑的状态。**已验证** = 有本机可复跑的判官；**推测** = 只有静态推理，未对拍。

## 一、交付门

```
python -I projects/blued/scripts/selfcheck.py
== 汇总: 7/7 PASS ==
交付门通过
```

| # | 检查 | 判官类型 | 说明 |
|---|---|---|---|
| 1 | BCEncode 纯算 | **NIST 向量 + 前缀同构** | AES-256-GCM 对 McGrew-Viega case13/14；客户端公钥 base64(PEM) 前缀与真机一致 |
| 2 | duId 加解密 | 回环 + 固定 P/H | `P=MD5(bundle)`、`H=MD5("0.psgS79lU")` |
| 3 | IUNI 客户端 | 回环 | 1200B body 加解密一致 |
| 4 | Bangcle A1 | **真实抓包逐字节对拍** | 3/3 样本 CBC + `ac7d` 魔数 |
| 5 | device_id 解封 | 真实响应 | `check=1` 解出 `device_id` |
| 6 | device_token | 形态 | 前缀 `rH` |
| 7 | duId 画像结构 | 结构级 | 67 字段 / 身份随机 / 混淆串轮换 / 加密回环 |

## 二、字段谱系（已闭合部分）

| 字段 | 来源 | 算法 | 生命周期 | 验证 |
|---|---|---|---|---|
| `dev_id` | 本地生成 | `MD5(uuid‖key) ‖ MD5(m1‖key)`，`key=base64d("hTFBGbJ1w2kD9W3S9a6QAA==")` | 设备级持久化（`artifacts/auth_device_state.json`） | ✅ 服务端 200 |
| auth 请求体 | 本地 | Bangcle 白盒 SK `0acc7b0a…` + `ac7d` 信封 → `{"_":"rH…"}` | 单次 | ✅ 200 |
| auth 响应 | 服务端 | SK `9120739097ac…` 解 | 单次 | ✅ 解出 token/uid |
| `/passport/device` | 本地 | Bangcle SK_REQ | 单次 | ✅ 200 + device_id |
| `duId` | **服务端下发**（IUNI） | AES-128-ECB(`6E48A7D2`+8×00)，body=zlib+PKCS7 | 长期稳定 | ✅ 3 次不同且稳定 |
| `smid`/`boxid` | 本地（box） | 见 §四 | 设备级 | ⚠️ 结构已知，bb 内核未解 |
| BCEncode `client_pk` | 本地 | secp256k1 临时对 → base64(PEM SPKI) | 会话级 | ✅ 与真机形态一致 |
| BCEncode `3w` | 本地 | `base64(iv12‖AES-256-GCM(hex(ECDH_X))‖tag16)` | 单次 | ⚠️ 实现完备，缺服务端公钥值 |
| `accessToken` | 服务端下发 | 服务端签发 | 待定 | ❌ 401 未解 |

## 三、BCEncode（A 线）

**已闭合（静态 + 运行时双重取证）**

- 曲线 secp256k1（NID 714），公钥 65B 未压缩 —— `0x10161a3d8` `mov w1,#0x2ca` / `mov w2,#0x41`
- 对称 **AES-256-GCM**，IV 12B —— `0x10161a74c` `EVP_CIPHER_CTX_ctrl(ctx,9,12,NULL)`
- 信封 `iv12‖ct‖tag16`（总长 `ct+0x1c`）—— `0x10161a950`
- key = hex(ECDH_X) 直接用，无 KDF —— `0x10161a8b4` `strlen>>1` + `%2hhx`
- 服务端公钥**由响应头 `x-bcencode-server-public-key` 下发**（唯一引用 `0x10173d418`，前置 `cmp w28,#0xc8`）
- 运行时：`client_public_key` = base64(PEM SPKI)（实测）；`sharedSecret` 启动时为 **nil**

**未闭合**：服务端公钥的**具体值**。它只在已认证业务成功的响应里下发
（`/passport/device` 200 无、`/passport/name` 400 无、`/passport/noauth/reg-pre` 400 无）。

## 四、数美 box（C 线）

**已完成**

- 模拟器从"跑不动"修到"跑得对且快"：累计 6 处缺陷
  （位宽标志 / `and` / `eor`·`orr` / `[sp]` 访存 / **`vm_to_off` 把假栈映射进 `__PAGEZERO`** / 指令缓存提速 300×）
- 真入口 = **`0x104ba408c`**（`0x104ba4098` 是中段地址）
- 字符串区解密结果与 `box_strings.py` 静态解串**逐字节一致** → 路径可信
- 属四兄弟函数之一，表在 `0x1084130a0`（`0x104ba2cd4` / `0x104ba2e8c` / `0x104ba3064` / `0x104ba408c`）

**未闭合**：函数按输入循环，零输入不终止；需一组真实入参。

## 五、明确未闭合（不装）

| 项 | 卡点 | 需要的动作 |
|---|---|---|
| BCEncode 服务端公钥 | 只在认证响应下发 | 一次登录，或走到注册资料页 |
| `3w` 逐字节对拍 | 同上 | 同上 |
| box `bb` 内核 | 缺入参 | 一次真实 box 生成（首装/清缓存） |
| deviceprofile `data` | 依赖 box 内核 | 同上 |
| 401 鉴权契约 | 路径是配置键，宿主在配置响应里 | 一条真实业务请求头 |

**这五项共用同一个前置：一次真机交互。**

## 六、就绪的取证工具

```bash
cd projects/blued/scripts
../../.venv/Scripts/python.exe -I frida_run.py --name Blued \
    --js ../hooks/full_capture.js --secs 570 --out ../artifacts/full_capture.json
```

9 个 hook 已验证可挂载，覆盖 A / 401 / C 三线。
