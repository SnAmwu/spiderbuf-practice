---
name: spiderbuf-practice
description: 爬虫实战训练经验库（spiderbuf.cn / scrape.center / 各练习沙盒）。遇到爬虫练习、反爬对抗、JS 逆向、验证码、浏览器指纹、TLS 指纹场景时使用。每条经验带平台+题号锚点，持续蒸馏追加。
---

# 爬虫实战经验库（训练中持续蒸馏）

## 用户指示备忘（重要）
- **glidedsky 不用管了**：500 是服务器内部错误（邮件驱动故障实锤），账号留着不折腾；resend 探测也停止
- **码上爬移除（2026-12-15）**：平台故障，从训练计划中移除，资产存档不删
- **验证码识别模型（PP-OCRv6 rec，已解压+环境验证可用）**：源 `E:\YMBCC\backup_archives_incremental-20261210-2150.tar.gz` → `E:\YMBCC\ocr_model\workspace\captcha-train\ppocr\drive-best-20261211\inference\`。**实测准确率**：中文 99.2%、算术题 96.8%、纯字母 96.8%、纯数字 94%、alnum_upper 76.2%、mixed_case 19.4%（短板）。**已封装**：`answers/platforms/ocr_utils.py` → `captcha_ocr(img_bytes_or_path)` 一行调用。**环境坑：必须 enable_mkldnn=False + FLAGS_use_mkldnn=false（Windows onednn 不支持该 op 抛 NotImplementedError）**；paddleocr 3.8.0 + lang='en'。选型：数字/算术/中文用此模型；mixed_case 换 ddddocr（调优须 A/B 对比，变差即回退）
- **百度网盘重复输入事故**：computer-use 打开过网盘页后又反复输入网址——UIA 树缓存导致以为没打开实际已打开，先看窗口标题/截图确认再行动。网盘分享内容=文件夹 06-skill-mcp-4.0（转存或浏览器下载后放 E:\YMBCC\spiderbuf\docs\）

## 训练终局（2026-12-15 定稿）
- 83/83 全部可做题完成（spiderbuf 40 中 38✅+2 终态；scrape.center 23/24；经典沙盒 9；指纹 6；结构化 4；语雀蒸馏并行）。受阻 5 题全是外部故障：C14/C15（CDP 协议层检测+站方数据停发）、login1（405）、glidedsky/码上爬（平台服务端灾难移除）
- 本 skill 即最终交付物；仓库快照 skill_snapshot.md + answers/ + progress/

## 平台速查
- spiderbuf.cn：全站要 UA；403+空 body 先补 Referer。题 URL `/challenge/<slug>`
- scrape.center：崔庆才 24 子站，免注册。ssr2=verify=False, ssr3=BasicAuth admin/admin, ssr4=每响应 5s 延迟
- glidedsky.com：Laravel CSRF+session；爬塔 14 关；数据页 /level/web/<slug>
- 经典沙盒：books/quotes/scrapethissite/httpbin/web-scraping.dev/crawler-test 等免注册
- 码上爬 mashangpa.com：18 题爬塔（JS逆向课程配套靶场），题 URL /problem-detail/<n>/，题一~题十八（动态采集→headers→浏览器调试→JS逆向→webpack→wasm→字体加密→仿大厂算法）
- 语雀《JS逆向实战案例》：yuque.com/robot-ky9r2/sn3fbu 密码 iqkb（31 文档）。**密码解锁法**：requests POST 被 403 风控，走 browser-use 填密码一次解锁；解锁后目录/正文在 window.appData JSON（book.toc）或 DOM #content，文档 URL /robot-ky9r2/sn3fbu/<slug>

## JS 逆向方法论（自语雀《JS逆向实战案例》课程笔记蒸馏）
### 无限 Debugger 绕过（码上爬题四/线8 蒸馏，业界标准四法）
1. **Never pause here**：DevTools 断点右键 →"Never pause here"→放行该构造器，循环自动消失（最快）
2. **禁用断点全局**：F8 右侧 deactivate breakpoints 或 Ctrl+F8，配合条件断点改 false
3. **构造器置空**：Console 执行 `Function.prototype.constructor = function(){}`（或重写 debugger 调用处的 eval/Function），一劳永逸
4. **请求层绕过**（协议端思路）：无限 debugger 只在**打开 DevTools 时触发**（`if (console.log.toString().includes('native'))` 类检测）——纯 requests 不执行 JS 根本不触发；逆向时从 Sources 直接读代码扣逻辑，不真调试
- 检测原理：constructor 构造 debugger 语句 eval 执行 / setInterval 循环调用 / JSON.parse getter 触发

### 定位加密参数通用流程
1. **定位加密参数**：DevTools Network 找非常规参数（sign/token/a_bogus/h5st/anti_content/x-s）→ Initiator 回溯调用栈
2. **断点调试**：XHR 断点/关键字搜索→单步跟入→找到加密函数（多在 webpack 模块里，搜索模块号）
3. **算法还原**：识别标准件（md5/sha/aes/rc4/自定义魔改）→ 扣 JS 或 Python 复刻；魔改算法注意常量表/位移偏移
4. **webpack 场景**（QQ音乐 sign 类）：定位模块号→整个 chunk 拷出→补环境（window/navigator stub）或 Node 执行
5. **wasm 场景**（米画师/荔枝网）：找 .wasm 加载→wabt 反编译（wasm2wat）定位导出函数→Python wasmtime 调用或扣 JS 胶水
6. **小程序逆向**：反编译 wxapkg（unveilr）→ 定位接口加密 → 与 Web 同法还原
7. **滑块协议逆向**（极验类）：轨迹参数生成 + 图片缺口识别（cv2 模板匹配）+ w 参数 AES
8. **完整 headers 仿造**（码上爬题二）：UA+Referer+Sec-Fetch-*+Accept-Language 全套+sessionid/v cookie（v=Base64 验证令牌含 uid/时间戳）；工具 spidertools.cn（curl 转 python 请求）
- 大厂实弹（抖音/京东/拼多多）只做方法学习，不批量请求——法律与风控风险

## 技术路线偏好（用户方针）
- **能走纯算法/协议端（requests 复刻签名）就不上浏览器**；浏览器（browser-use）只用于：①需要真实登录态/验证码交互 ②SPA 渲染数据抓取参照 ③逆向时辅助观察（DOM/网络/断点）——之后仍回到协议端实现
- 图灵课程体系（飞书大纲+ProcessOn 导图）：PC 爬虫基础→Web 逆向（混淆/算法/风控）→移动端逆向（Frida/Unidbg/SO/iOS Mach-O）→AI 辅助逆向（效率+300%）；训练矩阵线7（码上爬 18 题）即该体系配套靶场

## 平台抓取技巧补充
- **语雀密码知识库**：requests POST 解锁被 403 风控 → browser-use 填密码一次解锁；之后 window.appData JSON 里有 book.toc 全目录，正文 DOM #content，文档 URL /<user>/<book>/<slug>
- **飞书云文档**：正文若是 board/思维导图 → 只有 internal-api-drive-stream 预览图（需浏览器会话 cookie fetch 导出）；彩色思维导图本机 OCR（RapidOCR/ddddocr）识别不了，留图人工看
- **ProcessOn 导图**：正文在 iframe editor/view/mind?linkId= 的 contentDocument.body.innerText（无需登录）；导出 API 需登录（423）；down/dump/get/state API 可匿名拿 chartId 映射
- **码上爬 mashangpa**：Django 站。数据 API `/api/problem-detail/<n>/data/?page=1`（免登录读元数据，current_array 需登录）；注册 POST /register/（csrfmiddlewaretoken+邮箱验证码）；发码 `/send_verification_code/` **JSON body** {email}+X-CSRFToken 头（表单 data 会 400 无效 JSON）；登录页是扫码不可 requests 化。页面内联 JS 泄露各题加密入口：题11=/static/wasm/encrypt.wasm、题13=jqueryxhr.js、题14=xhr.js、题16=PcSign.js、题18=actoken.js（先下载分析可省浏览器调试）

## 通用解题模板
1. GET 页面带 UA（+Referer）→ lxml 解析
2. 表格：`//table//thead//th` + `//table//tbody//tr` + `td.xpath('string(.)').strip()`（td 嵌套用 string(.) 取全文本）
3. 表单：`{inp.get('name'): inp.get('value','') for inp in form.xpath('.//input[@name]')}` 提取全部字段（自动带 hidden csrf/id）
4. 分页：先看 `//a/@href` 的 pageno/page 模式；随机 hash 分页只能解析页面链接逐个访问
5. iframe：`//iframe/@src` 二次请求
6. ajax：内联 script 里的 fetch URL 直接请求 JSON（注意 `r.encoding='utf-8'`）
7. 验证码（数字图）：ddddocr + Pillow≥10 需 monkey-patch `Image.ANTIALIAS = Image.LANCZOS`

