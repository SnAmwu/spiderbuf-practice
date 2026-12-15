# Gorgon ascii52 上游追踪

日期: 2026-07-15  
产物: `artifacts/gorgon_ascii52_up_*.json` · `artifacts/gorgon_hex_leaf_*.json` · `artifacts/gorgon_oracle_verify_*.json` · `artifacts/e2e_home_success.json`  
脚本: `scripts/sign_gorgon_ascii52_up.py` · `scripts/sign_gorgon_hex_leaf.py` · `scripts/sign_ios.py` · `scripts/verify_gorgon_oracle_e2e.py`  
钩子: `hooks/sign_gorgon_ascii52_up.js` · `hooks/sign_gorgon_hex_leaf.js`  
约束: **无 Stalker.transform**

## 1. 结论（最终）

| 项 | 结果 |
|---|---|
| `0xeaaaaf4` | **不是** hex 写出点；是 `str_lenptr` 拷贝后的 `strb NUL` |
| ascii52 来源 | 已存在的 52 字符缓冲 → `tramp_lenptr@0xeaaab0c` / `str_cstr` |
| **bin26** | ✅ 在 bytes→hex 叶抓到，**≡** 返回的 `X-Gorgon` |
| hex 叶 | `0xeadf364`（薄封）→ `0xeae0810`（nibble LUT → ascii） |
| bin26 组装 | `0xea4aa3c`（OLLVM 计算跳转入口；`blr x9` @ `0xea4b520` 的目标） |
| **PT20** | ✅ `MD5(query)[0:4] \|\| 00×8 \|\| 01060904 \|\| BE(khronos)` |
| **ct20** | ✅ classic XG：`hex_CE0` → BA8 → initial → calculate（nibble/RBIT） |
| `sign_ios.x_gorgon` | ✅ 已写入；artifact 4/4 + oracle_pairs 4/4 + 真机 3/3 |
| 首页 e2e | ✅ `artifacts/e2e_home_success.json`（HTTP 200 / `status:0`） |
| IDA MCP `:13338` | 仍不可用（未阻塞：Capstone + 公开 XG 族对上） |

## 2. 调用链（返回头 Gorgon）

```
getFeatureHash @ ea7c914
  → native_sign @ ea81374
       → (CFF) … @ ea81524 blr vtable
            → … @ ea5b2ac / ea5a2bc / eac1670
                 → @ ea4b520  blr x9  ──►  builder 0xea4aa3c
                      入: x0=PT20 对象, w1=pad(0x0108→bytes 08 01), x8=out
                      出: bin26 = 84 04 || CE0[7]|CE0[3] || CE0[1]|CE0[6] || ct20
                 → @ ea4b530  bl  0xeadf364 → 0xeae0810   bytes→hex
                 → @ ea4b540  bl  0xeaaab0c   ascii52 拷进字符串对象
```

builder 内关键块（去垃圾跳后）：

- `0xea4ae14`：写 magic/`hex_CE0` 常量槽（返回 `0x1e475005`）
- `0xea4ab94`…`0xea4ac20`：填 256 S-box + KSA（`addr_BA8`）
- `0xea4ad00`：PRGA-like XOR（`initial`）
- `0xea4ad50`：nibble swap + XOR next + `rbit` + `^0x14`（`calculate`）

## 3. 形态（钉死）

```
x-gorgon = hex(bin26)
bin26[0:2]  = 84 04
bin26[2:4]  = CE0[7] || CE0[3]     （客户端 nonce）
bin26[4:6]  = CE0[1] || CE0[6]     （pad；builder w1=0x0108 → 08 01）
bin26[6:26] = ct20 = XG(PT20, hex_CE0)
```

### 3.1 PT20

```
PT20 = MD5(query)[0:4] || 00*8 || 01 06 09 04 || BE_u32(khronos)
```

（无 stub4；版本常量 ≠ 安卓 `00010a04` / 部分公开实现的 `01010204`。）

### 3.2 hex_CE0

```
CE0 = [0x05, pad_lo, 0x50, nonce_lo, 0x47, 0x1e, pad_hi, nonce_hi]
```

与 builder 叶返回值 `0x1e475005` 及公开 8404 XG 族一致。  
变换：**不是**安卓 R115 `4A0016…` RC4 密钥；是 BA8/initial/calculate。

## 4. 对拍

| 集 | 结果 |
|---|---|
| `gorgon_hex_leaf_*.json` | 4/4 |
| `oracle_pairs_20260715_151426`（空/altq/home） | 4/4 |
| 真机 `gorgon_oracle_verify_20260715_163136.json` | 3/3 |

## 5. e2e

### 5.1 全离线（推荐）

单次 GET `/motor/brand_go/v8/brand/`：

- 仅短头 + `sign_ios.gorgon_pure`（**无** Medusa/Helios、**无**设备）
- → HTTP 200 / `status:0` → `artifacts/e2e_home_omit_medusa_success.json`

```powershell
.\.venv\Scripts\python.exe projects\dongchedi\scripts\e2e_home_omit_medusa.py
```

### 5.2 对照（长令牌 oracle）

- Gorgon：离线 `gorgon_pure`
- Medusa/Helios：同次 `getFeatureHash` 透传（算法未纯算；首页可缺省）
- → `artifacts/e2e_home_success.json`

## 6. 未做 / 残留

- Medusa / Helios **算法**纯算（首页已不需要；其它接口强制与否未验）
- IDA Hex-Rays（`:13338` 仍拒连）
- pad `0000` vs `0801` 的 URL→w1 预测（可默认 `0000`）
