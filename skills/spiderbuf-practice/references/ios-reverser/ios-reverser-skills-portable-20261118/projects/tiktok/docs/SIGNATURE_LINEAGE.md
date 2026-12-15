# TikTok 43.8.0 iOS 签名算法谱系（2026-10-09）

> 证据纪律：①=客户端可纯算（已逐字节验证）；②=客户端计算含随机源（结构钉死，随机合法）；③=服务端下发；oracle=真机实时产出（混合形态）；未验证写未知。
>
> **2026-10-15 口径**：现状以本文 §3 的 body 槽、§4、§5、§7、§7b、§8 与 `../README.md` 为准。旧 §8「G 提取为主线剩项」已过时，下文保留历史轮次，不覆盖该口径。

## 1. 生产者定位（实测链路）

```
TTNetworkManager.addSecurityFactorBlock   // ObjC 属性，签名 NSDictionary* (^)(NSURL*, NSDictionary*)
  └─ block invoke  @ file 0x1bec7678 / vm 0x2609f678（真实 arm64，非 VM tramp）
       ├─ url.absoluteString / length>=3 / lowercaseString / hasPrefix 检查
       ├─ params → C++ std::map（sub_25FE4D34 字符串构造、sub_26052E24 map 插入、sub_25FE5118/…F30 收尾）
       ├─ hasPrefix 分流（&stru_18B9B40 / &unk_61529C0 两个静态前缀）
       └─ sub_260945D0(out, 捕获ctx, 423, …, paramsMap)   ← 签名核入口（LTC VM 混淆：常量算址+BR X8）
            └─ 产出 X-Gorgon / X-Ladon / X-Argus / X-Khronos → setObject:forKey: 组装 NSDictionary 返回
```

- 同步调用约 1–2ms 返回，**不依赖网络连通/设备注册/登录态/注册墙 UI**。
- 捕获入口：`hooks/tk_oracle_block.js`（rpc: `sign(url, paramsJson)`）；常驻服务 `scripts/tk_oracle_server.py`。
- 检测边界：CFNetwork IMP 置换与 MusicallyCore 内联钩 → 自杀；libboringssl C 钩与 HWBP → 存活。memcpy 挂钩在当前魔改 agent 不可用（script destroyed）。

## 2. X-Khronos

- ① 纯算：epoch 秒（请求生成时刻）。oracle 输出与主机时钟一致（1791545452 ↔ 对拍时刻）。

## 3. X-Gorgon —— ① 纯算（已验收）

**公式**：

```
PT20  = MD5(query)[0:4] ‖ MD5(body)[0:4] ‖ 00 00 00 00 ‖ VER4 ‖ BE32(khronos)
CT20  = XG(PT20, CE0)                     // classic XG：initial→BA8→calculate，可逆（recover_pt 自检通过）
frame = "8404" ‖ CE0[7] ‖ CE0[3] ‖ CE0[1] ‖ CE0[6] ‖ CT20     // 26B / 52hex
CE0   = [05, pad_lo, 0x50, nonce_lo, 0x47, 0x1e, pad_hi, nonce_hi]
```

| 槽位 | 来源 | 算法/生命周期 | 单变量验证 |
|---|---|---|---|
| PT[0:4] | 派生 | MD5(query)[0:4]，query=URL `?` 后原样串 | oracle 逆推：PT[0:4]≡本地 MD5 前缀（8/8） |
| PT[4:8] | 派生 | 有 body 时 MD5(body)[0:4]；无 body 置零 | 2026-10-15：`verify_gorgon_pure.py` 对 `artifacts/oracle_pairs_20261009_193052.json` 为 8/8，全是空 body。有 body 分支仅有叙述 a28984d2，仓库无样本文件 |
| PT[8:12] | 静态常量 | 全零 | 全样本一致 |
| PT[12:16] | **静态常量（按构建变）** | 本机 oracle=`21030205`；需求样本源=`21090304` | 两组观察值；交付做成参数 |
| PT[16:20] | 本地生成 | BE32(khronos) | 与 X-Khronos 头同值 |
| nonce | 本地随机 | 2B 盐，每次不同 | 同 PT 不同 frame；固定 nonce 后逐字节一致 |
| pad | 静态/配置 | 观察值 `0000`（样本源）/`0080`（本机） | 默认 `0000` 合法（样本源即用） |

- 实现：`projects/tiktok/scripts/tk_sign_pure.py` → `x_gorgon(query, body=b'', khronos=None, nonce=None, pad=b'\x00\x00', ver4=VER4_SAMPLES)`。
- 验证：`scripts/verify_gorgon_pure.py` 对 `artifacts/oracle_pairs_20261009_193052.json` 为 **8/8**，样本全是空 body。有 body 分支仅有叙述 a28984d2，仓库无样本文件。
- 依赖：XG 核复用 `projects/dongchedi/scripts/sign_ios.py`（`_initial/_addr_ba8/_calculate`）。