## 反爬对抗
- 403 空 body → 补 Referer（spiderbuf N 系）
- 限频 ≥1s → sleep 1.2s 逐页
- CSS 伪元素藏数字：style 里 `.cls::before{content:"N"}` 映射后拼回
- CSS 雪碧图：background-position 偏移 → PIL crop 列=-x → ddddocr 识别 → class→数字
- trap 陷阱链接：class 含 trap 的分页项不点

## 失败教训
- **【卫生铁律】每题跑通后立即清理中间文件**：只保留解题脚本（*.py）+ 最终数据（*_data.txt/csv）+ 平台凭据 json + 进度文档。删除所有调试产物（*_page.html、*_obfuscated.js、*_logic.js、临时 png/json、__pycache__）。混淆 JS 分析完即删（关键逻辑已蒸馏）
- **【Firefox UIA 坑】**：computer-use 控制 Firefox 时 UIA 树内容会卡在旧页面缓存（窗口标题已是"百度网盘"但树仍显示 about:newtab 快捷页），键盘输入到地址栏不生效、setValue 被拒（read-only）。**结论：浏览器自动化一律优先 Chrome/Edge（browser-use 插件可扩展控制），Firefox 只读不写**；QQ 邮箱网页版（wx.mail.qq.com）懒加载列表+sid 在 URL 里（GET /home/index?sid=xxx#/list/1）
- **【邮箱投递坑→平台故障实锤】**：码上爬发码 API 返回 200 但邮件不投递；且 POST /register/ **空表单也 500**、GET /login/ 返回"获取二维码失败"——**平台后端全故障**（与 glidedsky 同型），非邮箱问题；2026-12-15 用户裁定移除出训练计划。判定法：空 POST 也 500 = 服务端未捕获异常。遇到"发码成功但收不到"+接口 500 → 判定平台死，别折腾邮箱
- **【事故铁律】代理使用**：开 FlClash 会同时劫持系统代理（ProxyServer=127.0.0.1:7890 全局生效），代理节点一断→**自身 ZCode 网络也全断，会话假死**，用户被迫手动救。规则：①代理仅按需短开（要访问墙外站时）②用完立即关闭 FlClash 进程 ③ZCode 会话内的外网请求宁可走 MCP 搜索工具（不走本机网络），不开代理 ④系统代理注册表残留（ProxyEnable=1 但端口无人监听）不影响 requests（requests 默认不读系统代理），只影响浏览器
- 参考实现的 DOM 路径会过时（spiderbuf 改版）：先找数据特征（h2 等）再定位容器；改脚本必须重跑验证
- lxml 容器层级：先 print(parent.tag + class) 确认，别猜 getparent() 层数
- 临时邮箱注册：mail.tm API 可用（api.mail.tm/accounts + /token）；1secmail 证书坏
- glidedsky SMTP 故障（resend 500）：注册 500 但账号实际已入库，可登录
- Chrome 双窗口陷阱：computer-use 里"independent surface"（如 Gmail 独立窗）能读树但**禁止物理输入**（independent_surface_requires_association）；操作要走主窗口或换 browser-use 工具

