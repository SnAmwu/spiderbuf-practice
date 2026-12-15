# XYSS `shield` / `Xy-Ter-Str` / 96B token 判定（9.54 / build 9540813）

- 目标：判定请求头 `shield`（= `+[XYSSHandle reqAuthorityWithHeaders:request:bodyData:]` 返回值）与 96B token 的关系；给出字段谱系、验证矩阵与动态最小清单。
- 版本锚点：小红书 iOS 9.54 / build 9540813；主二进制 `binary_analysis/discover.954.bin`（sha256 `d50f4fe6ac6d4f5b26e4bc686cfad124799d8ff3e22bb75e9424528083cf1f89`，397,177,536 B 全内存镜像，静态 VA 基址 0x100000000）。
- 证据门：本文件只把「静态字节级可复核」与「抓包实值可复核」记为 A；VM 内部算法、header 实测长度记为 B/未解，不把假设当交付。
- 写作用域：本文件 + `artifacts/mua954/xyter_token.json`（task-29）。未改动 `docs/XYTER_9_54.md`（devirt 队友写作用域）。

## 1. 结论摘要（判级）

| 结论 | 判级 | 依据 |
|---|---|---|
| `shield` 头由 `+[XYSSHandle reqAuthorityWithHeaders:request:bodyData:]` 在请求装配时生成并写入 | **A** | 写入点 0x10d79d120–0x10d79d1b4：`stringWithCString:NSASCII` 拼 `"shield"` + `-[NSMutableURLRequest addValue:forHTTPHeaderField:]`（0x10fc09880），值为 0x10ff1e0c0（`reqAuthorityWithHeaders:request:bodyData:` 的 objc_msgSend 派发桩，selref 0x1134f13d8）的返回 |
| `shield = "XY" + core`；前缀常量 `"XY"` 为白盒 lazy-decoded 静态串 | **A** | reqAuthority 尾段 `0x10d77ad8c` 调 core → `stringWithCString:encoding:4`（0x1100c9d60）→ `stringByAppendingString:`（0x1100c9120，receiver=CFString 0x111bb7980）；前缀解码器 0x101b21144–0x101b2119c 把 src `31 00 72` XOR `69 59 72` 写成 `"XY\0"` @0x114d181f0 |
| `core` 是**每请求本地计算**的 C 字符串（`stringWithCString:` 的输入 ⇒ 无内嵌 NUL，必为文本，格式与旧版 base64 文本一致），由混淆 VM `0x10d79752c` 产出，唯一 caller = `0x10d77ad8c` | **A（结构）** / **B（算法内容）** | core 调用点 ABI（w0=2、x1=std::string 拷贝、x4–x7 栈上结构、x8=sret）；reqAuthority 202 个 BL 目标里无 SecItemCopyMatching / keychain / base64 / HMAC 导入 ⇒ 不直接读 keychain、不直接透传 |
| 96B token 为**③ 服务端下发透传值**（keychain 持久化 `svce=com.xinying.kysvc.tk, acct=xy_sc_sh_tk`，96 B） | **A** | token b64 128 字符 → 96 B hex，sha256 `f4bd20e5b43b6f8ea16e762e535a16c13505b350a1c316adc3bf878353c6b93b` 与 `artifacts/secitem_dump_20261107_2207.json` 的 `v_sha256`/`v_len=96` 相同；`+[XYSSHandle currentToken]` 现场返回同值（attach capture 行 44/45） |
| 406 响应头 `xy-ter-str` = `currentToken` 同值（服务端回显 token） | **A** | `capture/xhs954_zero_20261107_1922.jsonl` 12× 均为 `4j6Z…H1H`（同 96B sha256）；fullzero / relogin3 各 2× 为各会话 token |
| `shield` **不是** `currentToken` 的直接 repack（排除「前缀+直接透传 token」） | **B+**（静态强证据 + 旧版 0/76 对拍；9.54 header 实测待补） | ① reqAuthority 本体不读 keychain/不调 SecItem；② core 输入含 headers/request/body 派生量，属请求级计算；③ 旧 9.38 同位置算法 `shield[2:] != token` 0/76，token 只作 HMAC 材料 |
| 9.54 `shield` 与旧 9.38 同谱系（134 字符 = "XY" + b64(99B)） | **候选 H2（未定）** | 旧版 61/61 对拍 + 结构（16B 固定头 `00010002000000010000005300000053` + 会话静态段 + 每请求 16B 尾）；9.54 core VM 与旧版同族（CFF/白盒），但 9.54 尚无可比对的 header 实值 |