## 4. X-Ladon —— khronos 通道破解 + body=G(rand4) 无请求依赖（R233→R245）

- **结构（R78 定案）**：`X-Ladon = LE(rand#4)(4B) ‖ hash32(32B)`；36B 载荷明文可直读（R173）。
- **★★★h32 全结构（R237/R243/R244；2026-10-13 R262-R267 真机理修正）**：
  ```
  h32 = PLAIN32 ⊕ KS32
  PLAIN32 = ascii(str(khronos)) ‖ b"-466012054-1233" ‖ 0x07×7   // 32B；466012054=install 常量
  KS32    = [U(seed), U²(seed)]     // U = LTC 定制 cipher 的逆块（cipher 前向/逆向 15/15 已验证）
  seed    = hex( md5(r4_raw ‖ b"1233")[8:16] )                  // 设备双签实证
  key(LADON cipher 实例) = 逐签 ASCII-hex（h32 匹配法已提取 3 组样本；派生式未匹定，见下）
  ```
  （旧记「h32[0:10]=G(r4)[0:10]⊕khronos、h32[10:32]=G(r4)[10:32]」为观测等价形式：其"G[0:10]"=KS[0:10]、"G[10:32]"=常量后缀⊕KS[10:32]——R262 设备现场 in=khronos-串、out=h32 直接锚定。）
- **★★熵源终版（R233/R241）**：每签 libc rand()×5（好路径；app 按 spawn 会话二模态选熵源，坏会话需重 spawn）；rand#4=第 4 次调用=X-Ladon 前缀；usec/mach/rand#1,2,3,5/URL 全不进 h32。R204 时间族归因修正。
- **★G 提取现状（2026-10-13 R268-R272 终局：①纯算已闭环）**：**X-Ladon 全离线公式**（设备实证——24/24 跨会话真值 + 表外任意 r4 3/3 + e2e 终章 200/err0/379B）：
  ```
  M = md5( r4_raw(LE 4B) ‖ b"1233" );  key = M[0:8].hex()(入 cipher 按 nibrev 存储形态);  seed = M[8:16].hex()
  KS32 = [U(seed), U²(seed)];  PLAIN32 = ascii(str(khronos)) ‖ b"-466012054-1233" ‖ 0x07×7
  h32 = PLAIN32 ⊕ KS32;  X-Ladon = base64( r4_raw ‖ h32 )
  ```
  终版实现 `scripts/tk_ladon_pure_final.py`（任意 r4+khronos，内置 24/24 自测）。R268 钉针对照实证 key=f(r4)（仅 rand#4 变、三签三 key）；两处形态假象已解（ctx key 的半字节反转存储、r246 记录的整数字形）。R237-R244 旧「G」= 本公式的观测等价视图（保留 `G_from_ks` 互操作）。`artifacts/tk_ladon_table.json` 在终版公式之后只留互操作。
- **★★★实用交付形态（R248 e2e 判官已过）**：`X-Ladon = b64( LE(r4*) ‖ [G(r4*)[0:10] XOR ascii(str(khronos))] ‖ G(r4*)[10:32] )`，(r4*, G(r4*)) 取自预采表（`artifacts/tk_ladon_table.json` **23 对在案**，R250 聚合+跨会话跨 khronos 校验）——**离线合成被真实服务端接受**（R1 与 R0 同 379B 业务响应；损毁对照被 Janus 拒 → 服务端验 h32 结构实证）。每对建议一次性使用；采集受好路径每 boot 配额限制（坏会话重 spawn 规则 + 重启重置）。离线签名器：`scripts/tk_sign_offline.py`（自测 19/19）。
- **★G 提取进展（R249 纠偏）**：Stalker 修正版（单 attach+transform VM 区）无死锁、签名正常；**但 145 块覆盖异常（signcore/b64enc/fin 零命中），成因未定**——"坏模式轻路径"为未验证推断；需好模式下阳性对照校准后重跑。ARX 核试喂终负。
- **下一步（R250+）**：Stalker 校准重跑 → G 指令级提取 / Argus 复用策略 e2e 判定。**【2026-10-15：此条已被 R262–R272 取代。】** Ladon ①以 `scripts/tk_ladon_pure_final.py` 为准；`artifacts/tk_ladon_table.json` 只留互操作。

## 4b. X-Argus 纯算链（2026-10-17 R345 闭合，v2）

