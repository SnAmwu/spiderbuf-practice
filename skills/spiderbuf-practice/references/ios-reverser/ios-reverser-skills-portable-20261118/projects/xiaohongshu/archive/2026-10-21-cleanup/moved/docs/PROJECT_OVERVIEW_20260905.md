# 小红书项目全面梳理 (2026-09-05)

## 一、项目目标
**纯算纯协议**(零设备、零Frida依赖、纯Python)打通小红书 iOS 客户端全链路:
1. ✅ 设备注册 (activate)
2. ✅ 短信验证码发送 (vfc_code)
3. ✅ 手机验证码登录 (login/code → user_token/secure_session)
4. 🔶 资料修改 (昵称/性别/生日/头像) — KV 结构已破, 终验待验证码
5. ⬜ 内容消费 (homefeed 等读接口 — 已通过但非本目标重点)

## 二、当前突破状态

### 已完全打通(纯协议可批量)
| 环节 | 接口 | 状态 |
|------|------|------|
| 设备注册 | bootstrap: cfg→register→profile→edith→authority→cold_start | ✅ 200/0 |
| 盾获取 | activate 406 → Xy-Ter-Str(mint) → activate 200 | ✅ |
| 短信发送 | GET vfc_code?phone&type=login&zone | ✅ 200/0 |
| 短信校验 | GET check_code → mobile_token | ✅ |
| 登录 | POST login/code {mobile_token,...} → user_token/session | ✅ |

### 资料修改 — 本周重大突破
| 发现 | 详情 |
|------|------|
| **KV body 结构** ★ | `user/info` 和 `pre_save` 的 body 是 `[{"key":"nickname","value":"xx"},...]` 列表,**不是 dict**! |
| 游客号实证 | KV 结构 + 游客会话 → **-9128「请先绑定手机或实名」** = 接口通了(非 -103 违规) |
| 之前 -103 根因 | body 用了 `{nickname:...}` dict 格式 → 网关判违规 |
| 终验脚本 | `scripts/profile_kv_final.py` 就绪, 等验证码 |

### 头像链(已白盒, 待实现)
```
1. GET  /api/media/v1/upload/permit?bid=23&scene=avatar
2. POST ros-upload.xiaohongshu.com/avatar/<key>?uploads       (init)
3. PUT  ros-upload/...?partNumber=1&uploadId=...              (分片1)
4. PUT  ros-upload/...?partNumber=2&uploadId=...              (分片2)
5. POST ros-upload/...?uploadId=...                           (complete)
6. POST /api/sns/v2/user/info/predit
7. POST /api/sns/v2/user/info/pre_save
8. POST /api/sns/v2/user/info   (KV: key=image, value=CDN地址)
```
实现脚本: `scripts/avatar_upload.py` (permit 需登录态)

## 三、签名/加密体系(全纯算)
| 组件 | 文件 | 说明 |
|------|------|------|
| x-mini-sig/nsig/s1/mua/gid | `scripts/xhs_sign.py` | GF(2^8) 线性映射, EPOC 派生, SDK 2.2.37 |
| xy-common-params | `scripts/forge_fingerprint.py build_xy()` | 31字段, 含 active_ctry/did/id_token/lang |
| shield | `scripts/shield_crypto.py` | hmac_token(Xy-Ter-Str) + build_sign_str |
| 设备指纹 | `scripts/forge97.py` | 97字段全伪造, 越狱隐藏 |
| KV seed | `scripts/build_seed.py` | did 替换 + CRC 重算 |

## 四、关键参数(2026-09-05 版)
- **SDK_VER** = "2.2.37"
- **BUILD** = "9452801"
- **version** = "9.45.2"
- **active_ctry** = "CN"
- **UA** = "discover/9452801 CFNetwork/1335.0.3.4 Darwin/21.6.0"
- **homefeed_ua** = "discover/9.45.2 (iPhone; iOS 15.8.8; ...)"

## 五、vfc_code 短信发送参数(实证)
```
GET /api/sns/v1/system_service/vfc_code?phone=<号码>&type=login&zone=<区号数字>
```
- `type=login` (字符串, 不是数字1) — 之前 -14000 的根因
- 冷却: 同号 ≥60 秒, 冷却内返回假成功(不真发)
- **-14008** = 同号当日短信条数超限
- **-13002** = 网关抖动(重试可过)或号码无效
- check_code 可当号码状态探针(-14005=码错=号可达)

