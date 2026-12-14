# 线5 指纹自检综合报告（2026-12-15）

## F5 tls.peet.ws（TLS/JA3 指纹）
| 客户端 | JA3 | HTTP |
|---|---|---|
| requests | a48c0d5f95b1ef98f560f324fd275da1 | HTTP/1.1 |
| curl_cffi(chrome) | e34e8b7a598f58ac1d4af1aa96788c9b | h2 |
| curl_cffi(safari) | ecdf4f49dd59effc439639da29186671 | - |

**结论**：requests 的 JA3 是 python-ssl 特征（HTTP/1.1）——被反爬识别的根源；curl_cffi impersonate 完全复刻浏览器 TLS+h2。规避方案=换库一行。

## F1 sannysoft（Selenium 特征表，requests 视角）
38 行检测表：WebDriver=present(failed)、Chrome=missing(failed)——requests 无 JS 环境全部 fail（预期：协议端不执行 JS 天然"全红"，但服务端只看 UA 时可过）

## F2 incolumitas（IAB 视角）
关键：webdriverPresent=OK、WEBDRIVER=FAIL（部分检测通过部分暴露）；行为分类 0-1 分
**IAB（CDP）会暴露部分 webdriver 特征但比纯 Selenium 好**

## F3 CreepJS（IAB 视角，深度指纹）
- FP ID: 758750b2...（跨站追踪 ID）
- **Headless 检测：chromium: true，38% like headless**（IAB 被轻度识别）
- WebRTC IP 泄露：182.89.224.119（真实 IP）
- GPU: AMD Radeon 780M（硬件指纹泄露）
- 时区/语言/设备枚举全暴露

## F4 browserleaks（IAB 视角）
全维度字段清单采集（Canvas/WebGL/Fonts/Screen/WebRTC 泄露面确认）

## F6 pixelscan（IAB 视角）
**判定：Bot**（fingerprint mismatch——IAB 的 CDP 特征被识破）

## 综合规避方案
1. **TLS 层**：requests → curl_cffi impersonate（一行换库）
2. **JS 层**：IAB/CDP 会被 CreepJS(38%)/pixelscan(bot) 识别 → 真实 Chrome+Browser Bridge 扩展（非 CDP）
3. **协议端天然免疫 JS 检测**（不执行 JS）：适合 API 层无 JS 校验的站
4. **分层对抗**：curl_cffi（TLS）> 真浏览器扩展（JS 层）> undetected-chromedriver（弱于前两者）
