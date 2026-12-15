# 小红书 iOS 9.54 · `vd` 字段纯算闭合（task-18）

- 证据等级：**A 级（动态 oracle 逐字节 35/35）**
- 版本锚点：小红书 iOS **9.54 / build 9540813**，`binary_analysis/discover.954.bin`
  sha256 `d50f4fe6ac6d4f5b26e4bc686cfad124799d8ff3e22bb75e9424528083cf1f89`
- 语料：`oracle/asrnote_corpus.jsonl` 的 35 条带 `vd` 的 as.rnote 请求
  （register 11 / profile 13 / prb 11）
- 验证脚本：`scripts/mua/verify_vd.py`（正式）、`scripts/mua/try_vd.py`（候选探索）
- 验证结果：`artifacts/mua954/vd_pure_verify.json`（`n=35, ok=35`）
- 状态：**闭合**。`vd` 与 `x-mini-s1` 是同一 token 生成器（`0x101a7322c`）对不同
  msg/ctr 的两次调用产物；`vd` 只差 msg 构造，现已定案。

---

## 1. 公式（A 级）

```text
vd_b64   = std_base64_with_padding( vd_raw62 )
vd_raw62 = 00 || LE32(ctr) || out57
out57    = token_gen( staging = msg || LE32(ctr), seed = body_build_epoch_sec )
msg      = body["d"] 字段原字符串的 ASCII 字节（urlsafe-nopad 或 std-b64 文本，原样）
ctr      = vd_raw62[1]        # 1 字节，即 LE32(ctr) 的最低字节；全局原子计数器
```

- `token_gen` 与 `x-mini-s1` 完全同源：VM 入口 `0x101a7322c`，实现见
  `scripts/devirt/s1_pure.py`（`S1Engine.compute(staging, seed)`）。
- `out57` 结构 = `01 || pay56`（57B），壳 `0x101a73368` 组装成
  `00 || ctr_byte || 00 00 00 || out57` = 62B。
- **`vd`、`s1` 的文本编码是标准 base64 带填充（84 字符）**；只有 `mua` 两段与
  `d` 是 urlsafe-base64 无填充。
- `seed` 语义：body 构建时刻的 **epoch 秒**（同一秒内产生 `vd` 与 `s1`，
  两处 token gen 共用同一时钟秒）。

### seed 容错（实测分布）

抓包记录的 `ms` 是请求发出时间，body 可能在上一秒构建完成：

| seed 相对 `ms//1000` | 命中条数 |
|---|---|
| `+0` | 27 / 35 |
| `−1` | 8 / 35 |

复现实现按 `{0, −1}`（可选再试 `−2`）顺序尝试即可；verify 脚本默认
`--sweep` = `(0, −1, −2)`，`--no-sweep` 只试 `(0)` 会得 25–27/35。

### `ctr` 与 `s1` 的关系

`vd` 先于 `s1` 生成，两者共用全局原子计数器 `[0x114741EE0]`（每次 token gen
自增）。实测 `s1.ctr − vd.ctr` 分布：`1`×31、`2`×2、`4`×1、`5`×1（中间夹了
其它 token 生成调用）。复现时 `vd` 用 body 时刻的计数器值、`s1` 用签名时刻的
值，不要求差 1。

---

## 2. 验证矩阵

| # | 输入材料 | 校验 | 结果 |
|---|---|---|---|
| 1 | 35 条 corpus（`d_b64` + `vd_b64` + `ms` + `x-mini-*`） | msg=`d` ASCII、ctr=`vd[1]`、seed 容错、`out57 == vd[5:62]` | **35/35 逐字节** |
| 2 | 同上，`--no-sweep`（seed 只取 `ms//1000`） | 反例：不做 seed 容错 | 27/35（8 条差 1 秒） |
| 3 | 空 msg 候选 | 反例：`token_gen` 无输出 | FAIL（排除空串） |
| 4 | 二进制候选帧 `BE32(id)‖BE32(32)‖mua.k‖BE32(len)‖cipher` | 反例 | 0/35（排除） |
| 5 | `d` 编码分类 | register/profile 24 条 = urlsafe；prb 11 条 = std b64 | 与 msg ASCII 原样一致 |
| 6 | msg 长度 | 123 / 683 / 747 / 768 / 790 / 6635 / 6912 / 6934 / 6955 / 6998 / 7019 / 7040 | 与 `d` 字符串长度逐一相等 |

`out57` 逐字节相等即 `vd` 整体逐字节相等（外壳只剩 `ctr`，已独立校验）。

---

## 3. 静态证据链（A/B 标注）

