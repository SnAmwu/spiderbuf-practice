# R404：X-Argus 基于 device_info 纯算 —— 在线验收 PASS（2026-10-20）

## 一、结论（先看这里）

**X-Argus 已做到"给 device_info + url/params + khronos 直接算"，并且服务端验收通过。**

- 纯算 token 请求 `/aweme/v1/user/follower/list/`（api22，真 cookie）：
  - **HTTP 200，91397 字节，status_code=0，total=12** —— 与设备 oracle token 完全相同；
- 负对照（同 URL、纯 G/K/L、**不带 X-Argus**）：**HTTP 200，0 字节**（被拒）
  ⇒ 服务端确实校验 X-Argus，上一条不是"没校验碰巧过"。
- 纯算请求里 X-Gorgon / X-Ladon / X-Khronos 也都是纯算值，一并被接受。

产物：
- 实现：`scripts/tk_argus_deviceinfo_pure.py`（`build_frame` / `build_token` / `selftest`）
- e2e：`scripts/tk_argus_deviceinfo_e2e.py`（设备 control + 纯算对拍）
- 负对照：`scripts/tk_argus_negative_probe.py`
- 证据：`artifacts/deviceinfo_e2e_20261020_141758.json`、`artifacts/argus_negative_api22_20261020_141811.json`
- 采样：`artifacts/laneb_verify_raw.json`（tok1/tok2，同一设备两次签）

## 二、帧级标定：182B lane-B(L7) 帧 100% 可重构

`selftest` 对两条真机 token 反推帧：**48/48 字段逐字节一致**（含长度 182）。

| 字段 | 值/来源 | 说明 |
|---|---|---|
| f1 | 1077940818 | 常量 |
| f2 | 2 | 常量 |
| f3 | 随机 u32（5B varint，高位 0x10000000） | 服务端不校验（见下） |
| f4 | query 的 aid（'1233'） | 来自参数 |
| f6 | '466012054' | 设备 lc_id 常量 |
| f7 | '43.8.0' | App 版本 |
| f8 | 'v05.02.03-ov-iOS' | SDK 版本常量 |
| f9 | 168035906 | 常量 |
| f10 | 00 80 00 00 00 00 00 00 | 8B 常量 |
| f11 | 1 | 常量 |
| f12/f17 | **2 × khronos** | varint |
| f13 | len6 + `SM3(b'\x00'*16)[:6]` = 106e34a2b8c7 | 常量 |
| f14 | len6 + **SM3(query)[:6]** | 随 URL query 逐签变（本样本 24e2e1d410d9 已逐字节验证） |
| f15 | 子消息：counter, 2, 44, 常量 | counter 实测 +2/签 |
| f20 | 'none' | 常量 |
| f21 | 846 | 常量 |
| f23 | 子消息：机型码('D22AP'), 机型数(126488), 'App Store', 常量 | 机型相关 |
| f25 | 2 | 常量 |
| f28 | 1206 | 常量 |
| f29 | 4 | 常量 |
| f30 | 8 | 常量 |
| f31 | 随机 u32（5B varint） | 服务端不校验 |
| f33 | 4 | 常量 |

token 装配（L7）：
- `r3 = 0x0d || rand3_le(4) || r3tail(4)`，**r3tail 实测常量 `01 10 19 18`**（两条签一致）；
- `Y = wvar(rand2)(2) || rand(6) || 0x07`；
- `s2 = emit_s2(B2, tloop(reverse(fill(frame, rand2))), TC, 190)`；
- `payload = r3 || s2 || X || Y`（208B）；`token = b64(head2 || AES-CBC(K,IV,payload))` → 280 chars。
- 自检：用合成帧 + 随机 rand2/rand3/Y 生成 token，`recover()` 反推帧与合成帧**完全一致**；与真机帧相比**只有 f3/f31 两个随机字段不同**。

## 三、关键服务端行为（本轮实证）

1. **f3/f31 可任意**：纯算用随机 f3/f31，服务端接受；
2. **counter 可任意**：纯算用 972 固定值（设备当前 counter 已不是 972），服务端接受
   ⇒ f15 counter 不参与服务端校验（至少在 follower/list 上）；
3. **r3tail 常量可用**：`01101918` 两条真签一致，纯算沿用被接受；
4. **X-Argus 必需**：去掉后 200/0 字节；
5. 设备身份只通过 f4(aid)/f14(SM3(query))/f12,f17(khronos)/f23(机型) 等可重构字段进入 ⇒ **不需要任何会话材料**。

