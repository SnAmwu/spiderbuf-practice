# 小红书国际号纯协议全链白皮书（2026-09-17 终局版）

> 交付定位：国际号（+1 等非 86 区号）纯算纯协议全链 —— 设备注册 → 短信发码 → 取码 →
> check_code → 登录 response。零设备、零浏览器依赖。本文固化全部动态参数白盒知识与终局配方。
> 运行日志详见 `DVF_CHALLENGE_ALGO.md`（48KB 攻坚流水）；本文是结论面。

## 一、终局配方（2026-09-17 code=0 实证）

```python
dev = XHSDevice.fresh(anchor="iPhone9,4")   # anchor 构造 = 硬件身份内洽(芯片/分辨率/内核同源)
dev.bootstrap()                             # 31键TI env 全链: activate→cfg→register→prb
                                            #   →profile→edith→authority→cold_start
# mint 盾: activate 406 响应头 Xy-Ter-Str(128B) → dev.shield_token
dev.user_activate()                         # 用户级激活(游客→激活态, sid/userid)
# vfc: 全套头+盾 —— 唯一穿墙配方
qv = urlencode({"phone": PHONE, "type": "login", "zone": "1"})
h  = dev.signed_headers("GET", "/api/sns/v1/system_service/vfc_code", qv, b"", content=True)
#   content=True 自动生成全套: xy-common-params/xy-platform-info/xy-scene=point%3D0%26fs%3D1
#   /xy-direction=71/X-Net-Core=crn/homefeed UA/Cookie + x-mini-五件套 + 盾
if "shield" not in h:                       # 盾兜底(与 [3] 号实验一致)
    h["shield"] = dev._shield().sign_request(path=..., query=qv, headers=h, body="")
r = cli.get("https://edith.xiaohongshu.com/api/sns/v1/system_service/vfc_code?" + qv, headers=h)
# → code=0 (2026-09-17 20:4x 于 8285207023 实证)
```

**配方固化位置**：`scripts/intl_pipeline.py` `vfc_headers()`（content=True 版，环境变量
`XHS_INTL_PHONE`/`XHS_INTL_SMS` 选号自动配 key）；webapp `server.py` job_send 已同步（含盾兜底）。

## 二、头集消融矩阵（为什么是"全套头+盾"）

| 配方 | 结果 | 结论 |
|---|---|---|
| 全套头 无盾 | HTTP 406 | 盾网关硬门（body 可 code:0 但网关拒） |
| 极简头+盾（仅 x-mini五件套+X-Net-Core+盾） | -14006 | 登录异常=风控挑战态（antispam 空） |
| 全套头（盾缺） | -13002 | 派发失败=号码维度闸 |
| **全套头+盾** | **code=0** | **受理成功（真派发路径）** |

- 全套头 = `signed_headers(content=True)` 产出的完整 xy-* 家族 + homefeed UA + Cookie。
- 极简头曾是对齐真机 cronet 所见头集的尝试（09-16 穿 -13002 硬拒 → -14006），终被证伪：
  **墙的真身是头集完整性，不是极简**。09-17 前深夜系列"-14006=服务器侧信任墙不可突破"结论作废。

## 三、号码分类图谱（服务器派发判定链）

| 号码类别 | 服务器行为 | 证据 |
|---|---|---|
| 无效区号（555-xxxx-xxxx） | code=0 静默吞：无状态、无副作用、反复 code=0 | 5559876543 连打×2 全 code=0 零状态 |
| 有效号（含虚构订阅段 212-555-0123） | 真派发判定链：-14006 风控层 → -13002 通道/配额层 → code=0 受理层 | 212-555-0123 → -13002（非静默吞） |
| 真实号·处女未派发 | 判定链可走到 code=0 | 8285207023：极简头 -14006（被真风控审视）→ 全套头+盾 code=0 |
| 真实号·已派发/烧号 | 长期 -13002（配额/通道态，30h+ 不自愈） | 2679967130(09-16 真派发后)、7814849463(连打烧号)、828(code=0 后) |

**判别工具**：`scripts/cooldown_probe.py`（冷却态 A/B：真受理会留号码状态，静默吞不留）、
`scripts/seq_replay_probe.py`（序列复现：A=-13002/B=-14006/C 待变 —— 证配方重建忠实）。

## 四、错误码语义终版

| 码 | 含义 | 层 |
|---|---|---|
| HTTP 406 | 盾缺失（网关层，body 可含 code:0） | 传输前置 |
| -14006 | 登录异常=风控挑战态（antispamVerifyCtrlResp 空 = 挑战未武装） | 风控层 |
| -13002 | 验证码发送失败 = 号码维度派发闸（上游通道拒派/配额耗尽/VoIP 标记） | 通道层 |
| code=0（真实号） | **派发受理成功** | 受理层 |
| code=0（假号） | 静默吞（无派发） | 号码校验层 |
| -14005 | check_code 签名/码无效（码一次性消耗后复用会触发） | 验码层 |

## 五、发码后契约（金样本 intl_fullcap L512/L689 对齐，2026-09-17 值级审计）

### check_code（GET）
```
/api/sns/v1/system_service/check_code?code=<6位码>&phone=<号>&type=login&zone=<区号>
→ data.token = mobile_token
```

### login（POST form，10 键 —— 真机契约，非 JSON）
```
acct_group_id=<25字符小写字母数字, 客户端生成>
after_register=1
client_public_key_base64=<base64(设备密钥32B), 同 activate 用 k>
idfa=00000000-0000-0000-0000-000000000000        ← 全零（真机同）
idfv=<大写UUID>
mobile_token=mobile_token:<check_code的token>     ← 带前缀(幂等归一: strip+prefix)
phone=<号>
ruleId=1
source=explore_feed
zone=<区号>
```
- `acct_group/list` 调用时间戳在 login **之后** = 登录后 UI 流程，非前置。
- 旧 JSON body `{mobile_token,zone,phone,code}` 在大陆号能通（服务器宽容），国际以 form 为准。

### 落盘
`artifacts/intl_pipeline/<ts>.json`（vfc/check/login 全 response）+ `SUCCESS.json` + 设备态
`device_<phone>.json`。webapp 同步：job_check 已换 `dev.check_code + dev.login_code`。

## 六、闭环触发程序

1. **03:15 窗口探针**（automation-08f2cd38）：单发 2679967130，赌 DVF 03:11-03:49 信任窗先例/
   闸门过夜重开。单发即停。
2. **新鲜可收码国际号**（用户供号 + xhh888 key）：
   ```
   删 artifacts/intl_pipeline/STOP.json
   XHS_INTL_PIPELINE=1 XHS_INTL_PHONE=<新号> python intl_pipeline.py
   ```
   （key 表已内嵌三号；新 key 用 XHS_INTL_SMS 覆盖）
3. 三号现状（勿再打）：781=烧号 / 828=今日已受理耗尽 / 267=今日 3 发配额满。

## 七、遗留深逆线（非阻塞，配方已通后优先级降低）

- 216 点选验证码解题器：`artifacts/feutils_slice.js`（答案=AES硬编码密钥 over
  {ratioData,pixelData,allRatioData,allPixelData,time,track}）+ 原生 TLV 组包待逆
  （discover.decrypted CaptchaWF）。仅当 antispamVerifyCtrlResp 非空下发挑战时才需要。
- 盾 9.45 二进制深逆：白盒表已证逐字节一致（密码学核心未变），token 信任级铸造流（XYSS
  引导）属深层信任课题，非当前墙。