`scripts/tk_argus_pure_v2.py`：frame(450B) → ks=SM3(SK‖LE32(rand2)‖SK) → fill_piece（设备 4/4+流级）→ T 环（倒读+递推）→ s1（Δ 相位常数=head8 字节；末字节材料位）→ s2=transform → 信封。**已知 3/3 + 未见 holdout 3/3 逐字节（644/644）**。材料：frame(27% 静态+会话 f5/f24+自由 f3/f16)+head8+tail18+t0/P/s1_last/r3tail4。逐轮证据 `docs/GOAL_ARGUS_PURE.md` R310-R345。

## 5. X-Argus —— 信封与给定材料重装已复跑；独立生成未成立（2026-10-15 再纠正）

2026-10-15：`scripts/tk_argus_pure_final.py` 自测 VERDICT ALL PASS（T2 旧 4/4、T3 新 18/18、holdout 3/3、T4 22/22、T5 pieces⊕state 195/195）。这是给定会话材料的重装。缺 pieces/head8/tail 时脚本拒绝造 token。从 (url, params, khronos) 独立生成未成立。

**现行公式**（与 `tk_argus_pure_final.py` 一致）：

```
X-Argus = b64( head2(2B) ‖ AES-128-CBC(K_argus, IV_argus, payload) )
payload  = rand3field(9B) ‖ S2 ‖ tail18(18B)
head2    = LE(rand#2)[0:2]                         # ①
wvar     = LE(rand#2)[2:4]                         # ①，在 tail18 内，不是独立②
tail18   = X ‖ wvar ‖ Y ‖ L                        # X/Y 仍属②
S2       = transform(head8 ‖ S1)，mask=[ff,ff,7f,fe]
head8    = untransform(s2)[0:8]                    # 逆变换终验，不是生成式
K_argus  = c60b435f00c0f9d0919bc78fef1d95c0
IV_argus = 7c02b86f5edcb8d4fd1dc342955b17e5
S1 公式（R69）: S1=[seed0,seed1]‖out[i]=pieces[i-2]−X[i]−1 (mod 256)，X[i]=rotl8(out[i-1],1)^out[i-2]^i
```

`untransform`：`n=len(s2)`，`out[j] = s2[n-1-j] XOR MASK[(n-1-j)&3]`，`MASK=[0xff,0xff,0x7f,0xfe]`，head8 取 `out[0:8]`。长度族 210/226/242B 由会话累积态决定，count 三档律已作废。旧切分「明文 240B = 9B + S2 213B + W-variant 2B + footer16」只描述某一族的历史写法，不再把 wvar 放进②。

- **①（信封 + 随机源位次）**：静态 K/IV、S2 变换、AES-128-CBC、b64；`head2 = LE(rand#2)[0:2]`；`wvar = LE(rand#2)[2:4]`（`wvar_of_rand2`）；`rand3field.rand3 = LE(rand#3)`。2026-10-12 `scripts/tk_argus_pure.py` 对 4 会话复验 4/4（061324/094134/122133s0/s1）仍是信封历史；终版是 `tk_argus_pure_final.py`。
- **②（仍未闭合）**：head8 生成式、state/装填、帧会话域、tail 的 X/Y。head8 与 s2 的逆变换已能对上（2026-10-15，`artifacts/vm_re/m1_runtime_closure/` 17 快照 / 10 会话，17/17），这不是从 rand 生成式，也不能用来离线铸造 token。
- **纠偏记录**：R78 曾声明"5/5 达标"——该 5 组会话材料未落盘、验收代码未固化（`tk_argus_pure.py` 长期停在 R56 版 1/4 且 verdict 假绿，R250 已修）。从任意请求输入独立生成 Argus 仍未成立。
- **R301 收官注记（2026-10-12，附录 A in `docs/ARGUS_ANALYSIS.md`）**：18 新签逐字节覆盖；长度三族由会话累积态决定，count=10 三族皆现；wvar 属①（`LE(rand#2)[2:4]`，21/21）；rand3field tail/长度族标记/tail18 不变式 22/22；`pieces=state⊕reverse(frame)`（195/195）。2026-10-15 起，仍属②的只留 head8 生成式、state/装填、帧会话域、tail X/Y。

## 5b. LTC 定制 AES 套件（R210-R222 全解，① 纯算）