**当前判定：`shield = "XY" + core`，core 为本地计算的 base64 文本（H2 优先），token 是 ③ 透传材料/上游状态；「shield 与 96B token 的最终关系」待动态 header 实值锤定（判别式见 §5，测试见 §6）。**

## 2. `shield` 构造链（静态 A）

### 2.1 写入点（谁把 shield 放进请求头）

函数 `0x10d79cfxx–0x10d79d224`（请求装配层，canary/objc_retain/release 齐全）：

```
0x10d79d128  bl 0x10d79c800                 ; 取 receiver（XYSS 侧单例/类）
0x10d79d12c  bl 0x10fbae188                 ; objc_retainAutoreleasedReturnValue
0x10d79d134  x25=ret; x2=x23; x3=x22; x4=x21
0x10d79d144  bl 0x10ff1e0c0                 ; objc_msgSend 派发桩
             ;   selref 0x1134f13d8 → "reqAuthorityWithHeaders:request:bodyData:"
0x10d79d148  bl 0x10fbae188                 ; retain 返回值 → x24（shield 字符串）
0x10d79d15c  bl 0x10fe6a540                 ; （请求侧整理）
0x10d79d168  w8=0x6c65; movk w8,0x64,lsl#16 ; "el"+"d\0"
0x10d79d174  w8=0x6873; movk w8,0x6569,lsl#16 ; "sh"+"ie" → 栈上 "shield\0"
0x10d79d190  bl 0x1100c9d60                  ; +[NSString stringWithCString:encoding:1] (NSASCII)
0x10d79d1a0  cbz x24, skip
0x10d79d1a4  x0=x22(request); x2=x24(value); x3=x25("shield")
0x10d79d1b0  bl 0x10fc09880                  ; -[NSMutableURLRequest addValue:forHTTPHeaderField:]
```

- 派发桩 `0x10ff1e0c0`：`adrp x1,#0x1134f1000; ldr x1,[x1,#0x3d8]; adrp x16,#0x111f2f000; ldr x16,[x16,#0xe60]; br x16` ⇒ 标准 objc_msgSend 派发（selector 常量 = `reqAuthorityWithHeaders:request:bodyData:`，已用链式指针验证：VA 0x1134f13d8 → 0x116ef4742 → 该 selector 字符串）。
- 另一消费点 `0x10e4750a0–0x10e475124`：`setObject:forKey:` 写 `shield`（CFString 0x111bd7000，len 6）与 `xy-common-params`（CFString 0x111bd6000+0xfe0）到 header 字典；值同为 reqAuthority 返回（x24/x21）。

### 2.2 reqAuthority 返回构造（前缀 "XY"）

`0x10d77a288`（Objective-C 实现体；thunk 0x10006eacc → 0x107c74a0c → 0x10d77a288）：

```
0x10d77ad80  w0=2
0x10d77ad8c  bl 0x10d79752c        ; core：VM 产生 std::string（sret=sp+0x150）
             ; 入参：x1=std::string 拷贝(&sp+0x150 先拷到 x29-0xe0)，
             ;       x2=[0x114d18508]+(-0xaa80|0xf9af<<16) 全局 word，
             ;       x3=w27=[sp+0xc0]，
             ;       x4=sp+0x10（0x107c749b4 从 x23 构造的 std::string 临时量），
             ;       x5=sp+0x30, x6=sp+0xa0, x7=sp+0x120, x8=sret=sp+0x150,
             ;       [sp]=sp+0x80
0x10d77adc0  x0=[NSString class 0x113597188]; x2=sret 数据; w3=4(NSUTF8)
0x10d77adc4  bl 0x1100c9d60        ; +[NSString stringWithCString:encoding:]
0x10d77adc8  bl 0x10fbae188        ; retainAutoreleased
0x10d77adfc  x0=CFString 0x111bb7980("XY"); x2=core NSString
0x10d77ae00  bl 0x1100c9120        ; -[NSString stringByAppendingString:]
             ; ⇒ 返回值 = "XY" + NSString(stringWithCString:core, NSUTF8)
```

