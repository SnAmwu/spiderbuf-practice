# 设备画像自治修复与对齐（2026-11-12）

## 1. 原则

一台设备只能有一个画像，禁止把表设备、P1 模板、9.54 头、9.52 env 交叉拼接。

允许的两个画像：

| profile | 来源 | 机型/系统 | app | 用途 |
|---|---|---|---|---|
| P1 | 真机零态/`asrnote.Device` | iPhone9,4 / iOS 15.8.8 / 19H422 / Darwin 21.6.0 / 1080x1920 / 3GB / 128GB | 9.54/9540813 | 全合成分支 |
| P2 | 账号表 `vd` 真实 env | iPhone18,2 / iOS 26.5.1 / 23F81 / Darwin 25.0.0 / 1320x2868 / 8GB / 256GB | **9.52/9520815（表内真实）** | 表设备分支 |

表设备不允许再用 P1 的 register/profile env；合成设备不允许使用表 P2 的 x81/x99/gid。

## 2. 本轮修复

### P1 合成设备

- `Device.__init__` 默认写入 P1 `kw`：iOS 15.8.8 / 19H422 / Darwin 21.6.0 / app 9.54/9540813 / launch_id / ctr 17/9；
- `env_register` x25 固定 3144810496（3GB），不再每次随机；
- `env_profile` x67/x68/x69 与 register 同一组 uuid_pool[1..3]；
- `_decluster`：
  - x9 用 profile 的 Darwin 版本（21.6.0），不再写死 25.0.0；
  - x53/x72 共用同一个 preboot hash；
  - x92 TMPDIR 跟随 HOME 容器；
- `_headers` 每请求递增 `_hdr_n`，mua.c/s1 单调；`to_dict/from_dict` 持久化 `hdr_n`；
- 默认 UA 固定 P1 字符串，不再 None 回退。

### 表设备 P2

- `table_identity.make(..., real=True)` 默认使用解密后的 18 键真实 env；
- x1/x2 = 9.52/9520815，x81 = gid，x99 = 表内 16 位真值；
- UA/xy-platform-info/xycp version/build 全部跟随 `kw`（9.52）；
- `private_key/public_key/id_token/user_token` 从 fingerprint 读取；
- 增加 `kw.darwin_version`，x8/x9 同源。

### 请求层

- `full_launch.build_headers` 替换 sid/id_token/version/build，prelude 不再泄漏抓包 sid；
- `synth_login_flow.build_headers` 替换 UA/version/build，并在 vfc/check/login 后保存 `dev`，计数器不再每 stage 归零；
- `session_probe` 替换 UA，xycp/x-mini-gid 跟设备；
- `activate` 使用安装级 keypair，不再每次生成丢弃。

## 3. 离线断言

脚本：`scripts/pure_ops/device_profile_audit.py`

结果：

- P1 seed 1/2/3：PASS（UA、register/profile env、mua env、uuid_cross、preboot_cross、tmpdir、x99 全部一致）；
- P2 idx 703/704：PASS（9.52 UA、18 键 mua、x81=gid、x99 16 位、kw 版本一致）；
- 计数器：PASS，`(mua.c, s1) = (17,9) → (19,10) → (21,11) → (23,12)` 单调。

## 4. 当前边界

- P1 的 `mua_env` 已做 13/33/34 状态机：`env_mua("early"/"register"/"profile")`；模板来自真机 F 窗口解密；
- 新增 seed 2026111204 的 stage-correct 注册：cfg/register/profile 全 200（gid `7f73103b…`、u `00000000cc3ff6…`）；
- P2 的 register/profile 29/100 键模板仍是 P1 来源，表设备主路径只使用真实 mua env，不走 asrnote register/profile；
- x105 DeviceCheck、x47/x70/x73 仍是参考包/占位，不当作纯算；
- 真实设备每次新身份已验证（三次 register 200）；合成设备当前是**同一 P1 画像的不同身份**，不是不同画像；P2 只用于表设备真实行。

## 2026-11-12 更正：env 阶段与头家族

真机零态 2142（`docs/GOLDEN_ZERO_CHAIN_20261112.md`）对本文的修正：

1. `env_mua("register")` 的 33 键 env 只用于 **body `d`**；`x-mini-mua` 头在 cfg/update/register/activate 阶段仍是**早期 13 键族**（真机 blob 236），profile 阶段才是 34 键族（599）。把 33 键用于 register 的 `x-mini-mua` 会使 blob 变成 492，属于画像层不一致。
2. 真机有两套头家族：`as.xiaohongshu` 极简 CFNetwork UA + 无 shield；`www/edith` 富头 + shield + `x-legacy-did/xy-platform-info/xy-scene/X-Net-Core/Mode/X-raw-ptr`。update_device 若用极简头会 HTTP 200 + `result=-7`“版本过低”。
3. activate 的 `client_public_key_base64` 是 install 级 X25519 公钥，不等于 `mua.k`；`did`(32hex) 与 `u`(40hex) 分离。
4. 新实现 `scripts/pure_ops/device_golden_chain.py`：seed 2026111214 的 cfg/update/register/activate/gch/profile/prb 全业务 200（state `artifacts/synth/device_golden_2026111214.json`）；profile env 已补 `x80={"com.xingin.discover": gid}`。旧 `device_register_closure` 保留作历史对照。
