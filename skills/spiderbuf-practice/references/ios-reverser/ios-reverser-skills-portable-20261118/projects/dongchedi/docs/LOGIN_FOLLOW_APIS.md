# 懂车帝 Apple 授权登录 + 关注 接口(实抓,2026-07-17)

抓法:frida-compile 打包 `frida-objc-bridge` → hook TTNet ObjC 序列化器
`TTHTTPRequestSerializerBaseChromium -URLRequestWithURL:...` / `TTHTTPJSONResponseSerializerBaseChromium -responseObjectForResponse:jsonObj:...`
拿明文 URL/参数/body/响应(绕过 TTNet 自带静态混淆 BoringSSL,见 [[dongchedi-capture-cold-start]])。
脚本:`scripts/ttnet_capture.py` + `objc_agent/agent_capture.js`。产物:`capture/ttnet_decoded.log`。

> ⚠️ 签名头(x-argus/x-gorgon/x-ladon/x-helios/x-medusa/x-ss-stub)是 native cronet 在序列化器**之后**加的,ObjC 层抓不到;接口**结构/参数/body/响应**在此完整,签名算法另见 `SIGN_PURE_IOS.md`/`HANDOFF.md`(已还原)。

---

## 一、Apple 授权登录(核心)

登录流程(全部在 `security.snssdk.com`,passport SDK):

| 步 | 方法+接口 | 作用 |
|---|---|---|
| 1 | `GET  /passport/user/logout/` | 退出登录 |
| 2 | `POST /passport/device/can_one_login/` | 检查能否一键登录(带上次登录态) |
| 3 | **`POST /passport/auth/bind_with_mobile_login/`** | **Apple 登录提交(核心)** |
| 4 | `GET  /passport/account/info/v2/` | 拉账号信息 |
| 5 | `GET  /passport/token/beat/v2/` | token 心跳/保活 |
| 6 | `POST api.dcarapi.com/motor/user/relation/login_sync` | 登录后关系链同步 |

### 1) can_one_login(第2步)
```
POST https://security.snssdk.com/passport/device/can_one_login/?<公共参数>
     &passport_support_flow=verify&is_from_ttaccountsdk=1&user_api_need_combine=1
Content-Type: application/x-www-form-urlencoded

d_ticket=303d3d63...（设备票据,hex）
&last_login_platform=apple      ← 上次登录平台=苹果
&last_login_time=1784263156
&last_login_way=2
&mix_mode=1
&sec_user_id=MS4wLjABAAAAHg9lE-e8lb4NbDRYSv4_djX2SR1UkQS5WuO9tQs9ib0
```

### 2) ★ Apple 登录提交(第3步,授权登录接口)
```
POST https://security.snssdk.com/passport/auth/bind_with_mobile_login/?<公共参数>
     &passport_support_flow=verify&is_from_ttaccountsdk=1&user_api_need_combine=1
Content-Type: application/x-www-form-urlencoded

aid=36
&check_mobile=0
&code=cfc0c4efef749467bb329133e1e693dc5.0.mxv.AFhUC54tM1qRfGmXlC7eDg   ← Apple 授权码(一次性)
&mid=36
&need_mobile=1
&platform=apple                 ← 平台=苹果
&platform_app_id=581            ← 苹果平台在字节 passport 的 app_id
```

**响应(200,`message":"success"`):**
```json
{
  "data": {
    "app_id": 36,
    "user_id": 747286500479720,
    "user_id_str": "747286500479720",
    "name": "Python123",
    "screen_name": "Python123",
    "mobile": "131******23",
    "session_key": "d3527d4c151734f68d2c9b45e22ed090",     ← 登录会话密钥
    "sec_user_id": "MS4wLjABAAAAHg9lE-e8lb4NbDRYSv4_djX2SR1UkQS5WuO9tQs9ib0",
    "new_user": 0,
    "connects": [
      { "platform": "apple", "platform_app_id": 581,
        "platform_uid": "000075.86b0e50f580b4fd29f65390ce873d8c6.0357",   ← Apple Sign-In 用户标识
        "platform_screen_name": "苹果用户374475" },
      { "platform": "aweme",   "platform_app_id": 210, ... },   // 抖音互通
      { "platform": "aweme_v2","platform_app_id": 533/670, ... }
    ],
    "has_password": 0, "country_code": 86, "media_id": 1669911312986123
  },
  "message": "success",
  "session_key": "d3527d4c151734f68d2c9b45e22ed090",
  "new_user": 0,
  "should_bind_mobile": 0
}
```

