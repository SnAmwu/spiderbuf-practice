# Spiderbuf 挑战进度表

## 状态说明
- ⬜ 未开始 | 🔄 进行中 | ✅ 完成 | ⚠️ 受阻(原因)

## 挑战列表（按难度递进顺序执行）

### 入门 S 系列
| 题号 | 名称 | URL | 状态 | 完成时间 | 备注 |
| ---- | ---- | ---- | ---- | ---- | ---- |
| S01 | requests库及lxml库入门 | https://spiderbuf.cn/challenge/requests-lxml-for-scraping-beginner | ✅ 2026-12-14 |完成 |
| S02 | http请求分析及头构造使用 | https://spiderbuf.cn/challenge/scraper-http-header | ✅ 2026-12-14 |完成 |
| S03 | lxml库进阶语法及解析练习 | https://spiderbuf.cn/challenge/lxml-xpath-advanced | ✅ 2026-12-14 |完成 |
| S04 | 分页参数分析及翻页爬取 | https://spiderbuf.cn/challenge/web-pagination-scraper | ✅ 2026-12-14 |完成 |
| S05 | 网页图片的爬取及本地保存 | https://spiderbuf.cn/challenge/scraping-images-from-web | ✅ 2026-12-14 |完成 |
| S06 | 带iframe的页面源码分析及数据爬取 | https://spiderbuf.cn/challenge/scraping-iframe | ✅ 2026-12-14 |完成 |
| S07 | ajax动态加载数据的爬取 | https://spiderbuf.cn/challenge/scraping-ajax-api | ✅ 2026-12-14 |完成 |
| S08 | http post请求的数据爬取 | https://spiderbuf.cn/challenge/scraper-via-http-post | ✅ 2026-12-14 |完成 |

### 进阶 E 系列
| 题号 | 名称 | URL | 状态 | 完成时间 | 备注 |
| ---- | ---- | ---- | ---- | ---- | ---- |
| E01 | 用户名密码登录爬取后台数据 | https://spiderbuf.cn/challenge/scraper-login-username-password | ✅ 2026-12-14 |完成 |
| E02 | 带验证码的登录爬取 | https://spiderbuf.cn/challenge/web-scraping-with-captcha | ✅ 2026-12-14 |完成 |
| E03 | 无序号翻页 | https://spiderbuf.cn/challenge/scraping-random-pagination | ✅ 2026-12-14 |完成 |
| E04 | 被屏蔽IP后使用代理服务器爬取页面 | https://spiderbuf.cn/challenge/block-ip-proxy | ✅ 2026-12-14 |完成 |

### 进阶 N 系列
| 题号 | 名称 | URL | 状态 | 完成时间 | 备注 |
| ---- | ---- | ---- | ---- | ---- | ---- |
| N01 | User-Agent与Referer校验反爬 | https://spiderbuf.cn/challenge/user-agent-referrer | ✅ 2026-12-14 |需Referer+UA |
| N02 | 使用Base64编码的图片爬取与解码还原 | https://spiderbuf.cn/challenge/scraping-images-base64 | ✅ 2026-12-14 |base64解码 |
| N03 | 限制访问频率不低于1秒 | https://spiderbuf.cn/challenge/scraper-bypass-request-limit | ✅ 2026-12-14 |sleep 1.2s限频 |
| N04 | CSS伪元素反爬 | https://spiderbuf.cn/challenge/css-pseudo-elements | ✅ 2026-12-14 |style伪元素映射 |
| N05 | CSS Sprites（雪碧图）反爬 | https://spiderbuf.cn/challenge/css-sprites | ✅ 2026-12-14 |雪碧图切块OCR |
| N06 | 网页表单爬取（RPA初阶） | https://spiderbuf.cn/challenge/scraping-form-rpa | ✅ 2026-12-14 |表单18字段 |
| N07 | 随机CSS样式类名，无Element ID | https://spiderbuf.cn/challenge/random-css-classname | ✅ 2026-12-14 |结构定位352题 |