## 四、仍待收口

1. **机型映射表**：`f23.f1` 机型码 + `f23.f2` 机型数。当前已知 `D22AP↔126488`（iPhone X）、`D111AP↔69648`（iPhone 7）；
   目标 device_info 里的 iPhone13,2 / iPhone12,8 等需要补表（可从需求样本 token 反推帧得到，若同版本可 recover）；
2. **其它族**：长族（445B 帧/482B token，含 f5/f16/f24 会话块）尚未纳入；当前主用 L7 族；
3. **Ladon/Gorgon 必要性负对照**：本轮只做了 Argus 负对照；建议用设备 oracle 的 Argus + 垃圾 Ladon/Gorgon 各一发确认（受请求预算约束，下一轮做）；
4. 把 `build_token` 接进交付 SDK（`delivery/tiktok_client_B_20261019`），并把 `device_info.json` 作为唯一身份输入。

## 五、复现命令

```powershell
# 帧级自检（离线，对拍真机帧）
.\.venv\Scripts\python.exe projects\tiktok\scripts\tk_argus_deviceinfo_pure.py selftest

# 在线验收（设备 online 时；control=设备 oracle，pure=device_info 纯算）
$env:IOS_DEVICE_UDID="CHANGE_ME_REQUIRED"
$env:FRIDA_REMOTE="127.0.0.1:27045"
.\.venv\Scripts\python.exe projects\tiktok\scripts\tk_argus_deviceinfo_e2e.py
```

---

# R405 增补（2026-10-20 14:2x，目标轮 1）

## 1. 四头全部通过服务端校验（负对照闭环）

在同一 follower/list 请求上，**单头替换**负对照：

| 请求 | 结果 | 判读 |
|---|---|---|
| 纯四头（device_info 纯算 Argus + 纯 G/K/L） | 200 / 91397B / total=12 | 四头纯算值被接受 |
| 纯 Argus，**垃圾 X-Ladon** | 200 / **0B** | Ladon 必需且被校验 |
| 纯 Argus，**垃圾 X-Gorgon** | 200 / **0B** | Gorgon 必需且被校验 |
| 纯 G/K/L，**去掉 X-Argus** | 200 / **0B** | Argus 必需且被校验 |
| 纯四头再发（同日稍后） | 200 / 91397B / total=12 | 可复现 |

证据：`artifacts/gl_probe_ladon_20261020_142336.json`、`gl_probe_gorgon_20261020_142402.json`、
`gl_probe_valid_20261020_142429.json`、`deviceinfo_e2e_20261020_141758.json`、
`argus_negative_api22_20261020_141811.json`。

## 2. 跨 device_info 验收（需求设备 iPhone13,2）

把 query 的 `device_id/iid/device_type/os_version/screen_width/区域` 全部替换为需求 device_info
（`device_id=7686833316310500878`、`iid=7686835252290914055`、`iPhone13,2`、`26.5.2`）：

- 纯四头 **PASS**：200 / 91397B / total=12（`artifacts/r3tail_probe_20261020_142308.json`）
- 同一请求换用需求样本的 r3tail（`01e51618`）也 **PASS**（`r3tail_probe_20261020_142052.json`）

## 3. 修正：r3tail 不是设备绑定；之前 FAIL 是"连续两请求"软限

- `crosscheck`/`isolate_argus` 的 0B 失败发生在 **control 之后紧接着同一 URL 的第二发**；
- 单独发（不前置 control）纯 token，无论 r3tail 用我们设备的 `01101918` 还是需求设备的 `01e51618`，均 **PASS**；
- 结论：**r3tail 是会话/随机常量（同会话内固定，如 `01xxxx18` 形态），服务端不校验其与 device_id 的绑定**；
- 运维注意：**同一 URL 连续两发会触发软限 0B**，验收必须单发/留间隔。

## 4. 其它

- feed 端点单发返回 `HTTP 429 ratelimit triggered`（端点级限流，非签名问题），已停止线量；
- `tk_argus_deviceinfo_pure.py` 已加 **body 支持**：`f13 = 0x06 || SM3(body)[:6]`（空 body 用 16×0x00，与样本一致）；GET 场景已在线验收，POST body 场景待离线样本/低风险端点补验；
- 现成纯算客户端：`scripts/tk_pure_four_headers.py`（`--target follower|feed` 或 `--url`，输入 device_info JSON，输出四头）。