**要点**
- **接口本体** = `POST /passport/auth/bind_with_mobile_login/`,靠 body 里 `platform=apple` + `code` 区分是 Apple 登录。
- `code` = iOS `ASAuthorization` 拿到的 Apple 授权码(格式 `<hex>.0.mxv.<base64url>`,一次性,几分钟失效),客户端拿到后**原样透传**给字节 passport(属 §分类③ 透传值,不用还原算法)。
- 换回 `session_key` + `sec_user_id` + 完整用户档案;后续所有 `api.dcarapi.com/motor/*` 靠 Cookie(sessionid/sid_tt/session_tlb_tag/passport_mfa_token/odin_tt)带登录态。
- `platform_app_id=581`=Apple,`210/533/670`=抖音系(字节账号互通)。

---

## 二、关注(follow)★ 已抓到写接口

```
POST https://ib.snssdk.com/motor/user/relation/like?<公共参数>
Content-Type: application/x-www-form-urlencoded

<公共参数, x-www-form 形式>
&new_source=6004               ← 关注来源
&to_user_id=4059826656128703   ← 被关注的用户 id(核心业务参数)
```

**响应(200):**
```json
{"prompts":"","status":0,"message":"success",
 "data":{"message":"success","is_followed":false,"user_id":4059826656128703,"is_following":true}}
```
- **接口** = `POST ib.snssdk.com/motor/user/relation/like`(注意 host 是 `ib.snssdk.com` 不是 dcarapi)
- 核心参数只有 **`to_user_id`**(被关注人)+ `new_source`;`is_following:true` = 关注成功。取关大概率同接口换动作参数或 `/dislike`(未抓,可再点取关验证)。

关联接口:
| 方法+接口 | 作用 |
|---|---|
| `GET  api.dcarapi.com/motor/discuss_ugc/focus_userid_list/v1/` | 拉「我关注的用户 id 列表」 |
| `POST api.dcarapi.com/motor/user/relation/login_sync` | 登录后关系链同步 |

## 二·补、点赞(digg,顺带抓到)
```
POST https://api.dcarapi.com/motor/community/digg_like?<公共参数>
Content-Type: application/x-www-form-urlencoded

<公共参数>&digg_action=digg&like_type=digg_thread
&group_id=7644425326156169278&thread_id=7644425326156169278&need_opposite_digg_action=0
```

---

## 三、公共参数(所有 dcarapi/passport 请求都带,query)
`device_id / iid / aid=36 / app_name=automobile / version_code=9.1.6 / update_version_code=91603 /
channel=App Store / device_platform=iphone / device_type=iphone 7 plus / os_version=15.7.2 /
openudid / idfv / idfa(全0) / vid / dkx / dky / user_id / resolution=1242*2208 / scale=3 /
city/district/gps_* / cpu_score / overall_score / total_memory / am_time(请求时刻) / request_tag_from=native`

---

## 四、本地纯协议 e2e 现状（2026-07-17，运行时零设备）

脚本 `scripts/e2e_login_follow.py`:复用 `sign_ios.sign_full_offline`(离线 8 头)+ stdlib urllib 发包;
session 从设备 pull 的 `artifacts/Cookies.binarycookies` 解析(sessionid 等,长效 ~60 天,一次性采集 §2)。
纪律(§7):每动作最多 1 次业务 HTTP,失败即停,成功存基线不重发。

| 环节 | 状态 | 证据 |
|---|---|---|
| 只读 GET `motor/discuss_ugc/focus_userid_list`(离线签名+复用session) | ✅ **通** | `artifacts/e2e_readonly_focuslist_success.json` → `status:0`,返回真实关注列表,`device_free:true` |
| 写 POST `motor/user/relation/like`(关注) | ❌ **卡** | 旧 `e2e_follow_*.json` ×5 + 2026-07-18 `e2e_follow_offline_20260718_201345.json`（body 线缆已对齐真机仍 `SignRes-Illegal`）→ blocker=**Medusa CT②** |
| Phase2 登录 POST `bind_with_mobile_login`(`--login <code>`) | ⏳ 已编码未跑 | 缺 Apple `code`;无 `e2e_login_apple*.json` |
| Phase3 headless Apple SiWA 铸 code | ⏳ 未开始 | `apple1.txt` 仅 cookie/token 转储,无 SiWA 实现 |

### 核心结论
**「离线签名 + 复用 session」对 GET 读接口服务端接受(核心可行性已证)。**
**写接口(带 body 的 POST)被 agw 网关判 `SignRes-Illegal` —— 唯一卡点是 POST 版签名未还原。**