关键推论：core 经 `stringWithCString:encoding:NSUTF8` ⇒ core 必须是 NUL 结尾 UTF-8 文本（排除二进制 raw；与旧版 `base64(raw)` 文本形态一致）。

### 2.3 前缀 `"XY"` 的白盒 lazy 解码（A）

- CFString `0x111bb7980`：+0 isa fixup `___CFConstantStringClassReference`、+8 flags `0x7c8`、+0x10 cstr fixup → `0x114d181f0`、+0x18 len=2。
- 运行时解码器 `0x101b21144–0x101b2119c`：读锁字节 `ldarb [0x114d182db]`（==1 才解码）；源 `0x114d182d8 = 31 00 72`；`0x31^0x69=0x58 'X'`、`0x00^0x59=0x59 'Y'`、`0x72^0x72=0x00`（NUL）→ 写 `[0x114d181f0..+2]`。
- 交叉证据：`capture/xhs954_xyter4_20261109_020924.jsonl` 的 `y4_mem` 现场 dump：`str_ptr=0x117bb81f0`、`bytes32_hex=58590078795f73635f73685f746b5f6b0078795f73635f73685f746b0004da32`、`as_utf16="XY\u0000xy_sc_sh_tk_k"` ⇒ 运行期该区 = `"XY\0" + "xy_sc_sh_tk_k\0" + "xy_sc_sh_tk\0" …`。
- 唯一 CFString 引用点 = `0x10d77adfc`（reqAuthority 内），与 §2.2 一致。

### 2.4 core VM `0x10d79752c`（B）

- 头部：保存 x0(w)/x2/x3/x4/x5/x6/x7/x8(sret→x27)；`str w3,[x19+0x1c]`、`stp w0,w2,[x19,#8]`；对 x1 做 +#0x17 字节检查；函数指针来自全局表 `0x114d1e400` / `0x114d1e3a0`，`br x9` 派发；CFF/白盒风格，静态语义未拆（需要 VM 还原或 oracle 对拍）。
- BL callers：全库唯一 caller = `0x10d77ad8c`；`0x10d77a288` 无直接 BL caller（ObjC msgSend 派发）。
- reqAuthority 202 个 BL 目标的分类：`_objc_retain/_release/_retainAutoreleasedReturnValue`、std::string 构造/析构、`_time`、`os_unfair_lock_lock/unlock`、`__Block_object_assign/dispose`、`_objc_begin/end_catch`、`__Unwind_Resume`、`_stack_chk_fail`，以及 XYSS 簇 0x10d780108×3 / 0x10d780438×5 / 0x10d780dfc×3 / 0x10d781ad4 / 0x10d793158 / 0x10d7933d0 / 0x10d7933a8×3 / 0x10d794434 / 0x10d7945c8 / 0x10d796d68 / 0x10d796e60 / 0x10d7969e4×2 / 0x10d797038 / 0x10d79752c×1 / 0x10d797514 / 0x10d797520（全局 last-value 存取 @0x114d1e370）/ 0x10d77b27c / 0x10d77c640；**无 SecItemCopyMatching、无 keychain、无 base64/HMAC 导入**。

## 3. 96B token 谱系（③ 服务端下发 + keychain 持久化）