| 锚点 | 事实 | 等级 |
|---|---|---|
| `0x10359d2bc` | sign/body 组装路径内唯一 token gen 调用点之一：`x0 = msg 数据指针`（前面刚由 `ldrb/ldr` 取 SSO 判断后的 data ptr）、`x1 = strlen(msg)`、`x2 = out`、`w3 = 0x78`、`x4 = &outlen`、`bl 0x101a7322c` | A |
| `0x10359d1e8–0x10359d214` | token gen **之前**，把刚得到的 std::string（24B）复制到 `sp+0x660`，经 `0x103258c34`（std::string copy）+ `0x1032517ec`（nlohmann value init）+ `0x10324f134`（`operator[]`）+ `0x10325697c`（赋值）写入 body JSON → 该值即 `body.d` | A |
| `0x10359d28c–0x10359d2bc` | token gen 的 msg = 该 std::string：`ldrsb` SSO 标志 → `ldr`/`add` 取 data ptr（`csel`）→ `strlen` → 传参 | A |
| `0x1035ca664` | env 加密器：`0x10358eedc` zlib（`deflateInit_` level `-1`→默认 6）→ `0x10358f49c` PKCS7(16) → `0x10358f578` AES-128-CBC（key=`0x114726747`、iv=+0x10）→ `0x10358f490` urlsafe-nopad base64；sret 返回文本 = `body.d` 同族 | A |
| 同函数 `0x10359d0e0` / `0x10359d1b4` | 两次调用：`A = 0x1035ca664(arg1,arg2)`、`B = 0x1035ca7f4(singleton, arg1, arg2)`，同一 (buf,len) 既进 d 加密也进 vd msg 构造 | A |
| singleton `0x1035ca764`→`std::call_once` | 单例 ctor `0x1035cc9a0`：MT19937 状态（常数 `1812433253`，`arc4random_buf` 4B 作 seed）+ 两个 builder 对象 + `uniform_int_distribution{0,1}`；`0x1035ca7f4` 经 `0x1035cd1b8` 随机选 builder，`blr [vtable+0x10]` 调 slot2 | A |
| builder slot2 `0x1035cccbc` | `zlib(env)` → PKCS7 → AES-128-CBC（与 `d` 同 key/iv）→ 委派 slot3 | A |
| slot3 `0x1035cce60` / `0x1035cd034` | 二进制帧构造（`BE32(id)‖BE32(32)‖mua.k‖…` / 交换顺序）；**与经验证 msg=d 文本不符** → 该帧路径不属于 vd msg（或属其它调用/载荷），仅作旁证 | B |
| token gen `0x101a7322c` | staging=`msg‖LE32(ctr)`（+4B），VM 入口 `0x101a1d988`，`out57` 57B；壳 `0x101a73368` 组装 62B；PRNG `rand_r`(16807) | A（见 `docs/DEVIRT_9_54.md`） |
| 全局计数器 | `[0x114741EE0]` 原子 u32，每次 token gen 自增；`vd_raw[1] = ctr & 0xFF` | A |

被判为**输入项而非待逆**的字段：

- `o` = 16B 每请求随机（`mua` JSON 的 `o` 字段，b64url 22 字符）→ **输入项**；
  本 task 不从 `o` 推导 `vd`。
- `u` = install/uniform id，nil 时省略 `u` 键（`pure/mua.py` 用 `u_hex=None`
  即省略）→ **输入项**。

---

## 4. 被证伪的假设（保留反例，防回归）

1. `vd.msg` = 二进制帧（`BE32(id)‖BE32(32)‖mua.k‖BE32(clen)‖cipher`）：0/35。
2. `vd.msg` = 空串：`token_gen` 直接失败（无 `out57`）。
3. `vd` 走独立加密/编码：不存在 — 它是 token gen 产物，与 `s1` 同源。
4. `vd.msg` = `P1`（`METHOD\npath\nquery\nsha256(body)\nmua`）/ body JSON / `e` JSON：
   全部 0/35。

---

## 5. 复现

```powershell
cd F:\ProBlemObjectSet\ios_reverser_opus\projects\xiaohongshu_9_54
$env:PYTHONIOENCODING="utf-8"

# 正式 35/35（写 artifacts/mua954/vd_pure_verify.json）
..\..\.venv\Scripts\python.exe scripts\mua\verify_vd.py

# 反例：不做 seed 容错（应 27/35）
..\..\.venv\Scripts\python.exe scripts\mua\verify_vd.py --no-sweep

# 探索脚本（候选穷举，task-18 过程留档）
..\..\.venv\Scripts\python.exe scripts\mua\try_vd.py --n 35 --only d_b64_ascii --sweep
```

依赖：项目 venv（numpy/capstone 等）+ `scripts/devirt/s1_pure.py`（VM token gen
解释器，纯本地）。**不依赖设备、不读 capture**。

## 6. 交付边界

- 输入：`d` 字段原字符串（即 `vd` 生成时 body 里已存在/同源的值）、`vd` 目标
  的 `ctr`（或全局计数器当前值）、body 构建时刻的 epoch 秒。
- 输出：`vd` 的 62B raw / 84 字符 std-b64 文本。
- 不在本任务内：`d` 的生成（见 `docs/MUA_D_9_54.md`，A 级已闭合）、`s1` 的
  生成（见 `docs/DEVIRT_9_54.md`）、`o`/`u` 的输入来源（输入项）。

## 7. 文件

| 文件 | 说明 |
|---|---|
| `scripts/mua/verify_vd.py` | 正式验证（35 条 + seed/ctr/编码统计 + JSON） |
| `scripts/mua/try_vd.py` | 候选 msg 穷举（过程留档） |
| `artifacts/mua954/vd_pure_verify.json` | 本轮结果（`n=35, ok=35`，逐条 seed/ctr/msg_len） |
| `artifacts/mua954/vd_try_sweep35.json` / `vd_try_all35.json` / `vd_try1.json` | 探索过程快照 |