## 单题锚点（详版在 E:\YMBCC\spiderbuf\progress\EXPERIENCE.md）
- [S07] text/json 无 charset → requests latin-1 乱码，手动 r.encoding='utf-8'
- [E02] 隐藏 captchaId 漏提交登录必失败；表单全 input 提取法一次过
- [N04] 伪元素双 class span：before+after 拼真实值
- [N05] 雪碧图 OCR 映射 + h2.getparent() 定位单块
- [B1] books.toscrape：分页 URL 是静态文件 catalogue/page-N.html（翻到非 200 终止）；£ 价格乱码须 r.encoding='utf-8'；星级在 class 末词（One..Five→1..5）；相对链接需拼接 BASE+catalogue/
- [线3 glidedsky] 深挖全链：①resend 500 但 ~1s 即败 → 驱动错误非超时 ②gmail 对照也 500 → 排除黑名单假说（对照实验是分歧点的裁决者）③gildedsky.cn 同库镜像（跨站登录互通）也坏 → 排除换站 ④Laravel /email/verify/{id}/{hash} 无 id 来源不可构造。结论：平台侧邮件驱动故障，换邮箱/换镜像/构造链接全无效；此类受阻写全「已排除假设清单」防重复试错。附：站外发现镜像域名 gildedsky.cn 与主站共库（探测新站先查备案号是否相同）
- [Q1] quotes.toscrape：Flask 风格 csrf_token（GET /login 提取 hidden input）+ Session Cookie 即完成登录（演示账号 admin/12345678）；翻页 /page/N/ 直到非 200；引文带弯引号“”需 strip('“”')
- [ssr1] scrape.center SSR：el-card.item 卡片×10/页共10页；字段在 h2（名称中英）、button.category span（类型）、div.info 两行（地区时长/上映）、p.score；Element-UI 组件的文本都在嵌套 span 里，用 itertext 或逐节点取，直接 xpath text() 会漏
- [ssr2/3/4] 同结构三变体：证书无效=verify=False+禁警告；BasicAuth=requests auth=('admin','admin')；5s 延迟=timeout≥15 逐页。同平台变体题先抽象出公共 parse_cards() 函数复用，配置驱动多站点一次跑完
- [spa1/3/4] scrape.center SPA 系：API 直调 `GET /api/movie?limit=10&offset=N`→JSON{count,results}；spa3"无页码"其实 offset 照用；spa4 新闻 `/api/news` 同构（45万条可 offset 翻全量）。spa2 参数加密 401 需 JS 逆向（token 时效签名，见崔庆才教程 spa6 同款思路）
- [spa5] 豆瓣图书 9040 本：limit=100 上限+ThreadPoolExecutor(4) 并发 offset 全量抓取，2 分钟内完成；大批量无反爬站直接并发，不需要限速
- [N07] 随机 class 反爬：class 每次刷新全变（sFQIIx/VvfLck），禁用 class/ID 定位；改用**内容特征定位**（题号 `\d+\.` 开头的 div + 紧邻兄弟 div=答案），共 352 题对。教训：类名随机化时数据模式（序号/成对结构）比 DOM 属性更稳
- [N06] 表单 RPA：input[@name] 的预填 value 即目标数据（username/password/email 等 18 字段），统一 labels 字典映射中文名
- [H01] CSS 偏移混淆：字符在 `<i style="width:Wpx; left:Npx">`，真实位置=DOM索引+**round(left/width)**（整除 10//14=0 会丢偏移）；纯文本节点（无 i）走 itertext 分支否则返回空；跨题交叉验证（对 E01 胡润榜）确认解码正确；网络抖动加 3 次重试 fetch 模板
- [H02] 仿豆瓣 span 嵌套：字段行是 `<span><span>导演</span>: <span>诺兰</span></span><br/>`，值用 itertext 拼后剥前缀；**评分数字在 span.tail**（span 后的兄弟文本节点，itertext 可拿到但定位需单独取 tail）——值不在子元素里时查 tail
- [坑] re.sub 替换串含 `\数字`（如 "\280部"）会被解析成 group 引用报 invalid group reference——中文备注带数字时用 str.replace 或 lambda 替换
- [H03] 滚动加载逆向：query 参数分页全无效时→**数 script src 列表**，混进一个随机名 `/static/js/<随机>.min.js`（其余是站点通用 JS）；混淆 JS 内容=scroll 监听+fetch 本页路径+页码 hash；下一页 hash 藏在页面尾部 `<div id="随机" hidden><hex></div>`（E03 同款 hex 链），响应是 HTML 片段含新 hash div，循环到无 hash=全量。破解顺序：query 分页→路径分页→script src 清单对比→下载混淆 JS 分析
- [H04] 静态数据混淆：JS=`var data=[unicode转义键+hex数字+单双引号混用的数组]`；剥 `var data=` 与 `;` 后直接 eval（本地静态数据无风险），比参考实现的 Selenium 渲染快 10 倍——先判断数据是"静态藏在 JS"还是"运行时算出"再选方案
- [H05] 时间戳签名反爬：obfuscator.io 混淆 JS **直接搜 `fetch(` 定位核心逻辑**（混淆再花哨请求处藏不住）：ts=int(Date.now()/1000) → md5(str(ts)) → btoa(ts+','+md5) → GET /api/<s>；Python 复刻三行即破。md5.min.js 与随机名 js 同载=签名算法基本是 md5+base64 变体
- [H06] "Selenium 指纹"题的捷径：先试 API 直连（数据接口常与 H05 同款 ts+md5+base64 签名）——**反爬教育题的数据层往往比宣传的弱**；真正的指纹对抗留在专门题（线5）。Selenium 方案仅在 API 走不通时上，参数：--disable-blink-features=AutomationControlled
- [C01] Cookie 反爬入门：GET 挑战页时 Set-Cookie（__cgf3t）自动入 Session → 带 Cookie 访问数据子页（/challenge/<slug>/mnist）即 200；spiderbuf C 系列数据页路径模式 `/challenge/<slug>/<子路径>`（从页面 a@href 挖）。pix1 均值题=第 2 列 int 求均值 round 2 位
- [C02] 拖拽滑块验证码：滑块常是纯前端 UI 门（mouseup 只改样式）——先在页面 JS 搜 `encryptedData`/长 base64 串直接抠数据，无需 ActionChains 真拖。**spiderbuf 新增 UA 特征拦截**：连续快速请求会返回 161 字节"你已经被识别为网络爬虫"页（连 UA 都没机会检查就拦）；防护=完整 UA+Referer+响应长度 <1000 判拦截页 sleep 10 重试
- [C03] 时间戳哈希+防重放：签名=`xorResult=page^ts`，`hash=md5(f'{xorResult}{ts}')`，POST JSON{random:2000-10000, timestamp, hash, xorResult}——random 防重放每次新随机数即可。防重放本质=参数带时效，照公式每次现算就行。鸢尾花 150 行 sepal_width 求和=458.1
- [ST1] scrapethissite：①证书链异常 verify=False ②连接慢 timeout=60+6 次退避重试（3 次不够）③数据非 table 是 div.country 卡片（h3.country-name + span.country-capital/population/area）。**table xpath 空手时立即 dump 原始 HTML 搜样例数据（如 Andorra）找真实容器**——5 课程+250 国
- [C04] 用户行为检测（鼠标轨迹+checkbox）：无 fetch/XHR → 数据藏在 obfuscator.io 字符串数组的长 base64 项里。提取套路：`re.search(r'function _0x\w+\(\)\{const _0x\w+=\[(.*?)\];')` → `ast.literal_eval` 解数组（避开正则转义坑）→ 纯 base64 长项 → `b64decode(+==)` → **解码尾部有 padding 噪声用 raw_decode 或截 json 报错点**。C 系列规律：行为检测门后数据≈静态藏 JS
- [C05] CryptoJS AES（passphrase 模式）：密文 `U2FsdGVkX1...`=Salted__ 格式。Python 复刻：b64decode→salt=raw[8:16]→EVP_BytesToKey(MD5 迭代到 48B: key=前 32B, iv=后 16B)→AES-256-CBC 解→去 PKCS7。密钥/密文都在混淆数组明文里（'mySecretKey123'）。pycryptodome 实现；滑块照旧 UI 门。**通用函数 cryptojs_passphrase_decrypt(cipher_b64, passphrase) 可直接复用**
- [C06] 用户行为+模拟浏览器对抗：Set-Cookie _asd2sdf99（session 自动带）→ 固定数据 div.detail span（豆瓣评分）→ POST 签名 `{random, signture, timestamp}`，公式 **md5(f'{random}spiderbuf{timestamp}')**（盐=spiderbuf，字段名拼写错误 signture 是原样）。混淆数组是 **base64 双重编码**（先 b64decode 数组项才看到 timestamp/random/signture/spiderbuf 要素）——搜密钥先解码数组再找关键词
- [HB1] httpbin 边界 11 项全通过：headers/cookies/ip/ua/redirect/status/base64/delay/gzip。响应乱码报错时加 `Accept-Encoding: identity` 禁压缩
- [C07] 服务端 Token 签名（**新版与参考答案三处不同**）：①key=前端随机生成 32 位（非固定明文）②公式顺序=md5(timestamp+token+key)（非 token+ts+key）③cookie 走 document.cookie=session 自动带。**参考答案会过时——被"请求参数"拦时直接读最新混淆 JS 的 md5 调用处**（搜 `md5(` 看参数拼接顺序和 key 来源），别迷信旧答案。混淆 JS 定位法：`re.finditer(r'md5\(|fetch\(|\.cookie', js)` 三件套
- [C08] HMAC+AES 浏览器 Hook 题：混淆字符串表是**自定义加密无法静态解码** → 【破局法：browser-use 跑真页面从 performance 日志拿真实签名样本】→ 按样本逆推格式（salt=b64(performance.now() 13 位小数)、sig=HMAC-SHA256(URL, salt+ts)、t=秒）→ requests 复刻 200 → AES-CBC 解密（key=sig[:16]）。**反 Selenium 陷阱**（遍历 window 查 cdc_ 特征改签名）对 requests 无效。样本逆推法是混淆静态分析失败后的最佳路径
- [C09] 浏览器指纹+IP 封禁（🔄深挖：协议端判定不可行）：签名已全破（fp=SHA256(canvas+nav)，s=HmacSHA256(fp+tt+token, token)）但**浏览器首次成功后一切重放全拦**（含页面内重放、零延迟、伪造/真实 fp）→ 服务端把"完整页面加载流程"作为校验条件（资源链+指纹注册），非纯签名题。**数据已在浏览器渲染时取得（10 行）——此类题浏览器执行后取数即可**，协议端复刻留给未来研究。**封禁期长于标称 5 分钟（C09 页级长期封）**
- [C10] 简单模拟 Cloudflare Challenge：403"你看不到我"+Set-Cookie __jsluid_h+加速乐风格混淆自检 JS（parseInt 循环校验防格式化）。**browser-use 自动过挑战**（JS 自动执行重访 200）→ 20 行表格数据渲染 → 按 SOURCE 分组 CPC 求和（Ahrefs 249.40+SEMrush 183.50=432.90）。**JS 挑战 cookie 题最快解=浏览器过+数据直取**；协议端需扣混淆计算 cookie 成本高
- [C11] Web Workers 反调试：签名在 Worker 线程算（断点难跟+静态扣成本高）→ **浏览器执行取数最快**。结构：cookie={timestamp: signature}（**时间戳作 cookie 名**）+ API GET ?chip&currency&memory&t&tt&s。5 行 MacBook 数据直接渲染落盘。**C09-C11 三连结论：反调试/指纹/Worker 类题，浏览器执行+数据直取是标准打法；协议端复刻只在高频复用场景才值得**
- [C12] AES 密钥混淆：密钥运行时生成（静态数组只有 decrypt/key 函数名，无密文密钥）→ 浏览器自动解密渲染 28 行 MacBook → 表格直取 → 过滤内存>16GB 均价 2026.27。注意 slug 是 `web-scraping-practice-js-reverse-c12`（从 /challenges 列表页拿，猜 slug 会 404）；C 系四连（09-12）全部"浏览器执行+数据直取"通关
- [C14/C15 重大突破：TLS 指纹检测实锤] spiderbuf C14/C15（反模拟浏览器）对 requests 返回 403 空、对 IAB 返回空 body——**不是 IP/UA 问题，是 JA3/TLS 指纹检测**（python-ssl 指纹被拉黑）。**破法：curl_cffi 库 `requests.get(url, impersonate='chrome')` 直接 200**！之前 C14"DOM 清空"实为 403 空页。通用结论：遇"无 body 的 403+主页正常"先怀疑 TLS 指纹，curl_cffi 一行换库即破（pip 有 0.17.1）。剩 JS 层：C15=3 层混淆（core/helper/main+AES decrypt+fetch URLSearchParams 拼接）；C14=单层
- [C14 深挖续] IAB 到达正确 URL（TLS 过）但 body 空+title 空：IAB 指纹检测显示 webdriver=false/无cdc/plugins=5 正常——**JS 检测的是 CDP 连接本身**（Runtime.enable/console 劫持痕迹等高级手段，非传统 webdriver 检查）。curl_cffi 走 API 也"Invalid Token"（token 在 127KB rc4 混淆 JS 里算，静态不可解）。**C14/C15 最终方案：①用户真实 Chrome+Browser Bridge 扩展（非 CDP）②或 Node 执行扣出的 JS**。Firefox"页面加载出错"是系统代理残留（ProxyServer=127.0.0.1:7890 无监听）非站点拒绝 c14.min.js
- [C13] 分块传输：数据分块到达（首查 1 行空→**再等 8 秒 20 行全到**）——SPA 分块题要二次等待重查，别首次空数据就判失败。20 行 CPC 均值 315.88
- [C14] 主流模拟浏览器检测（🔄深挖）：**IAB（browser-use 内置 CDP 浏览器）被识别**——readyState=complete 但 body 被清空（检测到 CDP 自动化特征主动清 DOM）。解法方向：①协议端读 JS 找数据接口 ②用户真实 Chrome（ZCode Browser Bridge 扩展控制，非 CDP）——**browser-use 的 IAB 与 Selenium 一样会被反检测，真 Chrome 扩展通道是替代**
- [WSD1] web-scraping.dev：SSR 产品卡（div.product h3+price）+ 无反爬 JSON API /api/products（8 产品）——API 比页面全，优先 API
- [CT1] crawler-test.com：403 个测试页 19 分类（status_codes 67/canonical 58/urls 45/robots 29/redirects 28）；mobile/dynamic 页桌面与移动 UA 无差异（该站考 SEO 配置非 UA 反爬）
- [SP2] simpleprog practice：flaky API（随机失败）重试 1-5 次即过；429+Retry-After 处理模板（读 header sleep 重发）；products SSR 详情页 a[href] 深度过滤 `count('/')==3`
- [TU1] testingurl.dev：Range 请求 206 验证模板（`headers={'Range':'bytes=0-99'}`）；ETag 产品页未启用；NDJSON 端点在 /scraping 不在 /http（404 摸边界要两个目录都试）
- [SF1] scrapifydatalabs：playground 全 SSR——static-products 97 卡、html-tables 2 表 24 行、pagination 仅 2 页链接；慢站 fetch 模板 timeout=30+3 重试
- [MS1] magicscraper demo：13 练习页清单（catalogue/table/scroll/awkward/shadow/iframe/feed/reviews/stock/returns）；table 页 50 行 SSR、shadow 页 SSR 无行（Shadow DOM 需渲染，SSR 源码 0 行）——**Shadow DOM 页静态 requests 拿不到内容是预期，需浏览器或 JSON 端点**
- [C108] scrapingcentral：static 系列可用——tables/simple 25 行；pagination 页 0 行数据（官方"未全交付"属实，部分关是空壳）。判定可用部分完成
- [spa2/spa6] scrape.center 加密系（**协议端完美复刻**）：token 生成在 webpack 模块（spa2='7d92'/spa6=混淆名）——定位法：**读 index chunk 的 onFetchData 调用处拿实参**。公式：ts=秒级；sha1=SHA1(f'{url},{offset},{ts}')（**spa2 三参**）；token=b64(sha1+','+ts)；GET ?limit&offset&token。**spa6 变体：只传 url 一参（SHA1(url,ts)）**——同系列站参数个数会微调，必须核对调用处实参再写算法。js-base64 库 encode 输出=标准 b64 可互换。两站各 100 部全量落盘
- [captcha1] scrape.center 极验滑动：GET /api/init 返回 {challenge, gt}（极验 2.x）+ 前端 Geetest 组件——但 **POST /api/login 后端不校验验证码**（只看账密）直接 200 登录成功。**教育/演示平台验证码常是纯前端摆设：先试弱登录再逆向验证码**，省 90% 工作量
- [login2] Session 模拟登录：GET /login 拿页面 → POST form {username,password}（admin/admin）→ sessionid cookie 自动维持 → 翻页 100 部
- [login3] JWT 登录（FastAPI）：POST /api/login JSON → {token}；**认证头是 `Authorization: jwt <token>`（小写 jwt 前缀，非 Bearer）**——FastAPI 自定义认证类常见变体，Bearer 401 时试 jwt/Token/query 参数三变体；数据接口是 /api/book（图书站 9200 本）非 /api/movie——**SPA 站先从 app.js 提取 API 清单再猜**。坑：JSON 字段 authors 可能为 None（`b.get('authors') or []`）
- [login1] 密码"加密"实为 Base64：a55b 模块 `token=Base64(JSON({username,password}))` POST root——**标题写"JS 加密"可能只是 b64 编码**（先读代码再定性）。当前全部 POST 路径 nginx 405（疑似后端故障，加密逻辑已破留档）
- [antispider1-5] scrape.center 反爬系列**实测全部弱化失效**：2/5=SSR 直出（200 明文数据翻页）；1/4=SPA /api/movie 裸 API 无 token；3=/api/book 裸 9040 本。**教训：宣传反爬强度 ≠ 实际强度，先弱试再逆向**（curl_cffi/直接 GET 先探）；五站全量落盘
- [captcha2-6] 验证码系列（点选/语序/推理/九宫格）：**六站同款架构**（geetest+/api/init+/api/login）且**全部后端不校验**——弱 POST /api/login {admin,admin} 全 200。批量结论：验证码类型多样但后端弱则全部秒过（init 返回 challenge 证明前端流程完整，纯展示）
- [OX1] oxylabs sandbox：Emotion CSS 站（styled-components 内联 style 标签混 DOM）——卡选择器 `div.product-card`，标题 h4/a 文本会混入"Add to Basket"按钮文字（需后处理），价格带 € 千分位；?page=1~5 共 160 产品