| 项 | 值 | 证据 |
|---|---|---|
| token 原始 96 B hex | `e23e991036f1d92f424893168ff848ff0937fcc9fa3bc6e153ddbe9f5fdbac16505d6414d2935d7b644095f6bd8dda1b7a26533c160ef2dee0d8be3fa3ef0dd19a920a8bfe137cfb104558830458609d9ac5b1aa9148b96f97b2aca304747d47` | b64 `4j6ZEDbx2S9CSJMWj/hI/wk3/Mn6O8bhU92+n1/brBZQXWQU0pNde2RAlfa9jdobeiZTPBYO8t7g2L4/o+8N0ZqSCov+E3z7EEVYgwRYYJ2axbGqkUi5b5eyrKMEdH1H` |
| token sha256 | `f4bd20e5b43b6f8ea16e762e535a16c13505b350a1c316adc3bf878353c6b93b` | 与 secitem dump `v_sha256` 相同 |
| keychain item | `svce=com.xinying.kysvc.tk, acct=xy_sc_sh_tk, agrp=6E5E8VY4L7.app.share, pdmn=ck, v_len=96` | `artifacts/secitem_dump_20261107_2207.json` |
| 同 svce 其他 item | `xy_sc_sh_tk_k` = UUID `99985CD0-8E19-4FB3-995B-D688F2C4703C`（36 B ASCII）；`xy_sc_sh_ssk` = 45 字符 b64（32 B SSK `u/VDHl5MBM2+YT6+WYYkFZhpI5L/Q0n78FXecZ5zzsY=`） | 同上 |
| currentToken 现场返回 | 128 字符 b64 = 上述 96 B | `capture/xhs954_attach_20261107_185751.jsonl` 行 44/45 |
| 406 响应头 `xy-ter-str` | 同值（zero 窗 12×） | `capture/xhs954_zero_20261107_1922.jsonl` 行 420/423/429/431/504/530/575/577/1251/1270/1638/1645 |
| 其他会话 | fullzero `QjB7VFXaNIa…u8e`（sha256 d3c6f5bf…）、relogin3 `tEuHBxpzdWib…3DjW`（sha256 bdbe67aa…） | 对应 capture |
| 生命周期 | 服务端下发 → keychain(cK) 持久化；请求侧由 `XYSSHandle.currentToken` 取 b64 透传；406 时服务端回显 | A 级现场值 + 文档谱系（PURE_DELIVERY/FINAL_DELIVERY/LINEAGE 已判 ③） |

> 注：`Xy-Ter-Str` 在本项目语境有两处同名：请求头 `shield`（本地生成，§2）与 406 响应头 `xy-ter-str`（服务端回显 token，本节）。两者不可混淆。

### 3.1 候选集扫描（全 capture，A）

`artifacts/mua954/scan_capture_shield.py` 扫描 `capture/*.jsonl` 全量（只读）：

| 文件 | 命中 |
|---|---|
| `capture/xhs954_zero_20261107_1922.jsonl` | `xy-ter-str` 12×（均 = 4j6Z…H1H） |
| `capture/xhs954_fullzero_20261107_2025.jsonl` | `xy-ter-str` 2× |
| `capture/xhs954_relogin3_20261107_2216.jsonl` | `xy-ter-str` 2× |
| `capture/xhs954_xyter4_20261109_020738.jsonl` / `_020924.jsonl` | `shield`/`xy-common-params` 各 1×，均只出现在 `y4_ready` hook 配置串（不是 header 值）；`y4_field.field` 全 null |

结论：**现有 capture 中不存在任何 shield 头实值**（无 130/134 字符、"XY" 开头的 header 串）；唯一合法的 128 字符 b64 候选 = currentToken / 406 `xy-ter-str`（=96B token）。动态 hook 清单见 §7。

## 4. 旧 9.38 / build 9380855 同类算法谱系（B 谱系、A 对拍）

来源：`projects/xiaohongshu/scripts/shield_crypto.py`（106 行核心 + 白盒 SDK 适配）、`projects/xiaohongshu/artifacts/shield_pairs.json`、`projects/xiaohongshu/downloads/rednote_shield/shield_sdk.py`。

- 算法骨架：Android libxyass 公开还原（**白盒 AES + 变种 MD5 + RC4**），iOS 形态 = `_IOS_HDR(16B) + XYData(83B)` → `"XY" + base64(99B)`。
- `sign_str = path + query + xy-common-params + xy-direction + xy-platform-info + xy-scene + body`（iOS path/query 间无 `?`）。
- 输入材料：`device_id`（setup:build:key: 的 key，UUID）、`hmac_token`（currentToken b64 128 字符）、`build_id`（如 9380855）、`app_id`（ECFAAF02）。
- 实测（76 pairs 中 GET/无截断 61/61 精确匹配）：全部 **134 字符**、62 unique、公共前缀 112 字符；`shield[2:]` = 132 字符 b64 → 99 B；`shield[2:][:16] = 00010002000000010000005300000053`（iOS 头 16B；`f1=2`、`53 00 00 00 53`）；`shield[2:] != token`（0/76，token 96B b64 是 128 字符）。
- 样例（pair 0，`https://edith.xiaohongshu.com/api/growth/activity/gift_for_new_user/no_login_do_action`）：
  - shield = `XYAAEAAgAAAAEAAABTAAAAUzUWEe4xG1IYD9/c+qCLOlKGmTtFa+lG438NdOFeQahGtoTBnLMWSZ2JjpEsz8Reqsl+oNE2Egw9F2f7YbiC3FpogZJz7hAxcbujv4cAlRD5HyId`
  - raw 99B = `00010002000000010000005300000053` + `351611ee311b5218…1f221d`（后 83B = 白盒 XYData 输出）。
