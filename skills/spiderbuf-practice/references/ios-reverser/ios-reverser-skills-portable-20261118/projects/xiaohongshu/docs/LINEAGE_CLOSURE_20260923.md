# 谱系闭合推进（离线部分）— 2026-09-23

上接 `LIKE_FOLLOW_JUDGEMENT_20260923.md` 的"⚠️ 有实证但谱系不闭合"5 项。本文档记录每项离线推进到的最远点 + 待线上验证清单（等用户批准）。

## 项 1：session 深绑定字段全集

**静态新证据**（discover.9452.decrypted.bin 字节级定位，strings 工具失效用 Python 直搜）：
- `0x0ffd7050` 运行期字符串表（xy 字段名区）：`sid / opaqueId / pageTracer / lang / teenager / uis / did / idToken / timestamp`
- `0x14f3e637`：`_TtC10XYAPIRoute23StaticTimestampProvider`（xy 构造的 Swift 侧类）

**与纯算 build_xy 的差异候选**（真机表有、我们无）：`opaqueId`、`pageTracer`、`uis`、`idToken`（驼峰）、`timestamp`。
其中 idToken 已在注入实验中排除（F 实验 -1），**opaqueId/pageTracer/uis/timestamp 为剩余候选**。

**闭合实验设计（待批准，线上）**：逐字段注入矩阵——在完整态（真机 did+shield+session）上每次补一个候选字段进 xy，单变量对照 user/me（只读，≤3 枪/字段，字段间不共享预算）。

**真机 xy 实值获取（项 1 的前置，观察型）**：QUIC 请求侧捕获姿势备选——
 a. CRN 桥父类 `CRNHTTPProtocolHandler` 的方法表（proxy 类无 startLoading，查父类）
 b. `XYAPIRoute` Swift 类的 xy 构造函数（0x14f3e637 邻域定位后 IMP attach）
 c. TITiny `signWithMethod:url:payload:` 的 env_fp 入参来源回溯

## 项 2：did 服务器画像 / 暖机谱系（文档化完成）

`warmup_v3`（warmup_v2.py:328）= 金样本全序预热谱系：
- **脉冲 A（t=0-1.4s，真机启动形态）**：homefeed 最先 → cny2026/racing/getflowlist/redconfig/hf_categories → config(v1+v2) → flag_exp/celestial/ads_engage/im 族/reddot/update_device/uginfo/reobpage/ads_record/badge_clear/launch/update_badge/me_authority/note_preload（40+ 端点全序）
- did 信任分层判据（历史归因表）：406=shield 网关；-100=会话无效；-1=viewer 解析空（会话↔设备密钥绑定）；-103=API 新设备信任级（登录 sid 写端点）；-13002=号码派发闸；-13001=频率；画像年龄=行为级（暖机/浏览历史），非算法白盒可达。

## 项 3：idToken / secure_session / user_token 谱系

静态字节级扫描（391MB dump）：
- `idToken` ×31：1 处为 xy 字段名（消费点 = **xy-common-params 内**，与 build_xy 的 id_token 呼应）；1 处 XYAPIRoute Swift；其余 29 处为阿里 AMS/支付宝 SDK（apdidToken/umidToken/vkeyidToken 族）——**无关排除**。
- `secure_session` ×1（唯一出现）：login 响应存储值（Current_XYAUUser），**无独立请求头消费点**（静态证据支持"仅存储"）。
- `user_token` ×0（字节级零命中）→ 同为纯存储/回传字段，无本地消费符号。
- **谱系结论**：三 token 均为服务器下发透传型（③类），生命周期 = login 签发 → 文件存储 → 请求携带（idToken 经 xy）。刷新/TTL 未观察到轮换（今晚 43 分钟窗口 sessionid 未变）；长周期 TTL 属外部依赖，无法白盒。

## 项 4：QUIC 运行时实证

- **响应侧 ✅ 已实证**：`didLoadData:` RVA 0x860430（base 0x104f9c000）运行时命中，抓到响应明文分片（NSData）。
- **分发点** 0x7A49CC（quiche stream 帧 → sequencer）静态证据充分，运行时未挂（按需）。
- **请求侧**：见项 1 捕获姿势备选。
- **方法论教训（记录）**：无 URL 归属的响应体不可下设备级结论（400010 事件——实为 WebView 混合流量，用户实测主业务正常）。

## 项 5：传输指纹

**纯算栈内部传输不一致（新洞察，重要）**：
| 通路 | 传输 | 指纹 |
|---|---|---|
| vfc 发码（webapp `_vfc_once`） | curl_cffi `impersonate=safari17_0` | ja4=t13d2014h2_a09f3c656075_14788d8d241b（好） |
| `dev.get/post`（user/me、like 等） | **裸 httpx h2** | 无伪装（暴露 Python httpx 特征） |

**闭合方向**：`xhs_device._send/_httpx` 改走 curl_cffi safari17_0（与发码通路统一）——纯代码改动，离线可做；改完属"请求通道变更"，合并进下次批准的线上验证一起生效。
真机侧 cronet QUIC/TLS ClientHello 抓取：`ios_diagnostics` pcap（passive，1-100 包）——等批准。

## 待线上验证清单（合并一次执行，等用户批准）

1. `_send` 改 curl_cffi 后的基线请求（zones 只读 ×1）
2. 真机 xy 实值捕获（观察钩，姿势 a/b/c 依次试）
3. 项 1 字段注入矩阵（user/me 只读，每字段 ≤3 枪）
4. 收口主链：换号 → 发码 1 轮 → 用户报码 → login（纯算自登录）→ 前置序列 → like → follow（写端点，全链对齐后一次成型）

---

# 增量（2026-09-23 00:4x）：发码环闭合 + 纯算自登录

## 发码环判因链（完整证据）
1. 协议层无缺：secure 88 字符同构/双发节律/头集——4 轮 code=0 是受理实证
2. 码池轮询正常（no| 格式正确解析）
3. **根因坐实=设备画像**：真机设备值（did/oneid/gid/u/shield/launch_id + 30 字段 xy 游客态）+ 同协议 → **一发即中 code=0 + 90s 内真实收码**（6517587562，验证码 122882）
4. 中途排除的两个坑（重要协议知识）：
   - **-9109 参数错误 = secure↔did 强绑定**：`secure_param` 密钥=md5(did+SEC_SALT)——secure 的 did 必须与请求头 deviceId 一致，混搭即 400
   - GET 族 406 = shield 材料必须含 query（`sign_request(query=...)`，dm.shield_sign 的 query 恒空只适用 POST）——此前"direction 谱系"待办实为本 bug，撤销

## 纯算自登录（终极形态会话）
- check_code（GET+secure did 一致）→ mobile_token ✅
- login v4（黄金样本 form：acct_group_id/client_public_key_base64=b64(k)/mobile_token:xxx/idfv 真机值）→ **code=0 + session=1790094859377743066687 + uid=6aa8007d...1005400** ✅
- 会话材料：**priv/k/u/s 全自有 + 真机 did/gid/shield** → 后续该号一切请求纯算自洽（无混合注入依赖）
- 存证：capture/selflogin_session_6517587562.json

## 合成设备发码无码的改进方向（后续）
合成设备（槽 9AC5A1BF）要出码需补：当日 warmup 活跃画像 + 发码前页面行为序列（zones→停留→vfc，真机 84s 自然窗）。或直接采用"真机 did 身份值+自有密钥材料"的混合设备（本次实证可出码）。
