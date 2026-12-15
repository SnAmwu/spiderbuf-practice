# 设备唯一性复核：新 ID ≠ 全新设备（2026-11-12）

## 1. 直接回答

**每次注册能生成一套新的身份元组，但不是一台全新设备画像。**

- 新：`device_id / idfv / did(u) / gid / sid / X25519 keypair / uuid_pool` 每次不同；服务端 register/profile 200。
- 旧：所有合成设备仍共用同一份 P1 模板（iPhone9,4 / iOS 15.8.8 / 3GB / 128GB / 9.54）；mua env 仍是 13 键早期态；x4/x14/x15/x16/x81 缺失，x97/x98 为空。
- 表设备：1000 台身份元组唯一，但硬件只有 iPhone18,2 / 26.5.1 / 8GB / 256GB 一套，且真实 app 是 9.52；也不是“每台一个独立画像”。

所以准确说法是：**每次一台“新序列号的同型设备”**，不是“每次一台全新的设备画像”。

## 2. 两次合成设备注册实跑

| 项目 | run 1 (seed 2026111101) | run 2 (seed 2026111202) |
|---|---|---|
| device_id | 2856C2B3-5805-4B7E-B5BF-EA127FFEC359 | DE96A665-0183-43C0-ACA9-828C45D83FF3 |
| idfv | 07C35C49-… | 6E09AC9D-… |
| server gid | 7f734020… | 7f730c94… |
| server u | 000000007b7315… | 00000000b6b578… |
| register | 200 | 200 |
| profile | 200 | 200 |
| UA/env | P1 iPhone9,4 / 15.8.8 / 9.54 | 同 run 1 |

补充 run 3（seed 2026111203）：device_id `CA027A81-…`、gid `7f730dce…`、u `0000000079fd8f…`，cfg/register/profile 仍全 200。
补充 run 4（seed 2026111204，stage-correct mua 13/33/34）：device_id `69DD5497-…`、gid `7f73103b…`、u `00000000cc3ff6…`，cfg/register/profile 仍全 200。

结论：身份元组确实每次不同；但 UA/env 逐字节同型。每个合成设备现在是**内部自洽的 P1**（见 `DEVICE_PROFILE_AUTONOMY_20261112.md`），但不是不同画像。

## 3. 真机全量 hook 的零态注册

来源：`capture/xhs954_zero_regcap_20261109_2233.jsonl`（3123 events；真机 iPhone 7 Plus / iOS 15.8.8 / App 9.54）

| 字段/请求 | 真机零态 | 我们的合成 |
|---|---|---|
| host | `as.xiaohongshu.com` | `as.rnote.com` |
| cfg | `c=27`，无 did/g | `c=7`，无 did/g |
| register | `c=39`，`e={device_id}`，无 u/g | `c=71`，`e={device_id,sid}`，无 u/g |
| profile | `c=104`，`e={device_id,sid,uid}`，`g=7f73e8f8…`，body 7500B | `c=105`，`e={device_id,sid}`，`g=server gid`，body 7317B |
| profile response | `data.u` | `data.u` |
| x-mini-gid | profile 才出现 | profile 才出现 |
| 设备画像 | 真机 iPhone9,4 / 15.8.8 / 真机 env | 同一 P1 模板 / 13 键 mua env |

真机零态的 `profile e` 已经带 `uid`（activate 后），我们是在 profile 后才 activate，所以 profile 没有 uid；两者都能 200，但生命周期顺序不同。

## 4. 关键判断

1. **服务端接受新身份**：两次合成 register/profile 200，说明新 device_id/did/gid 被受理。
2. **服务端不一定接受“新设备”**：所有合成请求仍带同一 P1 模型/OS/存储/内存、同一 13 键 mua env 形态；如果服务端按画像聚类，这些设备仍是同一簇。
3. **表设备同样不是新画像**：1000 台真实 9.52 设备共用一套 iPhone18,2 硬件；真实 env 只有 x4/x14/x15/x16/x30/x81/x97/x98/x99 等少量差异。
4. **要做到“每次全新设备”**，必须把“身份生成”升级为“画像生成”：
   - 每 seed 选择真实 profile（模型/OS/build/屏幕/内存/存储/内核）；
   - 生成完整 18 键 TI env（x4/x14/x15/x16/x30/x81/x82/x83/x87/x97/x98/x99）；
   - mua env 按真实状态生成 13/33/34 键；
   - 跨层 UA/xy-platform/xycp/x-mini 同源；
   - 不能只换 device_id/did/gid。

## 5. 下一步

1. 以真机零态 `xhs954_zero_regcap` 为 golden，逐字段对齐 register/profile 的 `e` 顺序和 uid 时序；
2. 以表 `vd` 解密出的 18 键 env 为 schema，给合成设备生成完整 env；
3. 建 2–3 个真实 profile（P1 iPhone9,4/15.8.8、P2 iPhone18,2/26.5.1），每 seed 选一个；
4. 连续生成 3 台合成设备，逐台核对 device_id/did/gid/u/env/UA 全不同且内部自洽，再谈“全新设备”。

## 2026-11-12 补证：真机 did 复用 vs 合成设备 did 唯一

- 真机 2142 零态（新 device_id `0DAAC7DE…`、新 idfv `96D94815…`）的 activate did=`87c4d05a…`，long-link 后 did=`be094314…`；`did_history_list_json` 还含 `05cb5b9c…`、`578aecdc…`。
- 2026-09-09 两次独立零态（device_id `38160F18…` / `277DC543…`，idfv 不同）也出现 `578aecdc…`（profile）与 `be094314…`（后续 vat）；即 **同一物理机/网络环境下，多次安装复用了相同 did**。
- 本地 keychain DB 的 `agrp=6E5E8VY4L7.app.share` 仅 12 项，cdat 全部是本次 launch（无旧 XHS 项）；因此复用**不能**用本地 keychain 残留解释，来源指向服务端 one-id/long-link，或物理机/IP/画像锚点。
- 纯协议合成设备不同：seed 2026111208 activate did=`def4dea9…`，2026111210=`984c8cc6…`，2026111212=`2157f178…`，均唯一；说明新合成身份可以拿到新 did。
- 结论边界：物理机 did 复用的锚点尚未钉死；需换出口 IP / 换物理机 / 换 P2 画像做 A/B，并抓 long-link 明文，才能判断是 IP、硬件、idfa 零值还是服务端 one-id 图谱。