- **轮函数 0x25FC68BC** = AES-128 T 表变体（init AddRoundKey + 9 T 表轮 + 末轮 S 盒+ShiftRows，big-endian 输出）——**前向 15/15 + 逆向 15/15 全通**（`scripts/tk_r213_enc_verify.py`/`tk_r213_dec_build.py`）。
- **密钥**：raw key `4b4c7621605ae35af560f52da9f4e6a8`；keysched 176B（含 node1 ctx 的 112B 静态 blob=扩展输出）——跨启动恒定三证。密钥扩展=0x25FC6128（自定义扩展表，运行期补丁）。
- **表**：自定义 S 盒+4 T 表（@0x4897000，**运行期补丁**：文件混淆态 8155/8192 字节不同，须用捕获值）；T 表混合系数={0b,0d,09,0e} 族，逆矩阵 GF 高斯消元已解。
- **服务派发器**：node0（0x2604870c）=4 路初始化（case0=keyexp）；node1（0x26048794）=4 路操作（**op0=ECB 批量加密**、op1=CBC 式解密、op2=AES-CTR、op3=OFB/CFB 流）。
- **本签用途**：op0 对**静态 256B blob**（运行期派生、跨启动恒定、文件内不存在）ECB 加密——**每签重算同一常量 256B**（请求/启动无关，与 h32 无关的硬证据）；blob 缓冲区=__DATA(0x34f4870)，内容源=0x164c8b130（机器 memcpy 实证）。

## 6. 第三方需求样本与本机 oracle 的差异

| 观察 | fans_url/send_message/需求两组 | 本机 oracle |
|---|---|---|
| VER4 | `21090304` | `21030205` |
| pad | `0000` | `0080` |
| 服务器验收 | （历史产出，未当轮复验） | follower/list：HTTP 200 / `bd-tt-error-code: 0`（见 §7）。`Tt-Ticket-Guard-Result: 0` 不能当验签通过 |

结论：同族算法，构建/配置常量有版本差；交付时 VER4/pad 参数化。

## 7. e2e 与服务端判官

只验收 follower/list 读接口。

- 网络：设备 WiFi 代理 → 主机 192.168.1.6:7892（Clash）→ 出海直连 TikTok；主机直连被 GFW 断（对照）。
- 历史 ①（全 oracle 四件套，同一读接口）：`scripts/tk_e2e_probe.py` → `artifacts/e2e_probe_20261009_205855.json`。
- r248（`artifacts/r248_e2e_reuse.json`）：R0 原装与 R1 合成 Ladon 都是 HTTP 200 + `bd-tt-error-code: 0` + 379B；R2 损毁 Ladon 仍 HTTP 200，Content-Length 0，`x-janus-mini-api-forward: Janus-Mini(fast)`，响应里没有 `bd-tt-error-code`。**`Tt-Ticket-Guard-Result: 0` 在 R2 被拒时仍为 0，不能当验签通过。**
- r272（`artifacts/r272_e2e_final_20261012_203306.json`）：纯算 Ladon + oracle 其余头，同构 379B 空列表。
- 请求预算纪律：同字节不重放；各轮 e2e 逐字节不同、单次发送。

## 7b. 身份锚点不要合并

三套 `device_id`、两套 IDFV 各有文件，不要合成一条身份。注入读回 ≠ 服务端入库；登录 UI 仍未采纳。2026-10-15 在 `projects/tiktok` 内 grep 全文后填写；未见的路径写「未见」。

| 值 | 出现文件 | 来源 |
|---|---|---|
| `7691981895026853384` | `artifacts/r272_e2e_final_20261012_203306.json`；`artifacts/e2e_probe_20261009_205855.json`；`artifacts/e2e_probe_20261009_205757.json`；`artifacts/e2e_probe_20261009_205718.json`；`artifacts/fans_url.json` | URL（follower/list 的 `device_id=`） |
| `7686832501034173966` | `account.json`；`docs/ACCOUNT_INJECT_LINEAGE_7571943621404066837.md`；`docs/VM_PROGRESS.md` | 注入（account.json 的 device JSON；注入文档写 keychain 读回） |
| `7694653513917302285` | `docs/VM_PROGRESS.md`；`docs/ARGUS_ANALYSIS.md`；`scripts/tk_argus_pure_final.py`；`artifacts/cstr_watch_20261010_124136.json` | 帧字段（前三处是 protobuf/帧叙述或脚本常量）。cstr_watch 里该串也出现在 URL query，与下一行 IDFV 同串 |
| `F295BDA5-B2B5-4177-9AE5-A522072620B4` | `artifacts/cstr_watch_20261010_124136.json`（URL query `idfv=`）。`artifacts/tk_ssl_full_20261009_183548.json` 与 `artifacts/tk_ssl_full_20261009_190515.json`：未见 | URL。口述「SSL 样本」没有单独样本文件 |
| `9CA83401-A2E6-409A-8BF4-0BAFFF75F56B` | `account.json`（device JSON 的 `idfv`）。注入文档只写截断 `9CA83401-…` | 注入材料。与 cstr_watch 那条 IDFV 不是同一值 |

## 8. 下一步（2026-10-15 纠正）

2026-10-12 把「X-Ladon G 提取」列为主线剩项的排序已过时，已被 R262–R272 取代。删去该主线。

现状剩项（未闭合）：