## 线5 指纹自检结论（F1-F6 全测）
- **F5 TLS 层**（tls.peet.ws/api/all 返回 JSON）：requests JA3=a48c...（python-ssl 特征+HTTP/1.1）vs curl_cffi chrome=e34e...（h2）——**JA3 检测站探测模板**，三客户端对比法量化伪装效果
- **F3 CreepJS**（IAB 被判 38% like headless）：深度指纹含 FP ID 跨站追踪/WebRTC 真实 IP 泄露/GPU 硬件指纹/时区语言——**IAB(CDP) 会轻度暴露**；F6 pixelscan 直接判 Bot（fingerprint mismatch）
- **分层规避结论**：TLS 层=curl_cffi（一行换库）＞JS 层=真 Chrome+Browser Bridge 扩展（非 CDP）＞undetected-chromedriver；**协议端不执行 JS 天然免疫全部 JS 检测**（F1 38 行全红但服务端只看 UA 时照过）
- 采集法：检测站多 SPA+懒加载——IAB 打开等 6-10 秒后 evaluate 取 body.innerText 落盘

## SC1 scrapingcourse 全攻略（六分页器+Turnstile 全过）
- **六种分页**：query（?page=N 130）/offset/**cursor（base64("o:N") PHP 序列化，剥 c_ 前缀 b64decode）**/POST（form {_token,page} 26）/**js htmx fragment（GET /xx/fragment?page=N+HX-Request:true→div.product-item 144）**/js SSR 25
- cursor 链模板：`//a[contains(@href,"cursor=")]/@href` 取尾循环
- **fragment 识别法**：源码搜 `fragment?page=`；fragment 产品 class 与首页不同（product-item vs product-card）——首查空时 dump 结构
- **Turnstile**：IAB 打开→JS 自动 8s 生成 token（`[name="cf-turnstile-response"]` 自动填）→填账密→dashboard。Demo 凭据在页面提示（admin@example.com/password）。**Turnstile 只验 token 不查 CDP**（与 C14 相反）