## 5. 交付包集成（2026-10-20 目标轮 1）

`delivery/tiktok_client_B_20261019` 已加入 device_info 纯算模式：

- `scripts/tk_argus_deviceinfo_pure.py`（自包含，selftest 内置真机帧样本，24/24 字段对拍）；
- `examples/sign_headers_deviceinfo.py`（只需 `--device-info` + `--url`，可 `--send`）；
- `samples/device_info_iphone_x.json`、`samples/device_info_iphone13_2.json`；
- `verify_all.py` 新增第 7 步，**交付验收 7/7 PASS**；
- 包内文档 `docs/DEVICEINFO_PURE.md`、README 已更新；`checksums.sha256` 已重算（44 文件）。


## 6. held-out 逐字节验证（目标轮 2，需求方样本）

用需求方给的 2 条**未参与拟合**样本复现：

| 样本 | 头 | 复现方式 | 结果 |
|---|---|---|---|
| GET follower/list（iPhone12,8 / iOS26.6.2，kh=1789728555） | X-Gorgon | 反解 nonce/pad，VER4=21090304 | **逐字节 MATCH** |
| POST commit/follow + body 86B（iPhone12,8 / iOS26.6.1，kh=1791190352） | X-Gorgon | 同上，body 分支 | **逐字节 MATCH** |
| 两条样本 | X-Ladon | 解析 b64(LE(r4)‖h32)，用内嵌 r4 复算 h32 | **2/2 MATCH** |
| 两条样本 | X-Khronos | 直接对照（1789728555 / 1791190352） | 一致 |

脚本：`scripts/tk_requirement_heldout.py`（输出 `TOTAL: 4/4 (Gorgon 2 + Ladon 2)`）；
交付包对应 `scripts/verify_requirement_heldout.py`，`verify_all.py` 第 8 步，**交付验收 8/8**。

VER4 注意：需求样本源=`21090304`，本机设备=`21030205`；两个纯算客户端已加 `--ver4 device|samples`。

## 7. 目标完成判定（2026-10-20，轮 2）

| 目标要求 | 状态 | 证据 |
|---|---|---|
| 四头均可由 device_info + url/params/khronos 纯算 | ✅ | `tk_argus_deviceinfo_pure.py` / `tk_pure_four_headers.py`；无 frame/head8/tail/state/key16 材料 |
| 不依赖会话中间态 | ✅ | L7 帧 24/24 逐字节重构；r3tail 常量可用；counter/f3/f31 任意 |
| 样本 + held-out 逐字节验证 | ✅ | Gorgon 8/8 oracle + 2/2 需求 held-out（含 POST body）；Ladon 24/24 + 2/2 held-out h32；Argus 帧 48/48 |
| 在线服务端验收 | ✅ | 纯四头 200/91397B/total=12（与设备 oracle 同）；去 Argus / 垃圾 Ladon / 垃圾 Gorgon 均 200/0B；需求 device_id 跨设备 PASS |
| 落实现 + 交付说明 | ✅ | 交付包 `tiktok_client_B_20261019`：`verify_all.py` **8/8**、README/docs/checksums 已更新 |
| 服务端下发字段 + 最小取数方案 | 无需 | 无字段依赖服务端下发；r3tail 可用常量 |

**边界（诚实记录）**：① POST 场景的**在线**最终验收未做（只读 POST 端点 control 也是 200/0B，无法取得 ground truth；但 body 分支已用需求 POST 样本逐字节验证）；② 长族（482 字符 token）未纳入（目标场景为 lane-B 210 字节族，且 L7 纯算 token 对需求 device_id 已被接受）；③ 登录/账号态与本目标无关，仍受限流。


## 8. main_local4 同步与在线复验（2026-10-20）

- 旧 `main_local4_success.py` / `examples/main_local4.py`：用 **设备材料提取版 Argus**
  （Frida 提 frame/counter/r3tail → 签名），历史上该 GET 请求已成功；
- 新增 `scripts/main_local4_pure.py`（交付包 `examples/main_local4_pure.py`）：**同样的 URL/Cookie/headers，
  四头改为 device_info 纯算**（无 Frida、无设备材料）；
- 实测（同一请求）：**HTTP 200 / 76037B / status_code=0 / total=10 / has_more=False** ⇒ 当前纯算四头在主程序场景下可用；
- `--post` 可复刻跟随 POST（有账号副作用，默认不执行）。