1. **Argus 从请求输入独立生成仍未闭合**。信封与给定会话材料的重装已复跑。装填单字节与 32B keystream 已闭（见下方最新一节）；帧、head8 生成式、tail X/Y 仍开。
2. **设备注册 16 面未做。**
3. **登录 UI 未采纳。**
4. **X-Cylons 无金样本。**

App Attest / DeviceCheck / Secure Enclave 的服务端强制保持未知。

### 本轮离线尝试（2026-10-15）

未交付纯算 Argus。没有拿未见 token 做逐字节 holdout。`scripts/tk_argus_pure_final.py` 的 `fill_piece` 只收了装填环的单字节；`sign_argus` 仍拒绝在缺 pieces/head8/tail 时造 token。T0–T8 自测通过不表示从 query 能算出 X-Argus。

试了什么：用 `artifacts/r70_optrace.txt` 相邻 `0x22` 的寄存器差分，对照 handler 反汇编（SHL32 `0x25FF4960`、LSR32 `0x25FF471C`、op `0x05` 的 AND `0x25FF95BC`）。闭式是

```
t0 = (a<<6) | (a>>2)
t3 = ~((t0 + A) ^ B)          # 32 位
X  = (t3 & 0xF8) >> 3
out = ~((((t3<<5) | X) + B) ^ A) & 0xff
```

`a` 是帧的顺序字节，`A = desc32[(4k) mod 32]`，`B = desc32[(4k+1) mod 32]`。同一条 r70 迹 197/197 与写出字节一致。

被这组样本否定的公式，不要再试：

- `t0 = (a<<6) | 0x20` 把 `0x20` 当常量。r70 上只有 3/197。它只在 `a>>2 == 0x20` 时和闭式重合（文档里的 k=4 例子 `a=0x82` 就是这种巧合）。
- H29 散文写的 LSR 移位数 `(b26_22 & 0x1e) | bit22`。词 `0x10421822` 上这个式子得到移位 1，迹上是移位 3。与 `h48_m1_replay.py` 已校准的 `(bits[31:27] & 0x1e) | bit22` 一致，源寄存器是 `bits[16:12]`。
- `X = a>>3`、计数器、desc 单字节、与 Ladon h32/KS/r4 的复合。A.7 已全负；本轮 X 由 `t3` 决定，不走这些候选。
- `desc32` 或帧内嵌等于 `SM3(query)`、`SM3(空)`、`SM3(sign_key)`、`SM3(query ‖ khronos 的 ASCII)`、`SM3("1233-466012054")`、`SM3("v05.02.03-ov-iOS")`。061324 重放帧与 `desc32=6948a4ec…5f29` 都对不上，这些摘要也不出现在帧字节里。
- 在 061324 重放帧 220B 里搜索 khronos `1791584032`、rand#2 `0x111077db`、rand#3 `0x502cd39d` 的 LE32 与 BE32，偏移都是 -1。

还缺的字段：

- 帧。061324 重放帧里能直接看见的 ASCII 是 `1233`、`466012054`、`v05.02.03-ov-iOS`、`7694653513917302285`。khronos 不在帧里。随签变化的会话域和 32B 描述符没有从 query/body/khronos 推出的规则。这条样本的 query 只有 `aid=1233&count=10`，没有 body，做不了单变量。
- `desc32`。它是描述符解密 pass 的输出，material 与滚动 state32 没有闭式。
- pieces 两端。闭式对 061324 重放 S1 反解出的 195B 是 193/195，失配下标只有 `0` 和 `194`。尾声 `0x12714b270` 会回读缓冲端点再写；观察到的回写低字节 `~(0x75^0xf6)=0x7c` 也不等于 token 反解的 `pieces[194]=0x81`。197 次装填输出不是最终 pieces。
- head8 生成式、tail 的 X/Y。pieces 还不是请求的函数，这两项本轮没有做。

### 本轮离线尝试（2026-10-15 续，pieces 尾声与 desc32）

未交付纯算 Argus。没有新的未见 token holdout。没有连接设备，没有改进程、Keychain 或 session。`sign_argus` 仍拒绝在缺 pieces/head8/tail 时造 token。README 未改。

**pieces 两端。** 197 次装填的写出顺序是地址 `0x220001454` 递减到 `0x220001390`。把这 197 个字节按地址排成 `buf`，`tk_r260_pieces.s1_transform_full(buf)` 与 061324 重放 `S1_197` 逐字节相同，197/197。这是同一条 r70 迹，只能当对照。`r45_optrace.txt`、`r45c_optrace.txt`、`r35_optrace.txt`、`optrace_regs_fixed.txt`、`hijack_trace2.txt` 的 197 次装填写出与 r70 是同一串（sha256 前 12 位 `e9d99dea9610`），没有第二条独立迹。