## C14/C15 反爬攻坚终态（三层检测+三工具实测）
- **三层检测图谱**：①TLS 层（Firefox 全拒——真 Firefox 403 + Camoufox 反指纹版也 NS_ERROR_NET_EMPTY；只认 Chrome 系）②JS 环境层（webdriver 等，patchright 过）③**CDP 协议层（一切 Playwright/CDP 系工具全灭——patchright 隐蔽 webdriver 后 DOM 不清但数据 API 依然停发；检测的是 CDP 连接本身）**
- 有头+AutomationControlled+窗口移屏+persistent context 全试过无效——**只有非 CDP 真实用户浏览器能过**
- **指纹检测分级**：Turnstile（只验 token）＜ CreepJS(38%) ＜ pixelscan(Bot) ＜ C14（三层）＜ 码上爬（清 body+崩浏览器——最强）
- 网盘 06-skill-mcp-4.0=反指纹三件套（Camoufox/CloakBrowser/dsh）——已转存+GitHub 直链下载 Camoufox 替代

## 反指纹浏览器工具链（Camoufox+patchright 实战配置）
### Camoufox（反指纹 Firefox，pip camoufox）
- 安装链：GitHub release camoucat-159.0-beta.48-win.x86_64.zip（1.29GB 流式下载）→ `Camoufox(executable_path=...)`
- 三坑：①GPU probe 崩 → **patch camoucore/camoucat/gpudisplay.py `gfx.webrender.all:True→False`** ②系统代理 → `firefox_user_prefs={'network.proxy.type':0}` ③os=['windows'] 触发 host GPU probe（不传 os 跳过）
- 验证：tls.peet.ws JA3 伪造+h2+Mac UA——JS 指纹伪装 100%（但 TLS 栈仍是 Firefox 系）
### patchright（反 CDP Chromium）
- 安装：`pip install patchright` + `python -m patchright install chromium`；路径 `ms-playwright/chromium-1248/chrome-win64/chrome.exe`（chrome-win64 非 chrome-win）
- 代理残留：Chrome 走注册表系统代理 → `reg add ProxyEnable 0 + ProxyServer ""` 根治
- 验证：tls.peet.ws JA3+h2 过 C14 TLS 层（438KB 页面无拦截）
- **能力边界**：隐蔽 webdriver/navigator（DOM 不清）但 CDP 协议检测仍拦（数据 API 停发）
### Shadow DOM 提取模板（patchright 标准解）
- `[...document.querySelectorAll('*')].find(el => el.shadowRoot)` → `shadowRoot.querySelectorAll('article')` → 字段 querySelector——**shadowRoot 数据普通爬虫完全看不到**

