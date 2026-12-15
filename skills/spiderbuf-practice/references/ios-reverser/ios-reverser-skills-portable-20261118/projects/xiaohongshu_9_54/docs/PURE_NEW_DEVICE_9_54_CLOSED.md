# 9.54 纯协议「可信新设备」闭环 —— engine64 来源闭合（2026-11-10 00:58）

## 0. 结论（A 级，逐字节 + 服务端 200 双证）

```
Xy-Ter-Str (406 响应头, 128 字符 b64)
        │ base64 decode
        ▼
token96 = xy_sc_sh_tk (96B = 16 + 64 + 16)
        │  F(token96, device_id36)   ← 0x10D795810（unicorn 离线仿真）
        ▼
engine64 (64B)   →  anon slot16 = H(engine64, D)[:16]  （与注册后 x5 同一自研 CFF hash）
        ▼
122 字符 anon shield → update_device 200 / activate 200
```

- **engine64 = F(token96, device_id36)**，F 即 `0x10D795810`：
  - 调用链：Swift 初始化 `0x101B20B78` → `0x101B1C078`（engine setup，加锁 0x115326218）→ trampoline `0x107C74A48` → **`0x10D795810`**(x0=buf1, x1=len1, x2=buf2, x3=len2, x4=&out)
  - 输出 80B 容器：`{u32=1, u32=4, u32=0, u32=0x50}` + `engine64[64]`，容器地址写入全局缓存（`0x114d184d0` → 单例，W5 实测堆上单例 `0x281a233c0`，engine 在 +0x10）。
  - 输入实证（W6 `engineinput_0051.json`）：b1=96B `xy_sc_sh_tk` token、b2=36B `xy_sc_sh_tk_k` 的 device_id 文本。
- **token96 来源**：服务端 406 响应头 `Xy-Ter-Str`（128 字符 base64 → 96B），随首次请求下发；这解释了旧项目「fresh did → 无 shield activate → 406 取 token → 装 token 后 activate 200」的经验，也解释了 engine 的 per-device 持久性（同 token+did ⇒ 同 engine64）。
- **离线复现**：`scripts/devirt/emu954.py`（unicorn arm64，chained-fixups 已应用）可直接调用：
  ```python
  emu = emu954.Emu(trace=False)
  # call 0x10D795810 with (token_ptr,96,did_ptr,36,out_ptr) -> ret=1, *(out)=container
  # engine64 = container[0x10:0x50]
  ```
  用真机 token 验证：`F(a664ff0d…b2bf, 9456AC4C-…)` 输出 `3092634a…ca16`，与真机 engine64 **逐字节一致**。

## 1. 端到端验证（纯协议、无真机/浏览器）

脚本：`scripts/pure_ops/token_engine_closure.py` + `scripts/pure_ops/token_engine_activate.py`

| seed | device_id | probe | update_device | activate | 产物 |
|---|---|---|---|---|---|
| 777 | DE29588A-81D2-4899-8CDD-E5C9F5972548 | 406 + ter128 | **200** | **200** | `artifacts/synth/token_engine_777.json` |
| 778 | A1DDB2D2-3DAF-4F4C-B5CB-580745103C1E | 406 + ter128 | **200** | **200** | `artifacts/synth/token_engine_778.json` |

流程（每设备）：
1. 合成身份（`pure/asrnote.Device(seed)`，uuid device_id/idfv）+ 真机首启头模板 + 纯算 x-mini → 先发 **零槽 anon shield** 的 update_device → **406**，响应头 `Xy-Ter-Str`（128 字符）；
2. base64 解码得 token96 → `F(token96, device_id)` 得 engine64；
3. 用 engine64 计算 `slot16 = H(engine64, D)[:16]`（D = path+query+xy-* 头值+body，`pure/forge.build_D`），构造正常 122 字符 anon shield 重发 update_device → **200**；
4. activate（edith，X25519 client_public_key_base64 + 同法 slot）→ **200**，返回匿名账号：
   - seed777：`userid=6af1fb8a000000000503a402`、`user_token=61629589f55bc3a11cf80d83f2b78f90`、`register_time=1794243466`、`after_register=true`、set-cookie `acw_tc=...`；
   - seed778：同类 200（len 3162，`artifacts/synth/token_engine_778.json` 内 `activate_status=200`）。

## 2. 与旧结论的关系（修正/推翻）

- 先前「ENGINE64_ANON 是全局常量」只对**单台设备**成立：`505552a2…`（07DB53BC）/`3092634a…`（9456AC4C）都是各自 `F(token,did)` 的输出，**不是全局常量**。
- 先前合成设备 update_device 恒 406 的根因：使用时用了别台设备的 engine/常量 ⇒ slot 与 (token,did) 不匹配；服务端按 (device_id, token) 校验 slot。
- 先前「未知 device_id 服务端不登记」的假设不成立：服务端对未知 did 的 406 就是在**下发 token**，拿到 token 后即可自证。

## 3. 产物清单

- `scripts/devirt/emu954.py`：离线仿真器（F 可调用）
- `scripts/pure_ops/token_engine_closure.py`：probe → token → engine → slot → update_device(200)
- `scripts/pure_ops/token_engine_activate.py`：同身份 activate(200)
- `artifacts/synth/token_engine_{777,778}.json`：dev/token/engine/slot/状态/activate 响应片段
- 动态证据：`artifacts/logs/engineinput_0051.json`（W6 输入 b1/b2 + 输出容器）、W5 `singletonprobe_W5_0043.json`、`capture/xhs954_spawn_20261110_005019.jsonl`

## 4. 未完成 / 下一步

1. **纯协议登录（m08181）**：合成设备已注册匿名账号，下一步走 vfc_code→check_code→login/code（需真机短信验证码；`AuthEncrypt` secure 已 A 级：key=md5(did+"a2901f6db8e7").upper()、iv=9f3c8a712e0d65b4、AES-256-CBC/b64url）。
2. **登录后会话/SSK**：确认 login 响应中的 secure_session/user_token 与后续 218 shield / SSK 的关系（旧 SDK 串已定位 `com.xingin.shield.account-ssk` / `xy_sc_sh_sid_ssk_v3` / X25519+encryptedSsk）。
3. **批量 1000 账号登录→点赞/关注（m07232）**：等 1 闭环后复制到批量；当前 1000 账号 sid 全失效（-100）。
4. **log 缓存检测（m13213）**：静态面/上传链/hook/容器日志已交付（`docs/LOG_CACHE_DETECTION_9_54.md`、`artifacts/logs/LOGWATCH_0055.md`）；logFileV2 帧加解密未解，属独立支线。
