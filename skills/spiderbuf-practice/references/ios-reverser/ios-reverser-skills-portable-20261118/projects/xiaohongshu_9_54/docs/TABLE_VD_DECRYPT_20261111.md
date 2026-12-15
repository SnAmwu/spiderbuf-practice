# 账号表 `vd` 解密与真实设备 env 对比（2026-11-11）

## 1. 结论

**1000/1000 行全部解密成功。** 表内 `device.vd` 不是普通 token，而是每台设备的
18 键 TI/mua env 密文：

```
ss = X25519(device.fingerprint.private_key, PEER_PUB c9b68adc…63637)
pt = AES-128-CBC(key=ss[:16], iv=ss[16:], PKCS7(zlib(JSON)))
```

- 1000 行解出同一键集：`x0,x1,x2,x4,x14,x15,x16,x21,x30,x46,x81,x82,x83,x87,x296,x97,x98,x99`
- `x81 == fingerprint.gid`：**1000/1000**
- `x97 == hardware.mua_x97`：**1000/1000**
- `x98 == hardware.mua_x98`：**1000/1000**
- `x99 == hardware.mua_x99`：**1000/1000**
- `x1 == hardware.app_version`：**1000/1000，全部 9.52**
- `x2 == hardware.app_build`：**1000/1000，全部 9520815**

产物：[table_vd_env_1000.jsonl](../artifacts/synth/table_vd_env_1000.jsonl)  
工具：[table_vd_env.py](../scripts/pure_ops/table_vd_env.py)

## 2. 真实env示例（idx 0）

```json
{
 "x0": "com.xingin.discover",
 "x1": "9.52",
 "x2": "9520815",
 "x4": 1794099015336,
 "x14": 0.2397492,
 "x15": 1,
 "x16": 1,
 "x21": 1794179729276,
 "x30": 23,
 "x46": 1794179721003,
 "x81": "7f7437dfcca857417393c75cc619772ef3ce2628473598ef776db619",
 "x82": 1794179719562,
 "x83": 1794179706595,
 "x87": "eigcdp",
 "x296": "",
 "x97": "{\"s1\":\"0|0|0|0|0\",\"s4\":\"0|0|0|0\",\"d1\":\"158|103\",...}",
 "x98": "35",
 "x99": "0000001206113665"
}
```

## 3. 当前 `table_identity` 生成的 mua env 与真实值对比

对 1000 行逐行比较（`pure/table_identity.make(idx).env_mua()` vs 解密 env）：

| 字段 | 真实表值 | 当前生成 | 差异 |
|---|---|---|---|
| `x1` | 9.52 | 9.54 | 1000/1000 不同 |
| `x2` | 9520815 | 9540813 | 1000/1000 不同 |
| `x4` | 安装时间 ms | **缺失** | 1000/1000 |
| `x14/x15/x16` | 真实浮点/枚举 | **缺失** | 1000/1000 |
| `x81` | 真实 gid | **缺失** | 1000/1000 |
| `x30` | 真实 launch_count（18–40） | 1 | 1000/1000 不同 |
| `x46/x82/x83` | 真实时间戳 | 0 | 1000/1000 不同 |
| `x87` | eigcdp | ei | 1000/1000 不同 |
| `x99` | 16 位真实值 | 20 位随机值 | 1000/1000 不同 |

结论：**当前 table 路径不是“少量字段不齐”，而是整份 mua env 都被替换成了另一台设备的早期模板。**  
真实表设备的 18 键中，当前只保留了 x0/x21/x97/x98（x97/x98 还是 table overrides），
其余 14 个字段全部偏离；x99 又被 `env_mua()` 覆盖。

## 4. 更深一层的矛盾：表设备真实版本是 9.52，不是 9.54

- 1000/1000 行 `hardware.app_version=9.52`、`app_build=9520815`；
- 1000/1000 行 `vd` 解密 env 的 `x1/x2` 也是 `9.52/9520815`；
- 当前 `table_identity` 的 UA 硬编码 9.54/9540813，`full_launch`/`actions_probe` 模板也是 9.54；
- 也就是说：**表设备的真实客户端是 9.52，我们却用 9.54 的 UA/模板去操作它**。