`0x12714b270` 起是 S1 机器的 prologue，不是把装填字节改成 token 反解 pieces 的第二套公式。它读 `buf[196]=0x75`、`buf[195]=0xf6`、`buf[0]=0xfe`、`buf[1]=0x97`：

```
t   = ~(buf[196] ^ buf[195])          # 低字节 0x7c
out[0] = (t + buf[0]) & 0xff          # 0x7a，随后 epilogue 再写成最终 S1[0]=0x05
out[1] = ((out[0] ^ buf[196] ^ 0xfe) + buf[1]) & 0xff   # 0x88，一直留到最终 S1[1]
```

epilogue 另写 `S1[196] = S1[195] ^ buf[196]`，再按整段校验改 `S1[0]`。`pieces_from_s1` 用最终 S1 反解，所以只在下标 0 与 194 和装填切片 `buf[2:197]` 不同：装填是 `0xed` / `0x75`，反解是 `0x9a` / `0x81`。`0x7c` 是 prologue 的 NOR 低字节。`r78_truth_pieces` 的两端与装填切片相同（`0xed`、`0x75`），中间只对齐 100/195，那是重放帧和设备帧的差，不能当第二条迹。

被这轮否定，不要再试：

- 把 `~(0x75 ^ 0xf6)=0x7c` 当成 `pieces[194]` 的回写。迹上的 `0x7c` 进入 `out[0]`。
- 把 `pieces_from_s1` 的 `0x9a` / `0x81` 当成装填必须改成的目标字节。它们是最终 S1 被 epilogue 改写 `S1[0]` 和 `S1[196]` 之后的反解。

**desc32。** 旧称「描述符解密 pass」的 243 次循环（`0x12713e438`–`0x12713e490`）在 r70 上每次 XOR 右操作数都是栈槽 `0x16e0c6880` 的常数 `0x02`，243/243。`out = material ^ 0x02`，材料从 `0x220001182` 递减读到 `0x220001090`。输出头是 `08c8a480…`，正文含 `mssdk`、`466012054`、`1233`、bundle id、`common_key`、`sign_key`。这不是装填在读的 32B。装填只读 `0x2200011a0` 上 `(4k) mod 32` 与 `(4k+1) mod 32` 共 16 个下标，首值 `69 48 … 99 ad`，与快照里的 `6948a4ec99ad3442bfb90d1671165fc626bbdbe837aa0294f110941d61915f29` 对齐；下标 2、3、6、7 及之后每隔 4 字节的一对，这条迹没有读。`r69b_writes_bydisp.json` 对 `0x2200011a0` 只模拟写出一次 `0x08`，没有写出 `0x69`。装填自己的 LD 是 `0x69`。滚动 state32 在这 243 次里没有出现。

还缺的那一个字段：装填用的 32B keystream（`6948a4ec…5f29`）的生产者和输入。字符串描述符的 `^ 0x02` 已经对上这条迹，但它不是这 32B。没有它，帧也不能从 query/body/khronos 收成纯函数。head8 生成式和 tail 的 X/Y 本轮没有做。

### 本轮离线尝试（2026-10-15 续，keystream 生产者）

未交付纯算 Argus。没有拿未见 token 做逐字节 holdout。`sign_argus` 仍拒绝在缺 pieces/head8/tail 时造 token。README 未改。没有连接设备，没有改 Keychain 或 session。

**写日志缺口。** `replay_used_20261010_061324` 里没有页 `0x220001000`，所以早先「快照已是 0x69」不成立。离线重放的写监视看到三段顺序：`0x1dc6f8d00` 把该窗清零；VM `strb` `0x25ffc4dc`（字节码 `0x12713e488`）按 `material ^ 0x02` 写入 `08 c8 a4 80 …`，243 字节从 `0x2200011a0` 起，这就是写日志里的 `0x08`，地址公式与 handler `0x25ffc4dc` 的 `strb w11, [x10, x9]` 一致；随后 libsystem memmove 小块循环 `0x1dc6f8a48` 把栈上 32B 盖回去。装填 LD 的 `0x69` 是这次覆盖之后的值。写日志只跑了 VM store，没有记这次 memmove，所以看起来像「只写过 0x08」。

**生产者。** memmove 的调用方是 `0x25fe4a84`（缓冲构造，`bl 0x274f9e90`），源是栈 `0x16e0c7648`，长度 `0x20`。这 32B 由 `0x260ceec0` 的 SM3 final 包装写出：`0x260cf040` 吃入 68B，`0x260ceef0` 起把上下文里 8 个字按字节交换写到输出。68B 是 `sign_key ‖ LE32(rand#2) ‖ sign_key`。`db771011` 就是 061324 的 `rand#2 = 0x111077db` 的小端，不是另一把常量密钥。