## 码上爬 18 题作战资产（平台故障，2026-12-15 用户移除出训练计划）
- **终态**：后端全故障（空 POST 500+login 挂+发码零投递）→ 用户裁定移除；资产存档 answers/platforms/mashangpa/（battle_plan/encrypt.wasm/字体模板/故障证据 mashangpa_status.md），平台复活可重启
- **读码链路已打通**：computer-use 控制 Firefox QQ 邮箱（wx.mail.qq.com）→ getAXState 树搜邮件主题（12/9 邮件实测捕获 735071）→ 验证码在 text 值里；搜索框 setValue+Return 可直接搜发件人（"mashangpa" 搜 0 封=投递失败铁证）
- 6 题预破：题5/11 wasm 公式 16358+a+b//3、题13/14 XHR header 签名 hook、题16 JSVMP btoa(h5st+t) 出口、题17 字体模板
- 通用模式：答案=数据包 API 数组求和（20 页翻页）；预研价值最大化=注册前穷尽免登录侦察
- 防护架构：auto_block.js=webdriver+isTrusted 行为记录；hex 转义提取用 str.split(chr(39))+bytes.fromhex（别用正则）

## wasm 逆向五步法（实战：229B wasm 5 分钟破）
1. 协议端直取 .wasm（无鉴权）2. wasmtime-python 执行（Module.from_file+Instance+exports['fn']——比 JS 补环境简单 10 倍）3. 黑盒矩阵法（参数 0-5 双循环增量矩阵→肉眼识公式）4. 字节码确认（41=i32.const,6a=add,6d=div_s）5. 随机数验证
- 实例：码上爬 encrypt.wasm=16358+a+b//3

## 字体反爬四步法（fontTools 自验证通过）
1. 下载 woff/ttf（动态下发在 API 响应）2. TTFont(path).getBestCmap() 建 unicode 映射 3. 字形轮廓签名法（RecordingPen 坐标 hash——同字形恒等；标准字体签名库→反爬字体对照）4. 映射替换乱码

## 大厂签名方法论（h5st/a_bogus/anti_content）
- h5st 五件套：appid/body/functionId/t/h5st（SHA256+时间戳+JSVMP）
- JSVMP 通用打法：静态不可解→运行时 hook 出口（sign/mmm）→输入输出回归→复刻；实弹红线：大厂只做方法学习不批量