- 旧版 token（`4JF52phc…djzrKUnCblohF` + 后续）raw hex `e09179da985c749e…1ae705a360e`（96 B），与 9.54 的 token 不同但结构一致（96B、b64 128 字符）。
- 注意：旧 `shield_pairs.json` 的 `shield_raw_hex`/`shield_pref84_hex`/`shield_tail16_hex` 字段与 b64 解码结果**错位不一致**（byte/nibble 移位产物），引用时以 b64 解码的 99 B 为准。

**对 9.54 的意义**：若 9.54 沿用同一白盒算法族，则期望 `core` = `base64(99B)`（132 字符）→ `shield` 134 字符；首 16B 固定；会话静态段 + 每请求尾 16B 变化。旧版算法可作 9.54 的候选纯算实现（`shield_sdk.py` 已 code-review + 61/61），但 **9.54 是否同族尚未实证**（见 §6 T8）。

## 5. 9.54 判定式与候选假设

已知：`shield = "XY" + core`；`core = UTF-8 C 字符串`（§2.2）；token = 96B（b64 128 字符）。

| 假设 | 内容 | 预测 header 长度 | 预测关系 | 先验 |
|---|---|---|---|---|
| H1 | `core == b64_nopad(96B token)`，prefix 仅为标记 | **130** | shield = "XY" + currentToken（直接透传包装） | 低（旧版 0/76 反例；reqAuthority 无 keychain 读取/无 token 直读） |
| H2 | core = `base64(99B 白盒输出)`（9.38 同族） | **134** | token 仅作 HMAC 材料；每请求计算 | **高**（旧版 61/61、core 文本形态、VM 同族） |
| H3 | core = base64(其它长度 raw)（9.54 换代） | 动态 | 需动态/静态 VM 还原判定 | 中 |
| H4 | header 恰 128 字符（非 "XY"+core） | 128 | 前缀另作他用 | 低（静态前缀已实证前置） |

通用换算：`len(core)=n`（b64 文本）⇒ raw 字节数 = `n*3/4`（n 为 4 的倍数时无填充）；`len(header)=2+n`。

## 6. 验证矩阵（拿到动态 header 后逐项锤定）

| # | 实验 | 方法 | 判定 |
|---|---|---|---|
| T1 | 前缀 | header[0:2] == "XY" | fail ⇒ 假设/静态链错，回头查 |
| T2 | 长度判别 | len(header) ∈ {130,134,128,…} | 130→H1；134→H2；其它→H3 |
| T3 | 直透传检验 | header[2:] == 同一请求的 currentToken 返回值 | 相等→H1 成立（H2 排除） |
| T4 | b64 解码结构 | header[2:] b64 解码 raw；检查 raw[:16]==`00010002000000010000005300000053` | 命中→9.38 同族强证据（H2） |
| T5 | 每请求变化 | 同一会话连续 2 个不同请求：比较 core 公共前缀 / 尾部 16B | 尾部变、前缀稳→H2 结构 |
| T6 | core 直捕 | hook VM 0x10d79752c 的 sret std::string（OnLeave）→ 与 header[2:] 比对 | 相等⇒core 位置确认；不等⇒core=raw 需再转 base64（推翻 §2.2 推论，需复核） |
| T7 | token 材料性 | 同 token 两个不同请求：core 不同；且 core 与 token b64 无子串关系 | 支持 H2；若 core==token ⇒ H1 |
| T8 | 旧算法复用 | 用 `projects/xiaohongshu/scripts/shield_crypto.py`（9.38 白盒 SDK 适配）按 9.54 sign_str 生成，与动态 header 比对 | 逐字节一致→H2 且 9.54 同族（B→A 候选）；不一致→9.54 已换代（H3） |
| T9 | 边界/空值 | body 为空（GET）与 POST 非空 body 各 1 条 | 旧版 sign_str 含 body；比对尾部变化 |
| T10 | xy-ter-str 区分 | 检查 406 响应头 vs 请求头 | 确认 xy-ter-str=token（③），非 shield 输出 |

