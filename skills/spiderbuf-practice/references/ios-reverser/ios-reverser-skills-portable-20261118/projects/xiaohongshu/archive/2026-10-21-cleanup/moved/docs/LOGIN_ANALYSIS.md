# 小红书手机验证码登录 — 静态分析(2026-08-08)

> 目标: 定位手机验证码登录逻辑。结论: **登录是 Web-based(WKWebView)**, 非原生 API。

## 结论

手机验证码登录 = WKWebView 加载 `https://www.xiaohongshu.com/web-login/native`(Swift 构造该 URL 的函数 `sub_10B13F744` @ 0x10b13f744, 引用字符串 `/web-login/native` @ 0x11647ff20)。登录页内的 JS 处理: 输入手机号 → 发短信 → 验证码提交, 调 **XHS WEB API**。

## 为什么 App 主进程抓不到登录流量

登录 API 由 WebView(JS)发起, 走 **`com.apple.WebKit.Networking`** 子进程, 不在 App 主进程的 libboringssl。这就是之前主进程 SSL hook 抓不到登录接口的根因(抓包要 hook WebKit.Networking, 见 `scripts/capture_login.py` 已带该逻辑但 attach 时机需修)。

## 两套签名系统(关键区分)

| | App API(已逆完) | Web API(登录用) |
|---|---|---|
| 头 | x-mini-sig / x-mini-nsig / x-mini-s1 / x-mini-mua | **x-s / x-t / x-s-common**(web 签名) |
| 用途 | register/homefeed 等原生接口 | web-login 页面的登录/发码/验证 |
| 算法 | GF(2⁸)+KDF(项目 xhs_sign.py) | web JS 内(xhs web 爬虫圈已广反, "xhs-web" x-s) |

手机登录走 **Web API + web 签名**, 与本项目已逆的 App 签名是**两套独立系统**。

## 静态找到的登录相关符号(原生侧, 仅宿主/bridge)

- WebView URL: `https://www.xiaohongshu.com/web-login/native`(0x11647fed0), `/web-login/native`(0x11647ff20)
- 登录页类型: `RednoteLoginPage`(0x1159382a4), `RednotePhoneNumberLoginPage`(0x115938604), `MpLoginPage`, `ScanLoginPage`, `AuthScanLoginPage`
- 原生 VC/回调(宿主): `phoneLoginViewController`, `phoneLoginCallback`, `phoneLoginBlock`, `phoneLoginResultCallback`, `verifyCodeInputView`, `verifyCodeContainerView`, `verifyCodeFailed`, `guestNormalLoginPhoneBlock`, `authNormalLoginPhoneBlock`
- 一键登录(本机号): 中移 `quick_login_iOS` SDK(`log2.cmpassport.com`), 实测越狱机 `is_jail:2` 预取失败 → 走手动验证码
- 社交绑定/二次验证发码: `login_social_register_bind_phone_send_code`(埋点事件名, 非主登录路径)

原生侧**未发现独立的"手机登录 API 端点"**(如 /api/sns/passport/login), 仅 WebView 宿主 + bridge 回调。→ 登录 API 在 web JS 里。

## 要完整还原手机验证码登录, 三条路

1. **抓 WebKit.Networking 流量**(最直接): 修 `capture_login.py` 的 WebKit attach 时机(App 冷启动后轮询等 WebKit.Networking 进程出现再注入), 在设备上手动走一遍 登录页→输手机号→收码→提交, 抓到 web 登录 API 的请求+响应(发码端点、验证端点、web 签名头)。**这是当初要的"登录全链路包"的正确抓法。**
2. **逆 web 签名(x-s/x-t)**: 拉 `web-login/native` 页面 + 其 JS, 还原 web 签名算法(类似 xhs-web 爬虫的 x-s; 注意 x-s 有版本, v2/v3 可能含 VM/白盒)。配合抓包对拍。
3. **WebView 自动化**: 用 Fridi 驱动 WebView 注入手机号/验证码, 让网页自己签(不逆 x-s, 但需每设备一个手机号+真实短信码)。

## 与批量伪造设备的衔接

批量伪造设备(本项目已通: register→独立 gid→homefeed)是**游客态**。要做登录态批量(发帖/关注/完整首页数据), 需:
- 每伪设备一个手机号(接码平台)+ 走 web 登录拿到登录态 cookie/token
- 登录态写回 XHSDevice, 后续请求带登录会话

登录态是 homefeed 拿真实 items + 受保护动作的前提(参见 homefeed 406 分析: 游客态即便有 shield 也可能空 items)。
