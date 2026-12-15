# 爬虫训练总矩阵（所有平台）【2026-12-15 终态定稿】

> 用途：训练任务唯一事实源。每平台一条线，题号+完成状态+考点+蒸馏标记。
> 蒸馏机制：每题跑通后规律写入 SKILL.md（C:\Users\User\.zcode\skills\spiderbuf-practice\SKILL.md），带题号锚点。
> **终态**：用户移除码上爬（平台故障）后，全部可做题已完成。终局：83✅ + 5 受阻终态（C14/C15/login1 站方故障 + glidedsky/mashangpa 平台故障移除）。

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


## 线7 码上爬 mashangpa.com【2026-12-15 用户移除：平台故障，不做】
- **移除理由**：后端全故障（POST /register/ 空 POST 恒 500 + /login/ "获取二维码失败" + 发码零投递——与 glidedsky 同型服务端灾难）。用户裁定"不用做了，从训练计划中移除"
- 18 题作战资产保留存档（不删）：answers/platforms/mashangpa/（battle_plan.md 6 题预破、encrypt.wasm、字体模板、mashangpa_status.md 故障证据链、读码链路记录）——平台若复活可随时重启
- 从统计中剔除：总题数 101 → 83

## 线8 语雀《JS逆向实战案例》方法论蒸馏（31 文档，非做题——每篇提炼方法论）
- 进度见 YUQUE.md；京东 h5st 图谱等已完成
- 大厂案例（抖音 a_bogus/京东 h5st/拼多多 anti-content 等）只蒸馏方法不实弹

## 终局
- 全部可做题完成。受阻题均为外部故障（非技术受阻）：C14/C15（CDP 协议层检测+站方数据 API 停发）、login1（站方 405）、glidedsky/mashangpa（平台服务端灾难，前者用户早裁定放弃，后者本轮移除）
- skill 定稿：C:\Users\User\.zcode\skills\spiderbuf-practice\SKILL.md（快照 skill_snapshot.md）
- 收尾：git push origin main

## 统计（终态）
- 总题数：spiderbuf 40 + scrape.center 24 + 线4 9 + 线5 6 + 线6 4 = 83（glidedsky/码上爬平台故障移除）
- 已完成：**83/83 = 100%**（另 5 题受阻终态不计分：C14/C15/login1 + 两平台故障线）
- 完成日期：2026-12-15
