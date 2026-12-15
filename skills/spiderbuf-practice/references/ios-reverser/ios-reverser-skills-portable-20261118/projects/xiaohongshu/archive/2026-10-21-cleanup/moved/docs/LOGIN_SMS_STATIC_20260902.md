# 小红书手机验证码登录链路 — 静态分析（9.38 binary, 2026-09-02）

## 完整链路图

```
登录页 UI (XYAuthFlowKit / LoginViewKit)
    │
    ▼
登录方式路由器 0x10fa7454c (848 insns, 按 model 类型多态分发)
    │
    ├─ loginWithCode:                      验证码登录
    ├─ loginWithPhoneNumber:password:      密码登录
    ├─ loginWithCMCC:/CTCC:/CUCC:          三大运营商一键登录
    ├─ loginWithPhoneNumber:mobileToken:   一键登录(mobileToken)
    ├─ loginWithApple/QQ/Weibo/Wechat      三方登录
    └─ loginWithTYRZToken: / EAToken       通行证
    │
    ▼
XYGCGrowthAPIService (API 层, 0x103010000-0x103014000)
    │
    ├─ 发送验证码:  POST /api/sns/v1/system_service/vfc_code
    │     构造器 0x103010074: 参数 zone(区号,可选) + type(可选) + 主参数(手机号)
    │     响应模型: LoginV1VfcCodeResponse
    │
    ├─ 验证码提交:  POST /api/sns/v4/user/login/code
    │     (与 v4/login/password, cmcc, cucc 同族)
    │
    ├─ 一键登录:    POST /api/sns/v4/user/login/cmcc|cucc, v5/ctcc
    │               POST /api/sns/v1/user/login/aurora|getui|mob_tech
    │     构造器 0x103012e98: 参数 mobile_token + zone + zofa + idfa
    │
    ├─ 密码登录:    POST /api/sns/v4/user/login/password
    │
    └─ 辅助:       /api/sns/v1/system_service/check_code (图形/风控校验)
                   /api/sns/v1/user/refresh_session
                   /api/sns/v4/user/register, /api/sns/v1/user/activate
成功回调: loginViewKitDidSucceedLogin:serial:
```

## 关键地址速查 (9.38, imagebase 0x100000000)

| 项 | 地址 |
|---|---|
| API 路径常量区 | 0x115d448d0-0x115d44c80 (XYGCGrowthAPISet) |
| vfc_code 路径 | 0x115d44960 |
| login/code 路径 | 0x115d44b70 |
| vfc_code 构造器 | 0x103010074 |
| 一键登录构造器 | 0x103012e98 |
| loginWithCode: objc stub | 0x10fe53cc0 |
| 登录方式路由器 | 0x10fa7454c |

## 动态抓包现状与对策

- 主进程 boringssl 钩子在登录操作窗口抓不到 edith/as 流量
- 登录窗口 WebKit.Networking XPC 子进程恰好启动 (WebView 登录页)
- 下一步: 同一钩子 attach WebKit.Networking 进程; 若仍无, QUIC(networkd)路线