判定输出：T2+T3+T4 三选一即可给出 shield↔token 关系结论；T6/T8 决定能否升级为 A 级纯算。

## 7. 动态最小清单（不连设备，交 Lead/dynamic 执行）

目标：取 1–2 个请求的 `shield` 真值 + 同请求 `currentToken` + core 原始 std::string。**注意本机魔改 Frida agent 无 ObjC bridge**：不能用 `ObjC.classes`/`args[2].toString()`（v3/v4 capture 的 `y4_field.field=null`、`y4_hookfail what:"NSMutableURLRequest?"/"XYSSHandle?"` 即此因），必须走 `NativeFunction(objc_msgSend)` + `Memory.readUtf8String`。

```js
// 9.54 / 本机 iPhone X iOS 16.7.15；slide = 主二进制基址 - 0x100000000
const main = Process.mainModule.base;          // 静态基址 0x100000000 → 运行期 base
const slide = main.sub(ptr('0x100000000'));
const at = off => main.add(off - 0x100000000); // off = 静态 VA（0x100000000 基址）

const objc_msgSend = new NativeFunction(
  Module.getExportByName(null, 'objc_msgSend'), 'pointer', ['pointer','pointer']);
const sel_reg = new NativeFunction(
  Module.getExportByName(null, 'sel_registerName'), 'pointer', ['pointer']);
const utf8Sel = sel_reg(Memory.allocUtf8String('UTF8String'));
function strOf(obj, max=4096) {
  if (obj.isNull()) return null;
  const p = objc_msgSend(obj, utf8Sel);
  return p.isNull() ? null : Memory.readUtf8String(p, max);
}

// ① shield 值：hook 真实 IMP -[NSMutableURLRequest addValue:forHTTPHeaderField:]（y4_ready 实测 0x181c58174）
Interceptor.attach(ptr('0x181c58174'), {
  onEnter(args) {
    const field = strOf(args[3]);
    if (field === 'shield' || field === 'xy-common-params') {
      send({tag:'shield_hook', field, value: strOf(args[2]), req: strOf(objc_msgSend(args[0], sel_reg(Memory.allocUtf8String('URL'))))});
    }
  }
});
// ② 同请求 token：hook +[XYSSHandle currentToken]（静态 0x10006ea78 → 运行期 at(0x10006ea78)）
Interceptor.attach(at(0x10006ea78), {
  onLeave(r) { send({tag:'token_hook', value: strOf(r)}); }   // r = 返回 NSString*
});
// ③ core 原始 std::string：hook VM 0x10d79752c，save sret(x8)，leave 时转储 libc++ string 结构
//    （std::string 布局：long 模式 begin=*(void**)s, size=*(u64*)(s+8)；short 模式 size=b0>>1, data=s+1）
Interceptor.attach(at(0x10d79752c), {
  onEnter(args) { this.sret = this.context.x8; this.mode = args[0]; },
  onLeave(r) {
    const s = this.sret;
    const b0 = s.readU8();
    const out = {tag:'core_dump', mode: this.mode, head: s.readByteArray(32).slice(0), cands: []};
    try { // long
      const bp = s.readPointer(), sz = s.add(8).readU64().toNumber();
      if (!bp.isNull() && sz > 0 && sz < 4096) out.cands.push({kind:'long', size: sz, hex: bp.readByteArray(sz)});
    } catch (e) {}
    try { // short
      const sz = b0 >> 1;
      if (sz > 0 && sz < 24) out.cands.push({kind:'short', size: sz, hex: s.add(1).readByteArray(sz)});
    } catch (e) {}
    send(out);
  }
});
```

