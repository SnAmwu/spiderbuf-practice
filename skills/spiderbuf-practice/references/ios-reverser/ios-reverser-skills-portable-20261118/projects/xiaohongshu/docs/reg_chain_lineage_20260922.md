# 小红书设备注册全链路 —— 存储侧谱系 live 取证(2026-09-22)

> 任务:hook 设备注册全链路。手段:晚 attach(45s 后)纯观察 + 进程内只读枚举。
> 证据:`capture/reg_chain_20260922_212004.jsonl`(SSL+KC hook)、`capture/kc_all_20260922_214224.json`(全量 Keychain 枚举含 value)、`capture/uds_full_20260922_214917.txt`(全量 NSUserDefaults)、`capture/kc_all_decoded_20260922.json`。
> 边界:未做任何状态增删改;App 现以注册态运行。**生产侧(注册/凭证申领请求)本次未触发** —— 注册态设备冷启动只打 APM/DNS 类流量(12 条 h2,全部 200,host=apm-fe.xhscdn.com/apm-native/lng/doh.pub),不发 register/system 端点,故消费侧 header(xy-common-params/mua/x-mini-*)本次无 live 样本。

## 一、Keychain 全量(13 项,agrp 全部 = `6E5E8VY4L7.app.share`)

live 枚举:`SecItemCopyMatching({kSecClass:genp, kSecMatchLimit:All, kSecReturnAttributes, kSecReturnData})` —— status=0,n=13。

| svc | acct | len | 解码值 | 谱系角色 |
|---|---|---|---|---|
| com.xinying.kysvc.tk | **xy_sc_sh_tk_k** | 36 | `99985CD0-8E19-4FB3-995B-D688F2C4703C` | shield kid;**与 UDS `device`、growthInfo[0xbd81273e2dee3d43].lastId 同值** |
| com.xinying.kysvc.tk | **xy_sc_sh_tk** | 96 | `e23e9910…`(96B hex) | shield 主 key = XYSS 用的 keychain 96B(见 xhs-xyss 记忆) |
| com.xinying.kysvc.tk | **xy_sc_sh_ssk** | 44 | `cw8ayQ7B0Tx/znE5xM8lgn16b6duy51QhJ5UlT9kp28=`(b64,32B) | shield 副 key |
| com.xywareinfo.uuid.keychain.servicename | 0xbd81273e2dee3d43 | 296 | NSKeyedArchiver → `0F516E41-7999-4C7B-98FE-4965968D470F` | app 自有 uuid(≠IDFV,≠device) |
| com.XYAuthFlowKit.recover.keychain.servicename | 0xbd81273e2dee3d43 | 587 | NSKeyedArchiver → {userId=6a8b891c…,name,avatarUrl} | 账号恢复信息(账号绑定态) |
| com.tiny.info | com.tiny.info | 384 | {`com.xingin.discover`: `7f6375694902575821248deb8601bf4f54cf4de847359ad2773a575f`} | **同盾 tiny 设备指纹(56hex)** |
| com.xywareinfo.growthInfo.keychain.servicename | 0x-hex ×7 | 66-98 | {lastId,lastTs} 各通道最近身份 | 多通道身份漂移记录(UUID/56hex/IPv6/MAC/zeroUUID) |
| com.xywareinfo.cur.xyoneidentity.keychain.servicename | self | 404 | {source:1, create_time:1789587175.017, **`did`=578aecdc8843fb092488e212eea6d41a**} | **设备 did(32hex)** |

did create_time = 2026-09-16 19:32:55 UTC;安装首启 = 2026-09-03 13:19:46 UTC(UDS kAppFirstLaunchTime)—— did **非首装即定**,装后 13 天(附近有账号切换:uid 6a8b891c 的 kLocalFullPullUpdate=09-15)重建。

## 二、NSUserDefaults 锚点(全量 13572B)

| key | 值 | 谱系角色 |
|---|---|---|
| `device` | `99985CD0-8E19-4FB3-995B-D688F2C4703C` | app 设备 UUID(=xy_sc_sh_tk_k) |
| ti.store.gid | `7f6376c1809e575821248cee8601bf4f54cfe1d84735982277d8b2a8`(56hex) | **gid**(xy-common-params),tiny 指纹族同构 |
| ti.store.uniform_id | `0000000093e64a2c5db3026092088615d4028fd3`(40hex) | **uniform_id / mua.u** |
| ti.store.local_id | `d23d4ff58ee0241b509b0f3be96dc7c6`(32hex) | local id |
| ti.store.first_launch_time | 1788441586695(ms) | 安装锚点 = 2026-09-03 13:19:46 UTC |
| ti.store.launch_count | 91 | |
| com.apple.DC.AppAttestAppUUID | `841BA4F3-7838-46FA-9DC4-5DAC83411BC5` | App Attest app UUID |
| com.tinysdk.store.tiny_app_attest_key_id | `rtxfVRNZZWNQ0n6K5AHV/BT0rQWTAQrl3mqQJE2kZ10=` | tiny App Attest key id |
| ragnarok.com.userid / id | `6a9974000000000013002801` | 当前登录账号(uid) |
| XY_AppleAttributionToken_key | (长 token) | Apple 归因 token(带缓存时间) |

IDFV(UIDevice.identifierForVendor)= `96D94815-F5F3-44B4-A46C-CF4E27394A4D` —— 与 device/tk_k/uuid.keychain 三者互不相同。

## 三、live KC hook 观察(冷启动 2 分钟内)

- `SecItemCopyMatching svc=com.xinying.kysvc.tk acct=xy_sc_sh_tk_k` → 0(命中)
- `SecItemUpdate svc=com.xinying.kysvc.tk acct=xy_sc_sh_tk_k` → 0(shield kid 有刷新动作)
- 其余 KC 调用未触发(注册态无重建需求)。

## 四、消费侧(已知锚点,本次无 live 业务样本)

注册态设备不发业务包;消费侧字段按 field_spec.md 既有结论:dID/gid/launch_id/sid 走 xy-common-params,mua.k(64hex)/s(32hex)/u(40hex),x-mini-sig/nsig 签名,shield=③服务器首装下发(缺→406)。本次取证补充了**这些字段的存储实体映射**(见表一/二)。

## 五、取证方法注记

- 晚 attach 流程(spawn bare→resume→45s→attach)在新协议栈(coreservd@27045,corea:rpc)稳定 120s+,9.45 无 watchdog 死亡。
- 磁盘 keychain-2.db(含 WAL)genp 里 **grep 不到** `kysvc/tiny.info/xywareinfo`(TeamID `6E5E8VY4L7` 有 42 处其它条目)——该 App 的业务 KC 项不落此库文件明文区,或经额外封装;**live 进程内枚举为权威来源**。
- App 容器 tar(`/var/mobile/Documents/discover_app.tar`,442MB,9/18)里的 `xy_sc_sh_tk_k` 命中是 .app 二进制内常量字符串,非存储证据。

## 六、未解缺口(需授权)

**生产侧未观察**:要 live 看到 register/system 端点 + 全部凭证申领/轮换请求,需抹注册态(删 KC `6E5E8VY4L7.app.share` 组条目 / 卸载重装 / 清容器)。按保留状态纪律,**须显式授权**。
