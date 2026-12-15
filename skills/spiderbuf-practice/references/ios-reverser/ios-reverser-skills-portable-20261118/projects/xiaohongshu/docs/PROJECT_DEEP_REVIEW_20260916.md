# 小红书项目深度梳理（2026-09-16）

## 一、已完成的（全实证）

### 1. 纯协议设备注册（✅ 完全打通）
- TI 注册 d 载荷 = **31 键小 env**（真机重捕+跨会话分类，ti_env.py 逐字段对齐：键集/类型/稳定字段/float32 精度）
- bootstrap 六步全绿：cfg → register(gid 下发) → prb → profile → edith → authority
- register/prb/profile 全 200/code=0；x106 可去（真机不带）
- **判官 2/2**：伪造设备 activate 铸盾 → homefeed 200/code=0/items>0

### 2. 纯协议登录（✅ 大陆号完全打通）
- vfc 发码 200（type="login" 字符串是关键）→ check_code(mobile_token) → login/code → user_token/secure_session/session 全套
- **-100「登录已过期」根因修复**：UA 里旧 Build/9450825 与 xy build=9452801 交叉校验失败（铁律：所有出网层版本三件套必须一致）
- login 后绝不能 activate（re-mint 作废登录会话）

### 3. 资料修改（✅ 契约全部白盒，真号验证）
- 登录态全套唯一来源 = `Documents/Current_XYAUUser` 明文 JSON
- predit → pre_save → user/info 序列；**pre_save = 单个 {key,value} dict**（列表→400）
- gender 写读偏移：写 v → 读 v+1
- 13129597923 上 predit/pre_save/user/info 全 200 真提交成功
- 头像八步链纯算实现（permit→init→PUT×2→complete→KV image）已接 webapp
- 国际号(7814849463「北念」)纯协议接管：user/me 200，性别/生日/昵称三字段全提交成功

### 4. Web 控制台（✅ 上线就绪，经独立 QA 验收）
- projects/xiaohongshu/webapp：前端迁移自 Go 控制台+资料修改页签，后端 Python 直连纯算栈
- 全功能：批量导入(多区号智能识别+预览)→发码→自动取码→验码登录→判活→资料修改→头像
- QA 子代理验收：0×P0，2×P1/4×P2 全修复，回归全过
- 安全：XHS_WEB_KEY 门禁+Host 校验；公网经 CF 隧道部署过

### 5. 国际号战场（⏸ 半通，卡点钉死）
- **-13002/-14006 = 国际派发风控**，已穷尽对齐矩阵：
  - URL/参数：与真机抓包**逐字节一致**（delegator 钩实证）
  - 区号写法/cookie/思雨天代理换IP/新设备/老设备 × 全部 -14006
  - **极简头+盾配方穿过了 -13002 派发门**（错误码质变）
- 真机 App 发国际号也弹 216 验证码（概率触发）——用户手动过码后成功
- 216 协议四端点还原（getconfig/register/check/log，全明文）
- **FeCaptchaUtils 加密已破**：feutils_slice.js（SDK JS 切片，Node 可调），挑战 = ft-AES 硬编码密钥
- 纯协议 getconfig 200 ✓、register 200 ✓（但挑战数据为空——风控不给我们"武装"）

## 二、当前精确卡点

**"挑战武装门"**：真机 vfc 响应的 `antispamVerifyCtrlResp` 带挑战配置（非空→App弹码），我方恒为空串（冷拒）。
**未对齐项（诚实清单）**：
1. 真机 vfc 的**响应全文**从未捕获（NSJSONSerialization 钩 0 命中=cronet native 解析；delegator 响应回调未找到；ssl_all_hook.py 已备未跑）
2. cronet 层注入的完整头（headerWithInfo 钩已备，等真机触发）
3. 盾签名保真度：ShieldSigner 是 SDK 移植，国际门可能密码学验盾（大陆只验存在性）
4. captchaInfo 答案编码（check 的 6.9KB 样本在库未逆）

## 三、三条前进路线（按成本排序）

| 路线 | 成本 | 依据 |
|---|---|---|
| A. 混合模式 | 零（当天已验证） | 真机点发码借信任 → 纯协议 check+login 接管（7814849463 已这么做成的） |
| B. 设备养成 | 低（等时间） | 新注册设备多天正常行为后再试国际派发（未验证） |
| C. 盾深逆+响应对齐 | 高 | 抓真机 vfc 响应 → 反推武装条件 → 盾签名保真度 |

## 3.5 工程修复（2026-09-16 14:10，不声称美区发码已通）

1. **intl_pipeline 硬停止**：`artifacts/intl_pipeline/STOP.json`。脚本默认直接退出，不再对 `7814849463` 换 did 打 vfc。解锁必须同时删 STOP 且 `XHS_INTL_PIPELINE=1`。
2. **设备身份纪律**：`XHSDevice.fresh(anchor="iPhone9,4")` 一次生成机型/芯片/内核/分辨率；禁止事后只改 `model`。`forge97.x99` 不再写死 `0008927137352947`，每台 `000000`+10 位，并灌进 TI env，register/prb/profile 同一条。`x1/x2` 钉 `9.45.2/9452801`。
3. **webapp `-13002/-14006` 文案**：国际号不再提示「区号不对」。

未做：不发美区码、不打真机 vfc、不宣称国际门已破。

## 四、资产清单

- 脚本：ti_env.py / xhs_device.py / intl_pipeline.py / feutils_slice.js / dual_hook.py / hdr_hook.js / ssl_all_hook.py(备) / harvest_token_min.py / intl_fullcap.py
- 金样本：intl_fullcap.jsonl(用户过码全程) / intl_deleg.jsonl / env_capture_945(31键基准)
- 账号：7814849463「北念」(纯协议可控) / 13129597923(性别恢复欠一次码) / k19 设备态
- webapp 全套 + QA 修复
