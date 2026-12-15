# 小红书签名字段规律（离线样本分析）

来源：`capture/requests.jsonl`（81~82 条已签名请求）+ `binary_analysis/bt2.json`。
纯离线分析，未碰设备/网络/frida。骨架：`scripts/repro_fields.py`（自测 byte-exact 通过）。

## 三分类清单

| 字段 | 分类 | 说明 |
|---|---|---|
| xy-common-params 设备指纹段 | ② 设备指纹（一次采） | app_id/project_id/build/version/channel/deviceId/device_model/did/平台语言时区等 全程恒定 |
| xy-common-params launch_id / sid / gid | ② 会话级（每次启动刷新） | 单次 launch 内恒定；gid 会轮换（也作 `x-mini-gid` 头出现） |
| xy-common-params t | ③ 时间 | unix 秒，= floor(mua.m/1000) |
| xy-common-params lang（可选） | ② 配置 | 部分接口才带（如 `lang=zh-Hans`）；key 集不固定 |
| mua.a/v/p/i | ② 配置常量 | a=ECFAAF02, v=2.2.27, p=i, i=2 全程恒定 |
| mua.k/s/u | ② 设备密钥材料 | k=64hex 设备key, s=32hex, u=40hex 安装id 全程恒定 |
| mua.c | ③ 计数器 | int，起始 1，会话内单调，主步长 +2 |
| mua.m | ③ 时间 | 毫秒字符串，跟随墙钟 |
| mua.n | ③ 随机 nonce | 16 随机字节 → 32 hex |
| mua.o | ①? 每请求随机 | 22 字符 b64url(16B)，每次全变，疑似喂 cipher 的 IV（待确认语义） |
| **mua 尾部密文** | **① 待逆（白盒）** | AES 块对齐 blob，384/400/432B（全 %16==0），随请求体增长 |
| x-mini-s1 counter | ③ 计数器 | bytes[0:2] 大端，起始 1，会话内单调，主步长 +1 |
| x-mini-s1 magic | 常量 | bytes[2:6] == `00 00 00 01` |
| **x-mini-s1 payload** | **① 待逆（白盒）** | bytes[6:]，62B 变体里 56B，opaque 密文/MAC |
| **x-mini-sig / x-mini-nsig** | **① 待逆（另一路静态）** | 各 64hex(32B)，每次全变；本任务范围外，仅留桩 |

- **① 客户端算（待逆）**：mua 尾部密文、s1 payload、sig、nsig（，及 mua.o 语义确认）。
- **② 设备/会话指纹（从样本提取即可复用）**：xy 设备段、launch_id/sid/gid、mua.k/s/u/a/v/p/i。
- **③ 计数/时间（运行时可复现）**：xy.t、mua.c/m/n、s1 counter。

## x-mini-mua 结构

`base64url(JSON) + "." + base64url(cipher) + "."`（每条正好 2 个 `.`，JWT 式三段，末段空）。

- base64url 用 `-`/`_` 字母表，`.` 是段分隔符（**非** 标准 base64；`binascii` 非严格模式会静默丢弃 `-_.` 产生垃圾，必须先按 `.` 切段再各自 b64url 解）。
- JSON：紧凑无空格 + key 按 ASCII 字母序 → `json.dumps(d, separators=(',',':'), sort_keys=True)` 可 **byte-exact** 还原。
- key 集（81/82 条）：`a c i k m n o p s u v`；1 条短样本缺 `i m n o`（仅 `a c k p s u v`，疑非业务请求）。
- 统计（82 条）：c∈[1,166] 主步长 +2；m 全 13 位毫秒串、跟随墙钟；n∈{32,0} 长度、字符集 `0-9a-f`；cipher 长度 {384:42, 432:30, 400:10} 全 %16==0；a/v/k/s/u/p 各 distinct=1；o distinct=82（每请求变）；i∈{2,null}。

## x-mini-s1 结构

`base64( counter(2B 大端) + 00 00 00 01 + payload )`。

- 本次抓包 81 条全为 62B（payload 56B）。任务提示的 45B 变体本包未出现（若有则 payload 39B）。
- counter 首 20：1,3,4,5,6,7,2,8,9,11,12,16,14,10,15,18,19,17,25,22 → 主步长 +1（负差为抓包异步乱序所致）。
- 样例 full hex：`0001 00000001 1145b9bc908db880eca7d3d5458ab6c02065ab4ee4f7cbccbb5a2acb7ac1023ac9674ada0b2ca029ddd31adf55083aae809fa267152747fa`。

## xy-common-params 结构

明文 `k=v` 按 **ASCII 字母序** 排序后 `&` 连接。key 集不固定：核心 ~25 键恒定，部分接口加可选键（如 `lang`）。还原规则=对给定键值对排序拼接（骄本已 byte-exact 验证，含 26 键带 lang 的样本）。

- 恒定（②）：SUE app_id auto_trans build channel data_ctry deviceId device_model did dlang fid holder_ctry identifier_flag is_mac mlanguage overseas_channel platform project_id tz uis version。
- 会话级（②，每 launch 刷新）：launch_id、sid（`session.<digits>`）、gid（轮换，56hex）。
- 时间（③）：t（unix 秒）。

## 计数器/耦合说明

mua.c 与 s1 counter 是**同一会话生命周期内的两个独立自增计数**（c 主步长 +2，s1 主步长 +1），确切步长与相互耦合是客户端内部状态；抓包为异步完成，原始顺序里出现负差属正常。复现时各建一个会话单调计数器即可，重启（新 launch）归 1。

## 待逆白盒点（① TODO）

1. **mua 尾部密文** `encrypt_mua_payload()`：AES 块对齐，随请求体增长；疑 o=IV、k=密钥材料，n/m/c 参与。走 bt2.json 中 x-mini-mua 回溯帧（discover 模块 off `0x845bc/0x84548/0x84420/0x84370/0x84030` 调用链）逆向。
2. **s1 payload** `build_s1_payload()`：56B opaque 密文/MAC，键控于设备材料+counter。
3. **x-mini-sig / nsig** `compute_sig()/compute_nsig()`：64hex 白盒 hash，另一路静态还原，本任务仅留桩。
4. **mua.o 语义**：确认是否为该 cipher 的 IV/salt。

## 骨架用法

`python scripts/repro_fields.py` 跑自测（xy-common-params 与 mua JSON 段均 byte-exact 通过，s1 框架校验通过）。可复现字段全部实现；① 密文部分抛 `NotImplementedError` 待白盒填入。
