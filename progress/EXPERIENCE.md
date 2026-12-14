# Spiderbuf 挑战经验库

> 每题完成后追加经验总结，供后续题目复用。全平台通用规律沉淀在顶部「通用规律」，单题细节按题号记录。

## 通用规律（跨题复用）

### 平台结构
- 平台首页 https://spiderbuf.cn，挑战详情页 URL 形如 https://spiderbuf.cn/challenge/<slug>
- 每题一般有：说明页（HTML）+ 数据接口（HTML 页面或 API），成功标志是拿到目标数据（多为表格数据）
- 仓库根目录的 s01.py~s08.py、e01~e04.py、n01~n07.py、h01~h06.py、c01~c11.py 是参考实现（作者答案），遇到卡点可对照分析思路
- requests + lxml 是主力栈；Selenium 备用（E/N 系列多数不需要）

### 工作流（每题）
1. 用 curl/requests 看原始 HTML，找数据位置（表格/JSON/script）
2. 数据在 HTML → lxml 解析；数据不在 → 找 ajax 接口（DevTools 思路：看 script、fetch/xhr 痕迹）
3. 接口被拦 → 补 headers（UA/Referer/Cookie）→ 仍被拦 → 分析 JS 加密参数
4. 完成 = 脚本拿到目标数据（能复现、非一次性）

### 反爬对抗经验
- **S02 教训**：spiderbuf.cn 全站对无 UA 的 requests 返回 403。任何请求都带上标准浏览器 UA（这是后续所有题的基本功）
- **S07 乱码坑**：接口返回 `text/json` 无 charset 时 requests 会用 latin-1 猜解，中文全乱码。统一 `r.encoding='utf-8'` 再 `json.loads(r.text)`（或 `r.content` 手动解码）

### 解析经验
- **td 取文本**：S03/S06 的 td 内含 `<a>`/`<font>` 嵌套元素，`td.text` 只能取第一个文本节点，会漏数据。**统一用 `td.xpath('string(.)').strip()`** 取全部文本（空 td 如 `<td/>` 返回空串安全）
- **表格模板**：`//table//thead//th` 取表头 + `//table//tbody//tr` 逐行 + `./td` 取单元格，是全平台通用的表格解析模板
- **翻页识别**：S04 用 `?pageno=N` 查询参数，分页链接在 `//a[contains(@href,"pageno")]/@href`，取 max 得总页数
- **iframe 数据**：S06 数据在 `/challenge/inner` 内嵌页，外层页只给 `//iframe/@src`，需二次请求
- **ajax 数据**：S07 表格为空壳，数据来自内联 script 里的 `fetch('/challenge/iplist')`，直接 GET 该 JSON 接口即可
- **隐藏表单**：S08 页面有 `<form name="form_level" method="post">` + `<input type="hidden" name="level">`，解析 hidden input 的 name/value 后 POST 到 action 即返回数据页
- **登录表单模板**：E01/E02 form action=`/challenge/<slug>/login`，**payload 统一用 `{inp.get('name'): inp.get('value','') for inp in form.xpath('.//input[@name]')}` 提取所有 input**——E02 的隐藏 captchaId 就是这样自动带上的，漏一个字段登录必失败
- **翻页链接提取**：E03/E04 `//ul[@class="pagination"]/li/a/@href`；E04 有 trap 陷阱页（`class="item trap"`），必须 `[not(contains(@class,"trap"))]` 过滤，点了会被封 IP
- **验证码**：E02 用 ddddocr 识别数字验证码即可；环境坑：Pillow≥10 删 ANTIALIAS 需 monkey-patch LANCZOS，`DdddOcr()` 无 show_ad 参数
- **403 诊断法**：spiderbuf 403 常带空 body 且长度 0/159。仅 UA 403 → 先补 Referer（N01 一次验证通过）。不是所有题都查 Referer，N 系列开始出现
- **图片下载**：S05 `//main//img/@src` 是站内相对路径 `/static/...`，拼接域名下载，`content` 二进制写盘

## 单题经验

### S01
- 最简单：数据页=挑战详情页，服务端渲染表格，无反爬。GET+lxml 直接出
- 平台老 URL 模式 `https://spiderbuf.cn/web-scraping-practice/<slug>` 已 404，现用 `/challenge/<slug>`