### 卡点根因(POST SignRes-Illegal)—— 已排除多项,仍卡

已用 `scripts/brute_gorgon_pt.py`(真 POST 样本 ack_splash/app_log3 纯离线对拍)**确认**:
- **POST 版 X-Gorgon = H1 布局**:`PT20 = MD5(query)[:4] ‖ MD5(body)[:4] ‖ 0000 ‖ PT_VER ‖ BE(khronos)`,
  两样本 ct20 **逐字节命中**。`e2e_login_follow.py::gorgon_with_body()` 用的正是 H1 → **gorgon 算法本身没错**。
- x-argus/x-ladon/x-khronos/x-ss-stub 公式亦确认(真 POST `x-argus=p7FZag==`=base64(LE khronos))。

**已排除(仍 `SignRes-Illegal`)的写尝试**(§7 单发,共 5 次,均 status:4001):
| 尝试 | 结果 |
|---|---|
| 基础离线签名(gorgon H1 + argus/ladon/stub + 随机②medusa/helios) | ❌ SignRes-Illegal |
| **补 `x-tt-token`**(hdrcap 抓的当前会话 token,00+sessionid+…) | ❌ 仍 illegal(印证 GET 没带它也通) |
| **省略 `x-medusa`/`x-helios`**(首页 omit_medusa 已验证路径) | ❌ 仍 illegal |

→ **写接口的 SignRes 校验既不是缺 x-tt-token、也不是随机②medusa 被拒;gorgon/argus/stub 又都对。**
剩余疑点(未定论):agw 对 x-gorgon 校验时的 **query/body 规范化**与我发出的不一致,或写接口需要某个**尚未捕获的原生后加头**(x-ss-req-ticket / x-tt-multi-sids / x-metasec 等,hdrcap 的 ObjC setValue 钩子抓不到——它们在 native cronet 加)。

### 下一步(§7:不再盲发写请求)
1. **设备原生签名对拍(纯观察,不发业务写)**:定位/hook TTNet 生成 x-gorgon 的原生函数(或用 boringssl 抓一条**新鲜** app_log POST 的完整头+body),对同一 (query,body,khronos) 做 **device-sign vs 我离线 sign 逐字节 diff** → 找出唯一不一致的头/字段。
2. 若确认写接口需 device-real 的某字段(如真 medusa CT 或某原生头)→ 判为 §6「离线主体 + 该字段在线兜底(device oracle)」,写链路走**半离线**(读链路已纯离线)。
3. Phase2:拿到 Apple `code` 后 `--login <code>` 换 `session_key`;Phase3:headless Apple SiWA。

### ★ 颠覆性发现(2026-07-17 探针):读接口根本不校验签名
读接口探针(§7 安全,纯读)对 `motor/discuss_ugc/focus_userid_list`:
| 请求 | 结果 |
|---|---|
| ① 正确离线签名 + cookie | status:0 |
| ② 垃圾 x-gorgon(`8404ffffffff…`)+ cookie | **status:0 照样过** |
| ③ 完全不带任何签名头,只 cookie + x-tt-token | **status:0 照样过** |

→ **读接口只认 session cookie,签名不校验。** 之前"读链路离线签名通"是假象(只是复用了 cookie)。
→ **只有写接口(POST)真严格校验签名**(SignRes-Illegal),必须逐字节复现 agw 校验的那套签名。

### native 签名不在 ObjC 层
`agent_reqhdrs.js` 实测:所有 /motor 请求在 `TTHttpRequestChromium allHTTPHeaders` 层 **`hasGorgon=False`** ——
x-gorgon/argus 等**纯 C++ cronet 后加,不落 ObjC 对象**。要拿设备真实 /motor 写签名,只能 hook TTNet **静态 BoringSSL 的 SSL_write**(明文含全头);
但该静态副本**符号剥离 + 与 framework 不同版本**(`find_ssl_real.py` 特征扫无命中),定位难。另一路是复用项目已有 **gorgon 设备 oracle**(`getFeatureHash`,见 `GORGON_ORACLE_FIT.md`)对同一 (query,body,khronos) 出设备签名再 diff。