## 六、-103 与 -9128 语义
| 错误码 | 含义 | 触发条件 |
|--------|------|----------|
| -103 | 违规情形 | body 格式错误(dict而非KV列表) |
| -100 | 登录已过期 | 无 sid 或 sid 格式错 |
| 460 | (HTTP) | 采纳了已被作废的游客 sid |
| -9128 | 需绑手机/实名 | KV 结构正确但账号未实名 |
| -14000 | 登录异常 | (已解决: type=login 修正) |
| -14005 | 验证码错误 | check_code 探针正常返回 |
| -14008 | 短信超限 | 同号当日配额耗尽 |

## 七、核心脚本清单
| 脚本 | 用途 | 状态 |
|------|------|------|
| `scripts/xhs_device.py` | 设备核心(bootstrap/activate/vfc/login) | ✅ 稳定 |
| `scripts/xhs_sign.py` | 签名引擎(mua/sig/nsig/s1) | ✅ |
| `scripts/forge97.py` + `forge_fingerprint.py` | 97字段指纹伪造 | ✅ |
| `scripts/vfc_fullboot.py` | 一键发码(全链) | ✅ |
| `scripts/profile_kv_final.py` | ★资料修改终验(KV结构+全链) | 就绪待验 |
| `scripts/avatar_upload.py` | 头像分片上传 | 就绪(permit需登录) |
| `scripts/vfc_e2e.py` | send/submit 两段式 | ✅ |
| `scripts/guest_profile_test.py` | 游客号测试 | ✅ |
| `scripts/quota_watch.py` | 配额监控(15分钟轮询) | 运行中 |
| `scripts/request_mirror4.py` | 安全抓包(delegator-only) | ✅ |
| `scripts/tiny_oracle.py` | TITiny 签名 oracle | ✅ |
| `scripts/root_exec.py` | 可靠 root 通道(sleep宿主+posix_spawn) | ✅ |
| `scripts/inject_fresh_device.py` | 真机注入(forge97→种子→擦容器) | ✅ |

## 八、IDA 逆向成果
- TITiny `signWithMethod:url:payload:` IMP = `0x1027EDC00` (method_list 全局唯一)
- OLLVM 反平坦化: 611 块合并成 67KB 函数, 439/441 间接跳转静态解析, **4786 行反编译**(`artifacts/sign_core_d810.c`)
- EPOC 常量确认与 xhs_sign.py 同源 → **签名算法已纯算实现**
- 盾头(terToken/terKey) = 服务器 406 下发(SDK 存储后回用), 非客户端生成
- IDA 实例: 端口 13340, `discover.decrypted.i64`

## 九、反检测矩阵(设备侧实证)
| 操作 | 结果 |
|------|------|
| 竞速 attach(0.2s) 任何钩子 | ❌ metasec ~60-90s 杀 |
| 晚 attach + 纯 ObjC swizzle(app自有类) | ✅ 稳定存活 |
| GOT 劫持系统函数 | ❌ 检测冻结 |
| 干净启动(零frida) | ✅ 永久存活 |
| TITiny 类方法 swizzle | ❌ 编辑页闪退(高频调用+异常穿透) |
| TITiny Interceptor.attach(被动onLeave) | ❌ 仍闪退 |
| delegator-only swizzle | ✅ 最稳定 |
| XYTabBar delegate proxy setSelectedIndex | ❌ 崩(access violation) |

## 十、当前卡点与下一步
### 卡点
19173105770 **-14008** 日配额耗尽未重置(>24h)。13376122661 已发码成功等回码。

### 下一步(按优先级)
1. **13376122661 回码** → 跑 `kv_13376122661.py` 终验 → code=0 即闭环
2. 头像上传链实现(permit 拿到登录态后)
3. 批量循环封装(取号→注册→发码→收码→登录→改资料→存号)
4. 68sms 接码平台排查(虚拟号始终零到达)

## 十一、错误纪律
- 用户明确指令: **禁止反复向同一号码发验证码**( -14008 就是这么打出来的)
- 真操作(发码/改资料)与探测(check_code)严格两阶段
- 配方偏离审计: 结果反常先审自己漏了配方哪步