采集要求（1 次请求即可）：
1. 触发任意一个走 XYAPIRoute 的 API（能命中 addValue/reqAuthority 即行；406 也算，header 仍会生成）。
2. 记录 `shield_hook.field=shield` 的 value 全串（含长度）、同请求 `token_hook.value`、`core_dump.size/hex`。
3. 再发 1 个 body 不同的 POST 请求，重抓同样三项（用于 T5/T7 尾 16B 变化）。
4. 若 0x181c58174 在该机每次进程 ASLR 后偏移变化，用 `Module.findExportByName(null, 'objc_msgSend')` 方案改 hook app 内写入点：hook `0x10d79d1b0` 的调用目标 `0x10fc09880`（runtime = 静态 0x10fc09880 + slide），`args[0]=request, args[2]=value, args[3]=field`；或直接 hook 0x10ff1e0c0 派发桩（selector 已确认）。

## 8. 未解 / 边界

- **core 算法内容**（VM 0x10d79752c 语义）未还原：9.54 不能仅凭本文件做「shield 纯算」交付；若 T8 命中旧白盒 SDK 适配，可把旧 `shield_crypto.py` 作为候选实现做逐字节对拍。
- **9.54 header 实测长度/值** 未取得：v3/v4 capture（`capture/xhs954_xyter_spawn_20261109_0205.jsonl`、`capture/xhs954_xyter4_*.jsonl`）因无 ObjC bridge 深转换失败，`xy_ra_ret.ret_str`、`reqhdr.info`、`hdr_all.dict`、`y4_field.field` 全 null；`xy_err` 1625 条 `TypeError: cannot read property 'context' of undefined` 为 hook 脚本 bug，非算法证据。
- **`shield` 是否与 `xy-common-params` 联合签名**：静态见两者写入同层（§2.1 消费点），旧版 sign_str 含 xy-common-params；9.54 的具体签名原文待 T6/T8 确认。
- **token 生命周期/刷新**：server 下发写入点（XYSSAccountSskClient acceptResponse）与刷新条件未在本任务复验（既有文档判 ③；本文件只核 96B 值与透传链）。
- **XYSS 全局 last-value @0x114d1e370**（0x10d797514/0x10d797520）语义未拆：可能是跨请求缓存（若缓存 core 则 T5 仍成立需实测）。

## 9. 附录

### 9.1 关键锚点速查

| 项 | VA / 值 |
|---|---|
| reqAuthority 真身 | 0x10d77a288（thunk 0x10006eacc → 0x107c74a0c → 0x10d77a288；动态 hook 0x10006eacc） |
| core VM | 0x10d79752c（唯一 caller 0x10d77ad8c） |
| "XY" 前缀 CFString | 0x111bb7980（cstr 0x114d181f0，解码器 0x101b21144–0x101b2119c，唯一引用 0x10d77adfc） |
| reqAuthority 派发桩/selector | 0x10ff1e0c0；selref 0x1134f13d8 → `reqAuthorityWithHeaders:request:bodyData:` |
| shield 写入 | 0x10d79d1b0 `-[NSMutableURLRequest addValue:forHTTPHeaderField:]`（0x10fc09880） |
| 另一消费点 | 0x10e475110/0x10e475124（setObject:forKey: 写 shield、xy-common-params） |
| NSString 选择子桩 | stringWithCString:encoding: 0x1100c9d60；stringByAppendingString: 0x1100c9120；NSUTF8 编码值 4；NSString class 0x113597188 |
| currentToken thunk | 0x10006ea78 → 0x107c749c0 → 0x10d779ab8 → 0x107c749c4 → 0x101b1beb0 |
| keychain | svce com.xinying.kysvc.tk / acct xy_sc_sh_tk（96B）、xy_sc_sh_tk_k（UUID）、xy_sc_sh_ssk（32B） |
| SecItemCopyMatching | 全二进制唯一 BL：0x10d7fc094 |

### 9.2 复现/复核命令

```bash
python scripts/mua/dis95.py dis 0x10d77ad20 120
python scripts/mua/dis95.py dis 0x10d79d120 60
python scripts/mua/dis95.py dis 0x10d79752c 60
python artifacts/mua954/resolve_ptr.py 0x1134f13d8   # → reqAuthority selector
python artifacts/mua954/tag_stats.py capture/xhs954_xyter4_20261109_020924.jsonl
python artifacts/mua954/extract_xyter.py capture/xhs954_xyter4_20261109_020924.jsonl y4_field y4_ready y4_mem
python artifacts/mua954/scan_capture_shield.py        # 全 capture "shield" 字面扫描
```