```
fill_keystream(rand2) = SM3(sign_key ‖ rand2.to_bytes(4, 'little') ‖ sign_key)
```

`sign_key` 仍是版本常量 `b82dc679…5c2433`。函数在 `scripts/tk_argus_pure_final.py`。

对拍：

- 061324（发现样本）`rand#2 = 0x111077db`，32/32 = `6948a4ec99ad3442bfb90d1671165fc626bbdbe837aa0294f110941d61915f29`。
- 061634（未见 holdout）`rand#2` 只从该快照 randlog 读取，为 `0x0d4c84f4`；`0x260ceef0` 的 swizzle 写出 32/32 = `e693bf2cfde18dd30dbfc926645f9bd8172b1d9413feb8077c1a434ddaa8dc84`。同一条 SM3 更新的 68B 输入中部 4B 也是 `f4844c0d`。

被这轮否定，不要再试：把字符串描述符解密的输出当成这 32B；把 `SM3(sign_key)` 单独当成这 32B（68B 里还夹着本签 `rand#2`）。

帧、head8 生成式、tail 的 X/Y 本轮没有做。没有这三项，仍然不能从 query 收成纯算 token。

### 本轮离线尝试（2026-10-15 续，031920 帧对 S1）

未交付纯算 Argus。`frame 字节 + rand#2 → S1/pieces` 在这条未见签上没有整段逐字节成立，所以没有新增函数。`sign_argus` 仍拒绝在缺帧字节时造 token。README 未改。排法沿用已成立的 061324 对照（写出逆序成 buf，再 `s1_transform_full`），不把那条 197/197 当新发现。

材料：`replay_snap_20261010_031920.json` 的 leave 页 `0x283bbb000`，帧在 `0x283bbb4dd`，191 字节，sha256 前 16 位 `3b57acb2a52ef1ff`。rand#2 只从该快照 randlog 的第二次 `rand` 读取，为 `0x5c935de0`。同条 `X-Argus` raw 226，head2=`e05d`、wvar=`935c`，与 `LE32(0x5c935de0)` 一致。`parse_argus` 得 S1 189、pieces 187。帧本身能解析完 191/191，比 061324 多的字段只有 f7=`3a0634332e382e30`（`43.8.0`，8 字节）。

每个帧字节一次 `fill_piece`，keystream 下标仍是 `(4k) mod 32` 与 `(4k+1) mod 32`。得到 buf 191、`s1_transform_full` 191、`pieces_from_s1` 189。

与 token 的等长比较（第一处差异都在下标 0）：

| 对齐 | 相等 | 第一处 |
|---|---|---|
| S1 去尾 2（`s1[0:189]`） | 4/189 | `a2` ≠ `45` |
| S1 去首 2（`s1[2:]`） | 1/189 | `d6` ≠ `45` |
| S1 去首尾各 1 | 1/189 | `ed` ≠ `45` |
| pieces 去尾 2 | 0/187 | `52` ≠ `be` |
| pieces 去首 2 | 1/187 | `b5` ≠ `be` |
| pieces 去首尾各 1 | 2/187 | `92` ≠ `be` |
| 帧去首 2 再装填的 S1 | 1/189 | `ec` ≠ `45` |
| 帧去尾 2 再装填的 S1 | 0/189 | `2e` ≠ `45` |
| 帧去首尾各 1 再装填的 S1 | 0/189 | `81` ≠ `45` |
| 去掉首个 protobuf tag `0x22` 后再装填，S1 长 190，按 token S1 全覆盖 | 0/189 | `d5` ≠ `45` |
| 去掉全部字段 key，余 159，再装填后对 token S1 滑动 | 4/159 | 重叠一起就不等（off=-13，token 下标 13） |
| 只留与 061324 相同的字段（去掉 f7，183 字节）再装填的 S1 | 3/183 | `d6` ≠ `45` |

S1 对 token S1 的最佳全覆盖滑动就是去尾 2 的 **4/189**，第一处下标 0。pieces 的最佳全覆盖滑动是 **2/187**（off=1），第一处也在下标 0。没有 189/189 或 187/187。holdout 不通过。整段帧字节仍不是 query 的函数。

离线被否定后只做了一次取证，没有拿到新签字节。usbmux 上的 UDID 是 `RETIRED_DEVICE_UDID`，已有 relay 的命令行是该 UDID 的 `relay 27045 27045`。`com.zhiliaoapp.musically` 已在跑，PID 76559。远端前台快照是空的。`attach(76559)` 立刻失败：`NotSupportedError: unexpected error while resuming process: (os/kern) failure`。随后 `resume(76559)` 返回，进程仍是 76559。没有第二次 attach，没有 uiopen，没有新的 `a_k` / 帧 / S1。因此没有新签对拍，也没有新增函数。