这不是“设备身份表不真实”，而是**表内真实 device 信息与当前 9.54 请求层混用**。  
如果目标是复刻表设备的真实身份，必须二选一并全层一致：

1. **表设备按真实 9.52 走**：UA、xy-platform-info、xy-common-params 的 version/build、mua env x1/x2、模板版本全部 9.52/9520815；
2. **表设备升级到 9.54**：保留 did/idfv/gid/private_key/hardware 等设备材料，但 x1/x2、UA、模板统一改成 9.54/9540813，并承认不再是“原始真实 env”。

当前代码是第 3 种：**设备材料按表、协议版本按 9.54、mua env 又是 9.54 模板**，三层不一致。

## 5. 对“全新设备”的影响

- 账号表里的 1000 台是**真实 9.52 设备**，不是 9.54 新设备；
- 我们的新合成设备（seed 2026111101）是 **P1 9.54/iPhone9,4**，与表内 9.52 设备不是同一画像；
- 因此不能把表内解密的 env 直接贴到新合成设备上；应把它作为：
  - **表设备路径的真实 env 源**；
  - **9.54 新设备生成器的字段语义/取值范围参考**（x4/x14/x15/x16/x30/x81/x82/x83/x87/x99 等）。

## 6. 已落地的集成（2026-11-12）

- 新增 [pure/table_env.py](../pure/table_env.py)：表 `vd` → 18 键真实 env。
- [pure/table_identity.py](../pure/table_identity.py)：
  - `make(idx, real=True)` 已设为默认：使用解密出的 18 键 env、真实 x1/x2=9.52/9520815、真实 x81/gid、真实 16 位 x99；需要旧 9.54 模板层时显式 `real=False`；
  - 修正 `private_key/public_key/id_token/user_token` 从 `fingerprint` 取值；
  - `table["vd_env"]` 保存解密结果。
- [pure/asrnote.py](../pure/asrnote.py)：`env_mua()` 先写当前 x21、稳定 x99，再应用设备 overrides；表 x99 不再被 20 位随机值覆盖。
- 版本层：`session_probe`、`full_launch`、`synth_login_flow` 的 UA/xy-platform-info/xycp version/build 改为读 `dev.kw.app_version/app_build`；`full_launch` 同时替换模板 `sid`/`id_token`，不再泄漏抓包 sid。
- 离线验证（表 703，real=True）：
  - `env_mua` 18 键，x1/x2=9.52/9520815，x81=gid，x99=真实 16 位；
  - UA、xy-platform-info、xycp 三处 version/build 全部 9.52/9520815；
  - xycp sid 为设备自身 sid，gid/did 为表值。

## 6.1 只读烟测（2026-11-12）

用表 idx 694 的真实 18 键 env/9.52 UA/`x1/x2=9.52/9520815`，在同一设备身份上做一次
只读 `GET /api/sns/v3/user/me`：

- 状态：`artifacts/synth/actions_user_me_normal_990694.json`
- 结果：**HTTP 200 / code=0 / success=true**
- 请求头实际值：`build=9520815`、`version=9.52`、UA 9.52、真实 gid/did；
- 用该请求的 `x-mini-mua` 解密回 env：**18 键**，`x1=9.52`、`x2=9520815`、`x81=gid`、`x99=0000003991387330`；
- 没有发出 like/follow 等写请求。

这证明服务端接受表设备真实的 9.52 全层版本，不是只能接受当前 9.54 模板。

## 7. 下一步

1. 用一台表设备做一次只读 `user_me`/feed 烟测，确认服务端接受 9.52 全层版本；
2. 若接受，表设备默认切 `real=True`；若不接受，退回 9.54 全层版本，但不能再混用 9.52 mua env；
3. 新合成设备生成器按 18 键 schema 生成 x4/x14/x15/x16/x30/x81/x82/x83/x87/x99，而不是只写 13 键模板。