### 高级 H 系列
| 题号 | 名称 | URL | 状态 | 完成时间 | 备注 |
| ---- | ---- | ---- | ---- | ---- | ---- |
| H01 | CSS样式偏移混淆文本内容的解析与爬取 | https://spiderbuf.cn/challenge/scraping-css-confuse-offset | ✅ 2026-12-14 |round(left/width)解码 |
| H02 | 高分电影列表复杂页面的解析（仿豆瓣电影）| https://spiderbuf.cn/challenge/scraping-douban-movies-xpath-advanced | ✅ 2026-12-14 |span+tail 80部 | |
| H03 | 网页滚动加载的原理及爬取 | https://spiderbuf.cn/challenge/scraping-scroll-load | ✅ 2026-12-14 |hidden hash链25部 | |
| H04 | js加密混淆及简单反调试 | https://spiderbuf.cn/challenge/javascript-confuse-encrypt-reverse | ✅ 2026-12-14 |unicode转义eval 30条 | |
| H05 | js逆向破解时间戳反爬 | https://spiderbuf.cn/challenge/javascript-reverse-timestamp | ✅ 2026-12-14 |md5+base64签名 20条 | |
| H06 | 初识浏览器指纹：Selenium是如何被反爬的 | https://spiderbuf.cn/challenge/selenium-fingerprint-anti-scraper | ✅ 2026-12-14 |API直连同款签名 | |

### 高级 C 系列（JS 逆向）
| 题号 | 名称 | URL | 状态 | 完成时间 | 备注 |
| ---- | ---- | ---- | ---- | ---- | ---- |
| C01 | 尝尝甜头：Cookie 反爬虫 | https://spiderbuf.cn/challenge/scraper-practice-c01 | ✅ 2026-12-14 |Session自动带cookie | |
| C02 | 拖拽式滑块验证码反爬虫 | https://spiderbuf.cn/challenge/scraper-practice-c02 | ✅ 2026-12-14 |前端滑块门base64直取 | |
| C03 | 时间戳哈希签名 + 随机数防重放反爬虫 | https://spiderbuf.cn/challenge/scraper-practice-c03 | ✅ 2026-12-14 |xor+md5签名 150行 | |
| C04 | 用户行为检测反爬虫 | https://spiderbuf.cn/challenge/scraper-practice-c04 | ✅ 2026-12-14 |数组base64直取 | |
| C05 | AES加密及拖拽式滑块验证码反爬虫 | https://spiderbuf.cn/challenge/scraper-practice-c05 | ✅ 2026-12-14 |EVP+AES复刻解密 | |
| C06 | 用户行为检测及模拟浏览器对抗 | https://spiderbuf.cn/challenge/scraper-practice-c06 | ✅ 2026-12-14 |base64数组+md5签名 | |
| C07 | 服务端 Token 及 API 参数签名 | https://spiderbuf.cn/challenge/scraper-practice-c07 | ✅ 2026-12-14 |随机key+新公式 | |
| C08 | Selenium高级对抗及浏览器 Hook 反调试 | https://spiderbuf.cn/challenge/scraper-practice-c08 | ✅ 2026-12-14 |样本复刻HMAC+AES | |
| C09 | 浏览器指纹检测及爬虫 IP 封禁 | https://spiderbuf.cn/challenge/scraper-practice-c09 | ✅ 2026-12-14 | | |
| C10 | 简单模拟 Cloudflare Challenge | https://spiderbuf.cn/challenge/scraper-practice-js-reverse-c10 | ✅ 2026-12-14 |浏览器过JS挑战 | |
| C11 | Web Workers 多线程反调试 | https://spiderbuf.cn/challenge/scraper-practice-js-reverse-c11 | ✅ 2026-12-14 |Worker浏览器执行 | |
| C12 | AES 密钥混淆与 Selenium 高级对抗 | https://spiderbuf.cn/challenge/web-scraping-practice-js-reverse-c12 | ✅ 2026-12-15 |AES运行时密钥浏览器取 | |
| C13 | API 参数签名与分块传输 | https://spiderbuf.cn/challenge/web-scraping-practice-c13 | ✅ 2026-12-15 |分块传输等8秒 | |
| C14 | 主流模拟浏览器检测对抗 | https://spiderbuf.cn/challenge/anti-simulate-web-browser | 🔄 TLS已破（curl_cffi）；IAB webdriver=false仍被清DOM=高级CDP检测；需用户Chrome扩展通道或深度逆向127KB rc4混淆 | |
| C15 | 多脚本文件混淆反调试 | https://spiderbuf.cn/challenge/web-scraping-practice-multiple-encrypt | 🔄 curl_cffi过HTTP层；3层JS（core/helper/main+AES）静态逆向中 | |

## 统计
- 总题数：40
- 已完成：38