### ★★ 逆 XG PT 还原(2026-07-17):离线 gorgon/argus/ladon 确认字节精确
用 `getFeatureHash:Body:` oracle(`sign_oracle_dict.js` 的 RPC `sign(url,body)`)对我的关注 url 出设备真签名,
再用**逆 XG**(`gorgon_recover_pt.py`,往返自检通过)从设备 ct20 还原设备 PT20:
```
设备 PT20 = 99ffa2fa 00000000 00000000 01060904 6a59e669
            = MD5(query_of(raw))[:4] ‖ body槽(空=0000) ‖ cookie槽0000 ‖ PT_VER ‖ BE(khronos)
```
`pt[0:4]` 与我 `MD5(query_of(url))[:4]` **精确一致** → 我的 query 规范化=设备。
argus/ladon 亦确认(dev 与 mine 仅因 khronos 时差不同,都是 base64 LE/BE khronos)。
(注:早前 `gorgon_diff.py` 报 gorgon "DIFF" 是该脚本重建 ce0 时 **pad_lo/pad_hi 互换的 bug**,非真差异。)

> **当前定论(已翻转)**:
> - 离线 **gorgon / argus / ladon / khronos 全部与设备字节精确一致**(逆 XG PT 还原实证);x-ss-stub=MD5(body) 自洽。
> - **读链路**:签名根本不校验,cookie 复用即 device-free ✅。
> - **写链路** SignRes-Illegal 的原因**收敛到 x-medusa/x-helios**:我发随机②,设备是真值;写接口严校验。而 **medusa CT 是本项目从未破解的已知硬墙**(HANDOFF §6,ct 生成叶未定位)。
> - → 写链路纯离线的唯一剩余卡点 = medusa CT。

### ★★★ medusa CT 决定性判死(2026-07-17,offline 铁证):CT=②每签RNG,本地纯算【不可能】
用 oracle_pairs 的 `empty_a`/`empty_b`(**同 URL、khronos 差 1 秒**)比对 X-Medusa 的 CT:
| | empty_a | empty_b |
|---|---|---|
| CT 长度 | **661 B** | **565 B** |
| CT 逐字节相同 | **4/565 = 0.7%**(≈随机) | |
| var2 | 46bc | 14d8(每签变) |

~~早前误判~~:曾据此断言 CT 不可逆——**已收回**。长度不同(661 vs 565)不证明不可逆:
**report 明文含每签变字段(khronos/计数器/事件)+ 每签客户端 nonce**,确定性密码加密"每签变的明文"当然产不同长度/字节。客户端是**确定性**算出 CT 的。

> **修正后定论(§3:客户端能生成→原理可逆,是时间问题)**:
> `CT = 自研VM密码(report, key20, nonce)`,各输入性质:
> | 输入 | 类 | 状态 |
> |---|---|---|
> | key20 `49ad6ace…` | ② 设备稳定 | **已采**(非硬件attestation;get_token 不下发,是设备生成) |
> | report 设备字段(device_id/license25B) | ② 一次采 | 已采,protobuf 已解析 |
> | report khronos 等每签字段 | ① | 可算 |
> | nonce | ① 客户端盐 | 我 os.urandom 生成 |
> | VM 密码 | — | **解释器已建好**(§0.3-0.9,2k steps 无 UNKNOWN) |
>
> **唯一未完成 = 把 VM 解释器喂对完整输入 orig_x0 让 `match16=true`**(之前 false 是输入模型不完整,非密码未还原)。搞定后离线复现 CT。
> - 读链路:cookie 复用即 device-free。
> - 写链路:gorgon/argus/ladon/khronos/stub 离线①已字节精确;medusa CT 待 VM 解释器 match16 收口 → 全离线可达(§3 时间问题)。
> - 过渡可用 §6 半离线(设备 medusa oracle 出 CT)先让写 e2e 真通,同时并行硬啃 VM 到 match16。
>
> **卡点指针(2026-07-18 iter34)**:cipher BC 卡在 op27/0x13→helper 表闭包族 `ea60e44..ed4`/`ea5d660`（非 RNG 判死）；详 `artifacts/medusa_vm_loop_log.md` iter34 + `medusa_cipher_op27_callee_blocker.json`。

### 工具链(本会话产出)
- 抓包:`scripts/ttnet_capture.py` + `objc_agent/agent_capture.js`(ObjC 序列化器,拿 URL/参数/body/响应)
- 签名头对拍:`objc_agent/agent_hdrcap.js`(拿真机 x-* 签名头)
- e2e:`scripts/e2e_login_follow.py`(读✅/写❌/登录)
- POST gorgon 爆破:`scripts/brute_gorgon_pt.py`
- 边角料 h2 抓包(仅 boringssl.framework 那份,抓不到业务):`scripts/live_capture.py` + `hooks/ssl_capture.js`
