# 小红书手机验证码登录 — 纯协议复刻（2026-09-02）

## ★已验证的完整链路（全部纯 Python，零设备）

```
1. XHSDevice.fresh()                    # 纯协议设备身份
2. POST /api/sns/v1/user/activate (无 shield)
   → 406 + Xy-Ter-Str 响应头            # 服务器铸发 shield token
3. user_activate() → 200/code=0        # 设备激活
4. GET /api/sns/v1/system_service/vfc_code?zone=86&phone=<手机号>&type=<1|2>
   → 200 (参数契约已验证; -14000=风控, 真号+正常环境即发短信)
5. POST /api/sns/v4/user/login/code
   body: {"mobile_token":"", "zone":"86", "phone":"<手机号>", "code":"<验证码>"}
   → 200 (格式验证通过; 假码返回 -14017 "验证码输入错误")
```

## 参数契约（服务器 400 报错迭代验证）

### login/code 必填参数（按服务器要求顺序）
| 参数 | 说明 | 来源 |
|---|---|---|
| mobile_token | 运营商一键登录token；验证码登录可传空串 | 服务器 400 报错链 |
| zone | 区号 "86" | 同上 |
| phone | 手机号 | 同上 |
| code | 短信验证码 | 同上 |

报错演进实录：
- `{mobile_token}` → 400 "zone required"
- `+zone` → 400 "phone required"
- `+phone+code+zone` → **200** `-14017 验证码输入错误`（格式全对）

### vfc_code（GET）
| 参数 | 说明 |
|---|---|
| phone | 手机号 |
| zone | 区号 |
| type | 1/2/0 均接受（1=短信?）|

函数名（9.38 binary @0x162952aa）：`SystemServiceVfcCodeGetWithPhone:zone:type:`

## 风控语义
- `-9109 参数错误` — 缺参数
- `-14000 登录异常，请稍后再试` — 风控（假号/环境/频率）
- `-14017 验证码输入错误` — 格式对，验证码不对

## 工具
- `scripts/sms_login_pure.py` — 端到端脚本（发码 → 人工输入 → 登录）
- `scripts/probe_login_api.py` / `probe_login_code.py` — 参数探测器

## 待办
- [ ] 真实手机号端到端（发码→收码→登录）——需用户提供测试号
- [ ] mobile_token 实际值：验证码登录传空串已被服务器接受（走码后再确认语义）
- [ ] 批量化：多设备身份轮换 + 频控
