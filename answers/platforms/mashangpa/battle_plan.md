# 码上爬 18 题作战计划（注册后执行清单，2026-12-15 预研完成）

## 通用情报
- 所有题答案=数据包接口返回数组的求和（分页 20 页）
- 数据接口：GET /api/problem-detail/<n>/data/?page=N（登录态）
- 公共 JS：jquery/auto_block(webdriver+isTrusted行为)/base(分页UI)/crypto-js

## 各题作战方案（按难度排序）
| 题 | 考点 | 方案 | 备战状态 |
|---|---|---|---|
| 1 | 动态采集 | API 直调翻页求和 | ✅ 结构已知 |
| 2 | headers 验证 | 补 Referer/XRW 等头 | ✅ 元数据已知 |
| 3 | 浏览器调试 | 指纹处理（IAB/undetected） | ✅ 题面已知 |
| 4 | JS 逆向(无限debugger) | 协议端免疫/Never pause | ✅ 架构已知 |
| 5 | 屠龙刀 | wasm encrypt | ✅ 公式已破 16358+a+b//3 |
| 6 | 倚天剑 | 请求+响应双向加密 | 方法论已备（响应解密+请求签名） |
| 7 | 千山鸟飞绝 | 轻度混淆 | 方法论已备（obfuscator 套路） |
| 8 | 迷踪步 | JS 混淆加强 | 方法论已备 |
| 9 | webpack | 模块号定位扣代码 | 方法论已备 |
| 10 | 魔改算法 | 标准件+常量偏移 | 方法论已备 |
| 11 | wasm | encrypt.wasm 同款 | ✅ 公式已破 |
| 12 | 如来神掌 | **JSVMP** | ✅ 同题16 hook 打法 |
| 13 | 风火轮 | XHR header s/t 签名 | ✅ hook 方案 |
| 14 | 神枪手 | xhr.js hook | ✅ 同 13 |
| 15 | cookie 对抗 | cookie 生成/复用 | 方法论已备 |
| 16 | 仿电商加密 | PcSign h5st JSVMP | ✅ hook btoa(h5st+t) |
| 17 | 字体加密 | fontTools cmap+签名 | ✅ 模板已验证 |
| 18 | 模拟大厂算法 | actoken 轻混淆 | ✅ JSVMP hook |

## 执行顺序建议
1→2→3（简单）→5/11（wasm 已破）→17（字体模板）→4（协议端）→13/14（XHR）→15→16→18→9/10→12（JSVMP 同款）→6/7/8（混淆系）
