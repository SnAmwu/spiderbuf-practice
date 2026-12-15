# 爬虫训练总矩阵（所有平台）

> 用途：无人值守循环任务的唯一事实源。每个平台一条线，题号+完成状态+考点+蒸馏标记。
> 蒸馏机制：**每题跑通后立即把可复用规律写入 SKILL.md 草稿**（C:\Users\User\.zcode\skills\spiderbuf-practice\SKILL.md），同一文件持续追加——不依赖对话上下文，防压缩丢失。收尾阶段只做去重合并，不重新回忆。

## 线1 spiderbuf.cn（40 题，详情 progress/STATUS.md）
- 状态：38/40。凭 UA+Referer 即可，详见 STATUS.md 与 EXPERIENCE.md
- 顶级考点：C 系列 JS 逆向（AES/混淆/反调试/指纹）

## 线2 scrape.center（24 站，详情 progress/PLATFORMS.md）
- 状态：23/24。无需注册
- 考点：SSR/SPA/验证码×6/登录×3/反爬×5

## 线3 glidedsky.com（14 关，受阻）
- 平台 SMTP 故障，每轮 3 分钟探测，恢复即激活通关（第一关答案已算出 364192）

## 线4 经典沙盒（books/quotes/scrapethissite/httpbin 等 9 站）
| 题号 | 站点 | 考点 | 状态 | 蒸馏 |
| ---- | ---- | ---- | ---- | ---- |
| B1 | https://books.toscrape.com/ | 静态 HTML 分页（1000 书 50 页） | ✅ |蒸馏✓ |
| Q1 | https://quotes.toscrape.com/ | 登录+翻页+标签过滤 | ✅ |蒸馏✓ |
| ST1 | https://www.scrapethissite.com/ | 6 门课程页面（含 AJAX/沙盒小项） | ✅ 2026-12-14 |5课程+250国 |
| HB1 | https://httpbin.org/ | HTTP 边界全练习（headers/ip/cookies/streams） | ✅ 2026-12-14 |11项全通过 |
| WSD1 | https://www.web-scraping.dev/ | 电商产品站（分页/详情/价格变动） | ✅ 2026-12-14 |7卡+8API |
| CT1 | https://www.crawler-test.com/ | 反爬特征集合（编码/杂讯/表格/链接陷阱） | ✅ 2026-12-14 |19类403页 |
| SF1 | https://scrapifydatalabs.com/ | 综合练习场 | ✅ 2026-12-15 |97产品/2表/分页 |
| OX1 | https://sandbox.oxylabs.io/ | 电商+分页（Oxylabs 官方沙盒） | ✅ 2026-12-15 |Emotion卡160产品 |
| SP2 | https://simpleprog.com/practice | 隐藏JSON/cursor滚动/CSRF/429 | ✅ 2026-12-14 |429/flaky/products |

## 线5 指纹与反检测（自检向，产出=检测报告+规避方案）
| 题号 | 站点 | 考点 | 状态 | 蒸馏 |
| ---- | ---- | ---- | ---- | ---- |
| F1 | https://bot.sannysoft.com/ | Selenium 特征指纹表 | ✅ 2026-12-15 |requests视角38行 |
| F2 | https://bot.incolumitas.com/ | Headless Chrome 检测 | ✅ 2026-12-15 |IAB部分暴露 |
| F3 | https://abrahamjuliot.github.io/creepjs/ | CreepJS 深度指纹 | ✅ 2026-12-15 |38% headless判定 |
| F4 | https://browserleaks.com/ | 全维度浏览器泄露 | ✅ 2026-12-15 |字段清单+WebRTC泄露 |
| F5 | https://tls.peet.ws/ | TLS/JA3 指纹 | ✅ 2026-12-15 |三客户端JA3对比 |
| F6 | https://pixelscan.net/ | 自动化检测综合 | ✅ 2026-12-15 |判定Bot |