### 本轮活体尝试（2026-10-16，新设备 R310）

未交付纯算 Argus。M1–M4 全开。换设备后重建活体通道（细节与档案见 `NEWDEV_IPHONEX.md`），首次在**可控输入**下拿到活签名，净收益是把"缺材料"换成"缺生成式"：

- 活机复核 ① 律 6/6（`head2=LE(rand#2)[:2]`、`wvar=LE(rand#2)[2:4]`、`rand3field`），`L=16-|X|` 外推到 `L=1/13/16` 成立。
- **新长度族**：raw 466/482B、pieces 427/443（旧族 210/226/242 与 171/187/203，步长仍 16）⇒ 长度律训练集从 3 点扩到 5 点。
- 密算核入口（`+0x260D5C54`）`x1` = **query ASCII 原文**（`aid=1233&count=10`+`80`填充），同 query 连签其 state/输出恒定 ⇒ 该核只吃 query；输出与 `f14=72 06‖SM3(query)[:6]` 口径吻合。
- **head8 结构**（|X|=0 族 4 样本）：`[b0,b1,c,d] ‖ [b0',b1',c,d]`，后两字节双写；`b0: a8→00`、`b1` 按样本 `^0x80`（旧族样本同型）。这是"W4 双写"的具体形态，M1 生成式仍未得。
- 否定：帧/pieces **不在**密算核 x0/x1/sp 邻近 ±16–32KB 窗口内（窗口转储只见到 query 拷贝）⇒ M2/M3 直取要另找锚点；`scanheap`（hex 串全 rw- 扫描）过重，会触发 `cpu_resource`/`wakeups_resource` 报告，后续改字节搜索。

## 9. 已证死路清单（勿重复，2026-10-12 归档）

> 归因口径：每条=一轮以上受控实验 + 阴性/封堵证据；重开需新证据类型，不得以"再试一次"为由。

| # | 死路 | 证据 | 处置 |
|---|---|---|---|
| 1 | unicorn 全机/合成回放贯通 h32 | fin 后链 CFF 块系统性 +2 漂移，设备字节==文件字节已排除补丁（R195/R198/R223 终定） | 不再重试；回放仅用于已证段（node0→op0 16/16） |
| 2 | 构造电池拟合 G/h32 | R219 四件套材料 673 组合×15 样本=0；R236/R238 body 电池 364 构造×6-10 点=0；R244 v6 168 组合=0；键名常量/十进制编码/HMAC 全负 | 勿再盲试教科书哈希族 |
| 3 | ARX 核试喂 G | 4 框架（state/key 填充）×3 对齐全负，输出对输入直通无混合（R246） | G 与 argus ARX 核无关 |
| 4 | MRS 定时器直读假说 | MusicallyCore 全文件 0 命中（cntvct/cntpct 族编码扫描，R233） | 已排除 |
| 5 | 静态 xref 找随机源调用者 | arc4random/gettimeofday 等桩 0 xref（CFF 计算寻址，R234） | 静态 xref 不可用 |
| 6 | replace-on-stub 钉死 | crippled agent 对 stub（adrp+ldr+br）`unable to intercept`（R233） | 用 attach 到函数本体 + onLeave 改值 |
| 7 | disarm→re-arm 同会话 | 不生效且积累致死（script destroyed，R233） | 每会话仅一次 arming |
| 8 | time+arc4/getentropy 7 钩组合 | script destroyed（R233-D） | 分开武装 |
| 9 | 时间钩 + VM 钩组合 | script destroyed（R215/R219 两次实证） | 摘除 |
| 10 | memcpy / CFF 中核 Interceptor 路点钩 | tramp 破坏 x16/x17 → 自杀/access violation（R6） | 不用 |
| 11 | CFNetwork IMP 置换 | 3.5s 自杀 | 不用 |
| 12 | RPC 线程 HWBP / NativeCallback | crippled runtime 不处理异常（R6） | 仅 app 线程 HWBP |
| 13 | 载荷槽 freelist 监视 | 8 签 8 槽零复用，多址监视不可行（R216/R217） | 记录已终证 |
| 14 | str/字母表区读 WP | 编码器不读该区（R173）；cell+0x34 读=串复位噪声 | 不用 |
| 15 | Stalker in-sign 重入 follow | RPC 线程自追踪死锁（R245） | 已由单次 attach 版替代（r247） |
| 16 | H(h32) 帧分析（D(h32)） | 帧全随机，h32 非该密钥 AES 帧加密（R215） | 已排除 |
| 17 | getter 真实身份直调 | 0x25ffd170=单例访问器（R223）；fn 参数=f(签名核态) | 不可合成 |
