# R400 静态分析：四神输入面复核（device_info 方向）

- 日期：2026-10-20（Asia/Shanghai）｜范围：**纯静态 + 既有 artifact 复核**（设备本轮不在线）
- 目标（用户口径）：四神算法应由 `device_info + cookies(+url/params/khronos)` 直接计算；
  当前交付的"纯算"链路实际使用**中间态材料**（frame/head8/tail18/state/t0/P/key16 等），
  没有把 device_id/iid/openudid/cdid 等身份字段带入推导。

## 1. 复核结论：用户判断成立，缺口定位如下

现有纯算链的输入 / 缺失来源：

| 头 | 现有"纯算"实际输入 | 应由何处推导（缺口） |
|---|---|---|
| X-Khronos | epoch 秒 | 已纯（无缺口） |
| X-Gorgon | url/body/khronos + VER4/pad | 空 body 已纯；有 body 仅 1/1 样本 |
| X-Ladon | `r4`(4B) + khronos + **ctx key16** | `key16 = 16 ASCII hex`，逐 call 不同；KDF 未得（R264 已证 seed=md5(r4‖"1233")[8:16]，key16 非该式） |
| X-Argus | frame(450B/180B) + head8 + tail18 + t0/P/s1_last + rand2/rand3 | frame/head8/tail/state 的生成式（M1–M4）未得；当前靠 oracle/材料捕获 |

签名入口（静态已定位）：
```
-[TTNetworkManager addSecurityFactorBlock]  (NSDictionary*(^)(NSURL*, NSDictionary*))
  └─ block invoke @VA 0x2609F678 (file 0x1BEC7678)
       ├─ 由 NSURL.absoluteString + params 构建 std::map（sub_25FE4D34 / sub_26052E24 / ...）
       └─ sub_260945D0(out, ctx, 0x1A7, ...)   ; 签名核（VM host）
            另外两个调用点 = App 自身请求管道: 0x260DFDC8 / 0x260E149C
```
→ **device_info 字段进入签名的通道 = 请求 URL query/params**（map 内键值），
签名核在 VM 内由 map + 静态键 + `dyn_seed` 子系统生成 frame/材料；我们此前直接抓取了这些**推导产物**。

## 2. 本轮静态新证据

### 2.1 二进制/工具面（可直接用）

- `MusicallyCore` 为 base=0 的 Mach-O：`__TEXT` vmaddr=fileoff=0，
  `__BD_TEXT` = VA `0x0E450000` / file `0x04278000` ⇒ **VA→file 固定映射 `file = VA - 0xA1D8000`**，
  旧记录里的"file 0x1BEC7678 / vm 0x2609F678"即此关系。
- IDA 9.3 可 headless 使用：`idat.exe -A -S<script>` 可建/开库（小样本已验证生成 `.i64`）；
  旧 `MusicallyCore.id0`(5.6GB) 为旧格式，IDA 9 打开失败/不可用；新库可对指定函数做
  `plan_range()` 定向分析后 `decompile`，不必全量分析 545MB。
- 已产出（artifact）：
  - `r401_bl_targets.json`：BL 调用点扫描（已修正 uint32 符号扩展 bug）
  - `r401_ladon_crypto.asm`（0x25FC6000–0x25FC7800）、`r401_arx2.asm`、`r401_ladon_main2.asm`
  - `r401_adrp_ltc.json`（ADRP 引用 `__LTC_DATA`：仅 1 处 → LTC 由指针表间接访问）

### 2.2 调用图（BL 扫描，逐条可复核）

```
0x25FC6128(ctx_init)  <- 0x25FC6CB4 / 0x25FC7084 / 0x25FC73E0   (ctx 创建/重密钥)
0x25FC6C50(refill)    <- 0x25FC6D80 / 0x25FC7414 / 0x25FC74B8 / 0x25FC7514
0x25FC7430(stream)    <- 0x25FC75DC / 0x26047980 / 0x26048854
0x260945D0(sig core)  <- 0x2609F93C(oracle 0x1A7) / 0x260DFDC8 / 0x260E149C(App 管道 0x171)
0x25FE4D34(str ctor)  <- 2817 处（map 字符串构造）
0x26052E24(map insert)<- 0x2604DCC0/0x2604DF18/0x26051BA4/0x26080CB0/0x26080E84/0x260952B8/0x2609A104/0x2609F84C/0x2609FA10/0x260DDE74
```

### 2.3 Ladon key16 反推（本轮复核 + 一次 KDF 否定）

- live ctx 头 16B ASCII = key16 实例：`7c13b9f118559168`（r262_cipher.json，r4=`0cf6745e`）；
- 同录 seed=`412b556c9deb20af` == `md5(r4‖"1233")[8:16]` **精确命中**（R264 结论复验）；
- 本轮测试 `md5(r4‖aid)` 前 8B 及其他 KDF 模板（r4+device_id/openudid/cdid/iid/466012054、正反序、md5/sha1）**全部不等于 key16**；
- ⇒ key16 的 KDF 仍未得。下一步必须静态读 `ctx_init` 的调用者（上方 3 处）里 key16 缓冲的填充代码
  （是否来自 `dyn_seed`/静态 b64 键/更长 KDF），而非继续猜模板。

### 2.4 装配键与 dyn_seed（R98 字段清单复核）

- 装配键：`frametype / signversion / lid / signinfo / signvalue / aid / URL / PAYLOAD_MD5 / mssdk / vector`
  → 正是 frame 的组装字段名；其中 URL/PAYLOAD_MD5/aid 可由请求直接得到，其余需静态/会话值。
- `dyn_seed` 子系统（同区字符串）：
  `dyn_seed / dyn_last_update_time / version / dyn_deviceid / seed_pull_interval / cold_start`
  → 签名随机源/种子按 `dyn_deviceid` 作键、按 `seed_pull_interval` 周期拉取（服务端 seed），
  `cold_start` 区分冷启动态。此子系统是"中间态"的最可能来源，但也可能是**可由 device_info 推导**的
  KDF 输入（用户所指方向的落点）。
- 静态 b64 键 blob（4 条，来自字符串页）：48B×3 + 36B（36B == X-Ladon raw 长度）；
  是否参与 key16/frame 生成待静态消费点确认。

## 3. 下一步（静态优先，设备回归后补活体对照）

1. IDA 定向反编译：`0x2609F678`(block invoke)、`0x260945D0`(sig core) 及 `0x2609F84C/0x2609FA10`
   → 确认 map 的键集合与进入 VM 的参数结构（device_info 字段到底以哪些键进入）。
2. 反编译 `ctx_init` 三个调用者的 key16 填充段（0x25FC6CA8.. / 0x25FC7078.. / 0x25FC73D4..）
   → 找 key16 生产者/来源（dyn_seed？静态 blob？长 KDF？）。
3. 同样定位 frame 生成：以 `frametype/signversion/lid/signinfo/signvalue/PAYLOAD_MD5/mssdk/vector`
   键名为锚，找 map→frame 的装配函数并复刻。
4. 产出可通过既有 artifact（r262/live ctx／r301 帧）逐字节验证的纯算实现：
   `四神 = f(device_info, url, params, khronos, dyn_seed)`，再验证是否可把 dyn_seed 也降为 device_info 函数。

## 4. 设备状态（并行阻塞）

- iPhone X 未在 USB 上（usbmux 仅旧 iPhone 7 Plus `RETIRED_DEVICE_UDID…`）；后台 supervisor 持续轮询，
  设备插回并解锁后自动恢复 relay/反向隧道/代理并跑单次登录（`scripts/tk_device_supervisor.py`）。