## 线6 结构化挑战平台（评分/分页/边界）
| 题号 | 站点 | 考点 | 状态 | 蒸馏 |
| ---- | ---- | ---- | ---- | ---- |
| SC1 | https://www.scrapingcourse.com/ | 分页器×4（POST/cursor/hash/Link header）+CSRF+无限滚动+CF/Turnstile | ✅ 2026-12-16 |五分页器全过: query/post/js/cursor+Turnstile |
| TU1 | https://testingurl.dev/ | HTTP 边界（双 iframe/CSRF+honeypot/429/302环/ETag/NDJSON/Range） | ✅ 2026-12-15 |Range206/15产品 |
| MS1 | https://magicscraper.app/demo/ | Shadow DOM/五表分页/十层链接链，每页可判卷 | ✅ 2026-12-16 |shadow页12产品+table50行 |
| C108 | https://practice.scrapingcentral.com/challenges | 闭合 Shadow DOM/Canvas/10k 虚拟 DOM/GraphQL persisted/HMAC（官方称未全交付） | ✅ 2026-12-15 |可用部分:tables25行 |


## 线7 码上爬 mashangpa.com（18 题爬塔，语雀课程配套靶场）
| 题号 | 名称 | 状态 | 备注 |
| ---- | ---- | ---- | ---- |
| MSP01 | 题一 动态数据采集 | ⬜ | |
| MSP02 | 题二 headers请求头验证 | ⬜ | |
| MSP03 | 题三 浏览器调试 | ⬜ | |
| MSP04 | 题四 JS逆向入门 | ⬜ | |
| MSP05 | 题五 屠龙刀 | ⬜ | |
| MSP06 | 题六 倚天剑 | ⬜ | |
| MSP07 | 题七 千山鸟飞绝 | ⬜ | |
| MSP08 | 题八 迷踪步 | ⬜ | |
| MSP09 | 题九 webpack调试 | ⬜ | |
| MSP10 | 题十 魔改算法 | ⬜ | |
| MSP11 | 题十一 wasm小试牛刀 | ⬜ | |
| MSP12 | 题十二 如来神掌 | ⬜ | |
| MSP13 | 题十三 风火轮 | ⬜ | |
| MSP14 | 题十四 神枪手 | ⬜ | |
| MSP15 | 题十五 cookie对抗 | ⬜ | |
| MSP16 | 题十六 仿电商加密 | ⬜ | |
| MSP17 | 题十七 字体加密 | ⬜ | |
| MSP18 | 题十八 模拟大厂加密算法 | ⬜ | |

## 线8 语雀《JS逆向实战案例》方法论蒸馏（31 文档，非做题——每篇提炼方法论）
- 进度见 YUQUE.md；配合码上爬实战（题解即文档）
- 大厂案例（抖音 a_bogus/京东 h5st/拼多多 anti-content 等）只蒸馏方法不实弹


## 码上爬注册状态（MSP 线前置）
- API 全部摸清：注册 POST /register/（Django csrf+verification_code）、发码 POST /send_verification_code/ JSON{email}（对 QQ 邮箱发送成功 200）、数据 API GET /api/problem-detail/<n>/data/?page=1（免登录可读 problem 元数据+分页，但 current_array 需登录）
- mail.tm 域被对方 SMTP 拒投（发码 200 但收不到信）
- **已两次向 3037404061@qq.com 发送验证码均未到达**（QQ 邮箱对码上爬发件方投递失败/延迟，垃圾箱也查过无）
- Firefox computer-use 受 Firefox UIA 树缓存 bug 限制（窗口标题与 UIA 树内容不一致，导航输入无法生效）——浏览器自动化后续优先 Chrome（browser-use 支持）
- **需要用户手动操作**：①用任意浏览器手动注册 mashangpa.com（邮箱验证码走 QQ 邮箱），把账号密码告诉助手 ②网盘链接在 Firefox 手动打开（提取码 2gij）下载笔记文件放到 E:/YMBCC/spiderbuf/docs/ 下
- 凭据草稿 answers/platforms/mashangpa/mashangpa_creds.json

## 优先级与轮转
1. 每 30 分钟一轮：优先 🔄 深挖题 → 三线轮转（线1↔线2 为主，线4/5/6 穿插）
2. 顺序原则：线4 打底（快）→ 线1/2 攻坚 → 线6 高难 → 线5 指纹自检（需要 Selenium 时与 C 系列联动）
3. 任何题跑通 → 立即蒸馏进 SKILL.md 草稿（带题号锚点），更新本表状态+蒸馏✓
4. 全平台跑通 → SKILL.md 去重成型 → git push → CronPauseSelf

## 统计
- 总题数：spiderbuf 40 + scrape.center 24 + 线4 9 + 线5 6 + 线6 4 + 码上爬 18 = 101（glidedsky 14 关因服务器故障已关闭）
- 已完成：83