### S02
- 无 UA → 403（159 字节错误页），带 UA → 200。注意 403 响应很短且无表格，可据此快速判断 UA 拦截

### S03
- 唯一考点：td 嵌套取文本。参考答案用 `td.xpath('string(.)')`，与我的解法一致

### S04
- pageno 1~5，每页 10 行，共 50 行。合并时注意循环终止条件（用分页链接的 max 页数判断，不要硬编码）

### S05
- 6 张 jpg 在 `/static/images/beginner/`，随机文件名。二进制保存即可

### S06
- iframe src=`/challenge/inner`，内页表格 td 有 `<a>`/`<font>` 嵌套（S03 考点的强化版）
- 内页是独立 HTML（5KB），可直接 requests

### S07
- `fetch("/challenge/iplist")` 返回 JSON 数组：ip/mac/name/type/manufacturer/ports/status
- 中文乱码是最大坑：`content-type: text/json` 无 charset → requests 用 latin-1 解码 → 必须手动 `r.encoding='utf-8'`

### S08
- 隐藏 form：`action="./scraper-via-http-post" method="post"`，`level=8`。POST 后返回渲染好的表格
- 动作解析模板：`{inp.get('name'): inp.get('value') for inp in form.xpath('.//input')}`

### E01
- 登录页 input 自带 `value="admin"/"123456"`（表单预填明文），解析即得凭据
- POST /login 直接返回 50 行胡润 500 强数据页

### E02
- **核心坑：隐藏字段 captchaId**（值=验证码 png 文件名），表单 4 字段：username/password/captchaSolution/captchaId
- 起初只传 3 个字段 15 次全失败；用「表单全 input 自动提取」模板一次成功
- ddddocr 对该站 5 位数字验证码识别率约 50%+，失败自动刷新重试即可

### E03
- 分页 URL 是随机 hex（/challenge/<slug>/<12位hex>）不可构造，只能解析页面上 pagination 链接逐个访问
- 5 页 × 10 行 = 50 行

### E04
- 直连快速访问 5 页通常没事；要点是识别 trap 陷阱页（class 含 trap）
-被封后走代理（参考答案：47.122.65.254:8080，可用性不保证）

### N01
- 失败链：仅 UA→403(空body) → 假设"缺 Referer" → 验证一次通过。403+空 body 是反爬升级信号，先补 Referer
- 数据非表格：div.container 下 h2+p×4（带"排名："等前缀需 replace 剥离）

### N02
- base64 图片在 `//img/@src` 以 `data:image/png;base64,...` 开头，`split(',',1)` 剥前缀→`b64decode`→写二进制。ext 可从 mime 取

### N03
- 失败链：连发两请求 → 第2个 403(空body) → 假设"≥1s 限频" → sleep 1.2s 验证 200
- 分页是编号路径 `/challenge/<slug>/<1..20>` 共 200 行，每页间 `time.sleep(1.2)`

### N04
- 失败链：参考实现的旧版 div xpath 在新版页面全空 → 换思路搜 h2 → 数据在页面内，评分被伪元素藏起
- 破解模式：`<span class="cls1 cls2">.</span>` + style 里 `.cls1::before{content:"9"}` `.cls2::after{content:"7"}` → 真实值=before+'.'+after；span 文本旁的"9.3"是干扰项
- 教训：参考实现的 DOM 路径可能过时（网站改版），结构变了先找数据特征（h2 电影名）再定位父容器
- 每次改脚本后必须重跑验证（本脚本曾因残留废代码报错，跑了才发现）

### N05
- 雪碧图破解四步：style 提取 background-image base64 + 各 class 的 background-position → PIL 按列 crop（列=-x偏移）→ 放大后 ddddocr 逐块识别 → class→数字映射拼 span 序列
- 失败链：数字识别对了但每块都输出全部 9 家估值 → 错因是 `h2.getparent().getparent()` 跳过了单个数据块（col-xs-6）直接到了列表容器 → 修为 `h2.getparent()`
- 教训：lxml 定位容器时先 print(parent.tag + class) 确认层级再取数；用已知数据（E01 胡润榜估值）交叉验证 OCR 结果
- 雪碧图偏移顺序故意打乱（-106 到 0 不按数字序），必须 OCR 识别而非按位置推断
