# 语雀21站实战对照笔记（自解→对照循环）

> 规矩：解题阶段禁读文档；数据到手后才开答案对照。
> 每站记录：自解打法→文档答案打法→吸收点→可复用经验。

## 站1 当当网 ✅ 2026-12-16
- **自解（30 分钟，纯协议端）**：搜索页 `search.dangdang.com/?key=python` GBK HTML 直取（列表在 `component_59` ul 里 li 切分）；价格异步→详情页 `product.dangdang.com/{id}.html` 的 `<p id="dd-price">¥xx` 补全。60 本+10 价全落 `dangdang_final.json`。零浏览器零验证码。
- **文档答案（题目其实是登录滑块，不是搜索）**：getRankey→getSlidingVerifyCode（ddddocr slide_match 定位）→checkSlidingVerifyCode（AES 加密 point_json+签名）。
- **吸收**：①签名架构 `signPayload`：参数字典序拼 canonical→MD5→AES-CBC(rankey) 加密为 sign；②`buildCanonicalString` 排序+URLSearchParams+decodeURIComponent；③永久 ID `generatePermanentId`（时间戳+双随机+`DDClick521` 后缀 MD5 取 6 位）；④Node `run_js` subprocess 复刻模式；⑤滑块 `ddddocr.slide_match(piece,bg,simple_target=True)` 比例换算。
- **教训**：**先读题再动手**——我把它当搜索题打，文档考的是登录链。对照前先确认目标场景（看文档标题+图），避免打错题。

## 站2 成都理工大学 ✅ 2026-12-16
- **自解（协议端→浏览器兜底，约 1.5h）**：zs.cdut.edu.cn 全站**瑞数5代**（412 $_ts 挑战+无限debugger+CDP attach 检测清空 body）。协议端 requests 全 UA 拦死；js-reverse/DrissionPage 接管已污染实例均被识破（挑战 JS 跑完但 body 被清空 39 字节）。
- **破法（最终）**：`subprocess.Popen(chrome.exe --remote-debugging-port=9223 --user-data-dir=<全新目录> <目标URL>)` 起**全新无污染实例**→等 14s 挑战自然完成（无 attach 状态）→CDP WebSocket **只读** `Runtime.evaluate` 取 outerHTML→批量 `Page.navigate`+等待循环收割 21 学院 65 专业。**CDP attach 本身=污染源**，导航前不 attach、只读时短连，瑞数全程放行。
- **文档答案**：DrissionPage（接管+窗口最大化+反检测JS注入+人类行为模拟滚动）+ 5 秒关键等待 + cookies→urllib 转协议端。与我的差异：文档用人类行为模拟骗放行，我用**干净实例+挑战期不 attach**——本质都是"让瑞数认为没人调试"。
- **吸收**：①DrissionPage 人类行为模拟（随机滚动 300-800px/0.5-1.5s 间隔/身体点击）应对行为检测；②文档的异常处理矩阵（412→补 Referer/X-Requested-With）；③瑞数 cookie 绑 TLS 指纹不能跨客户端复用（requests 注入必 400）——**瑞数要么纯浏览器采，要么 VM 复刻挑战**。
- **可复用经验**：`subprocess 全新 Chrome 实例 + 等挑战自完成 + CDP 只读 DOM` 是瑞数类站的最经济破法（避开 attach 污染），采完杀进程即可。

## 站3 清华大学登录 ✅ 2026-12-16
- **自解（40 分钟，纯协议端）**：id.tsinghua.edu.cn 统一认证。DOM 里 `#sm2publicKey`（hex 04 开头公钥）+ `/v2/dist/doubleauth/sm2Util.js`（webpack）。算法：`"04"+sm2.doEncrypt(密码, pub, cipherMode=1)` = **SM2-C1C3C2**。Python `gmssl.CryptSM2(public_key=pub[2:]).encrypt()` 逐字节同构复刻。真实 form `action=/do/off/ui/auth/login/check` 字段 `i_user/i_pass/sm2pass`。**提交假账号 → 服务端返回「您的用户名或密码不正确」**=密文被正确解密进密码比对，整链验证通过。
- **文档答案**：同算法（同公钥同 cipherMode），用 Node 跑 sm2Util.js。我的差异：Python gmssl 直复刻免 Node。
- **吸收**：gmssl 库（pip）国密复刻首选；SM2 cipherMode 必须对（1=C1C3C2，0=C1C2C3），错则服务端解密失败；公钥 hex 传 gmssl 要去掉 04 前缀。
- **可复用**：清华系统一认证（id.tsinghua.edu.cn 全家）密码提交三件套：公钥（DOM 元素）+ sm2pass（04+hex）+ form/check 端点。

## 站4 武汉大学登录 ✅ 2026-12-16
- **自解（30 分钟，纯协议端）**：cas.whu.edu.cn CAS 5.x。`encrypt.js`（未混淆！）算法：`AES-128-CBC(randomString(64)+密码, salt, randomString(16))` Base64 输出；字符表 `ABCDEFGHJKMNPQRSTWXYZabcdefhijkmnprstwxyz2345678`（去易混字符）。salt=**pwdFromId form 内无名 hidden input**（qr form 的 pwdEncryptSalt 是另一个，别搞混）。Python Crypto 复刻 100% 同构。
- **文档答案**：**与自解完全一致**（同算法同字符表同 salt 机制）——独立复刻命中标准答案。
- **坑**：武大页面有 4 个 form（qr/loginFromId/phoneFromId/pwdFromId），各自 hidden 不同；提交必须用 pwdFromId 的 execution/cllt/dllt 字段，否则 500。
- **可复用**：CAS 5.x 高校全家桶（武大/华科/川大等）密码加密都是这套 encrypt.js，Salt 每会话变、藏 form hidden 无名 input 里。

## 站5 重庆大学登录 ✅ 2026-12-16
- **自解（50 分钟）**：my.cqu.edu.cn 瑞数 412 → **站2 破法直接复用**（subprocess 全新 Chrome 9224 端口+全新 profile+15s 自挑战+CDP 只读）一击通过，266KB 登录页到手。加密在 Angular `main-es2015.js`：`AES-ECB-PKCS7(密码, b64decode(#login-croypto 元素值))`，key 16 字节随会话下发。loginNew.js 另有 xhr 级信封加密（随机 AES key RSA-2048 TERMINAL_RSA_PUBLIC_KEY 加密放 privateKey header）——页面级密码用前者，API 级用后者。Python 复刻 ECB+自解验证通过。
- **文档答案**：AES-128-CBC+pwdDefaultEncryptSalt（CAS 老版，同武大）——**文档滞后**，现网已改 Angular 新平台。我打到的是现役算法。
- **可复用**：①瑞数破法跨站复用零成本验证成功（站2→站5 秒过）；②「login-croypto DOM 元素当 AES key」模式（Angular 新 CAS）；③文档答案可能滞后，现网逆向优先。

## 站6 喜马拉雅音频链接 ✅ 2026-12-16
- **自解（协议端 90%）**：① track 清单 `GET /revision/album/v1/getTracksList` 卡在 407"webtk缺失"→ js-reverse 抓真实请求定位 **xm-sign header**（webpack 1e1a58.js：`${browserId}&&${sessionId}`，数美 du_web_sdk 生成，**browserId 恒定 sessionId 每次变+一次性**）；② 拿一次新 sign+浏览器 cookie（wfp/assva）协议端重放 `ret:200` ✓；③ 播放数据 `GET /mobile-playpage/track/v3/baseInfo/{ts}?device=www2&trackId=`（同样带 xm-sign）拿 playUrlList 7 路；④ URL 是加密串。
- **文档答案（解密层）**：playUrl 解密 = base64 变体（`_→/`、`-→+`）→ 数据体+末16字节IV → **256字节置换表**逐字节替换 → 16字节块 XOR IV → 32字节块 XOR 密钥（www2/mweb2 与 www1 各一套表）。Python 复刻 → 真实 CDN 直链 `a.xmcdn.com/...m4a?sign=..&buy_key=..&timestamp=..&token=..` → **2.69MB M4A 下载成功**（ftyp 头验证）。
- **坑**：①解密 URL 必须全参数（sign/buy_key/timestamp/token），截断即 403；②xm-sign 一次性（"webtk多次使用"），重放要用刚抓的新鲜值；③407 报错文案有误导性（webtk/WFP缺失实际=缺 xm-sign header / 缺 wfp cookie）。
- **可复用**：喜马协议端四件套=xm-sign（浏览器抓或数美SDK生成）+wfp cookie+baseInfo ts参数+置换表双XOR解密。sign 重放窗口：秒级。

## 站7 QQ音乐sign ⚠️ 2026-12-16（体系定位完成，最后一层受阻）
- **自解（逆向链 70% 打通）**：搜索页请求 `POST u6.y.qq.com/cgi-bin/musics.fcg?_={ts}&encoding=ag-1&sign=zzc...`。vendor.chunk 源码逆向：请求拦截器链=`ie.getSecuritySign(明文data)` 产出 sign + `re.encrypt(data)` 加密 body + url 替换 musicu→musics + encoding=ag-1。`_getSecuritySign` 内核=标准 MD5（hex 小写）+`window._P` 导出（**现网已改为加载后 delete，不再暴露**）。
- **协议端试探**：①免sign老接口 musicu.fcg DoSearchForQQMusicDesktop：code 0 但空列表（搜索已停）；②整包重放（sign+密文 body 原样 POST）：200 但响应也是密文（**双向加密**）。
- **受阻点**：zzc 前缀+43位变体（MD5 后再变换）与响应解密函数在 webpack 闭包内，`webpackJsonp`/`window._P`/断点（regenerator 状态机调用位置漂移）三条路都拿不到执行态。需 full 补环境（文档的 demo.js 全文 98 万字符）或 wasm 级扣取——成本超出本轮预算。
- **文档答案**：`window.ddd(0)/ddd(1)` 加载模块 + `window._P(data)` 调 sign + execjs 跑 demo.js（完整扣出的 webpack 模块）。**文档写时 _P 还在 window 上，现网已闭包化**——文档打法失效中，思路（webpack 模块定位→整段扣出→execjs 复刻）仍有效。
- **可复用经验**：①QQ音乐 musics.fcg 双向加密判定法：请求/响应都非 JSON 即 ag-1 体系；②`window._P`/`webpackJsonp` 加载后 delete 的站点，用「性能面板拿 chunk→静态读源码定位算法名→整段扣模块」三板斧；③老接口 musicu.fcg 的 DoSearchForQQMusicDesktop 免 sign 但搜索数据已停（其他 method 或可用）；④**大厂双向加密站点协议端成本极高时，数据可走 CDP 页面内 fetch（同源+已带会话）**——本站页面内 fetch 同样被 407（需 sign），故最终兜底=浏览器渲染 DOM 提取。

## 站8 极验滑块 ✅ 2026-12-16
- **自解（load+识别层全通）**：官方 demo captcha_id `54088bb07d2df3c46b79f80300b0abbe` 滑块模式：load JSONP→cv2 alpha 掩码模板匹配（**0.979 置信**，gap_x=205）→skill 沉淀坐标映射公式（scale=0.8876*min(w,340)/w）。ddddocr 1.0.6 新版 API 变了无 slide_match——**cv2 掩码匹配完全可替代**。w 参数 RSA 公钥在 gct 混淆壳（3KB VM 外壳）内，抠取需数小时。
- **文档答案**：**invisible 无感模式**（captcha_id `99b142aaece96330d0f3ffb565ffb3ef`，`captcha_type=ai`）+ 1.3MB demo.js（补环境完整 bundle，含 Function.toString 反检测伪装）跑 `getW()`。**demo.js 直接从 lake codeblock 提取即用**（answer 里的加密代码块是完整可运行的——语雀文档=可复用代码库）。
- **复现结果**：load success → verify **success** → demo login **success**（used_type=ai，fail_count=0）。整链 30 秒。
- **吸收**：①极验无感模式（risk_type=ai）无滑块坐标，比滑块模式更易（w 里只有设备指纹+PoW）；②文档 codeblock 里的 JS 是可直接 execjs 跑的完整资产，提取即用；③滑块缺口识别 cv2 `matchTemplate(bg, fg, TM_CCORR_NORMED, mask=alpha)` 替代 ddddocr（新版 1.0.6 API 大改）。
- **可复用**：GT4 三模式路线图——无感(risk_type=ai, 最易)→滑块(cv2掩码匹配+坐标映射)→图标点选(YOLO, skill 有全套)。captcha_id=99b142aaece96330d0f3ffb565ffb3ef 是官方 invisible demo 永久可用测试靶。

## 站9 wasm三连（荔枝网/米画师/Scrape） ❌ 无实弹 2026-12-16
- **判定**：三篇文档实为**同一篇 WASM 科普文**（内容逐字节相同，md5 一致）：讲 wasm 概念+`_.signtool_sign` 的 JS/Wasm 内存交互约定（16字节结果结构体：retPtr/retLen/errObj/hasErr）。**无目标站点、无实弹任务**——跳过。

## 站10 小红书 x-s ⚠️ 2026-12-16
- **自解**：web 端 homefeed 无 x-s 即 406；explore 页 SSR 数据已 API 化（INITIAL_STATE 空）。x-s 体系=业界最难档（VM 字节码+环境检测+版本演进）。
- **文档答案**：`x-s = "XYS_" + base64(utf8(JSON({x0:"4.2.1",x1:"xhs-pc-web",x2:"Windows",x3:f,x4:"object"})))`，其中 `f=window.mnsv2(URI+JSON.stringify(body), CryptoJS.MD5(URI+body))`。文档带完整 doome.js（1.3MB VM 字节码 c93b4da3 解释器+mnsv2 混淆源码）+ 小红书.py 主控。
- **复刻尝试**：mnsv2 注册链=doome.js 尾部 `glb['c93b4da3'](bytecode, globalFns)` 执行后挂 `window.mnsv2`。**受阻三重**：①VM 执行 `Cannot read properties of undefined (reading 'IΙΙ')`（@1310 栈函数，环境深度依赖，文档作者的环境补丁未完整含在 codeblock）；②文档自带 a1/web_session cookie 是 7 个月前的（必过期）；③现网已演进新版本 x-s v2。
- **可复用经验**：①x-s 结构公式（XYS_+b64 五元组）——结构层永不变，变的是 x3 生成器；②小红书 codeblock 资产提取流程（doome.js=VM 解释器+bytecode、小红书.js=主控、两者 require 链）；③**语雀文档代码资产有时间保质期**：登录态 cookie 半年级过期、站点算法持续演进，文档打法重放需验证三件事（cookie 新鲜度/算法版本/环境补丁完整性）。

## 站11-12 头条/抖音 a_bogus ⚠️ 2026-12-16
- **自解**：头条搜索 API 无 a_bogus→200 空列表（静默过滤型反爬，不报错）；list/feed 接口同族。a_bogus 体系=字节 VM（bdms.js 542KB webpack 混淆包，V1.0.1.7）。
- **文档答案资产**：三件套=demo.py（主控）+ env.js（1900 行补环境，含 Function.toString 伪装 v_saf、module/exports/Buffer 主动清除防检测、window Proxy 日志）+ bdms.js（VM 主体）。`get_ab(arg)`：`args_1=[0,1,14,参数串,"",UA]` → `window.DDDD._u(r[0],args_1,r[1],r[2],null)`。
- **复刻进展**：①env+bdms 拼接跑通（window.bdms={getReferer,init} 注册成功）；②三个坑修掉：env 主动 `module=undefined`（导出走 globalThis）、Buffer 注入需顶部、require 链保持分离；③**受阻点**：`window.DDDD` 是文档作者自创别名（bdms 里无此名），init() 调用后也未注册——文档 codeblock 缺了 DDDD 挂接段（作者的私有包装未收录）。
- **抖音文档**：与头条同 codeblock 组（同一套 a_bogus 资产，仅入口参数不同）。
- **可复用经验**：①a_bogus 三件套结构（env 补环境+bdms VM+get_ab 入口）；②补环境文件里 `module/exports/Buffer 主动 undefined` 是反检测设计——拼接/require 时必须头部缓存这四个符号；③**文档代码资产的"作者别名"陷阱**：代码里引用的 window.XXX 可能是作者自包装（未随文档收录），重放前先 grep 确认引用完整性；④字节系 API 缺签名=静默空数据（不报 403），判别"接口活着吗"要看有无明确错误码。

## 站13-15 京东h5st/拼多多anti×2 ⚠️ 2026-12-16
- **拼多多 pdd2（社会招聘）**：文档三件套提取（demo.py+pdd.js 145KB 补环境，window.hhh(4).messagePack() 生成）。**get_anti 生成成功**（391 字符 `0aq...` 结构正确）——node 复刻层 100% 通。实弹 careers.pinduoduo.com/api/recruit/position/list → 400 errorCode 400023"获取失败"：**anti 生成通/风控拒绝**（新算法版本已换或需 _nano_fp 等指纹 cookie 陪绑——文档的 7 个月前 cookie 均过期）。
- **拼多多 pdd1（电商）/京东 jd**：与 pdd2 同资产结构（env.js 338KB~630KB 补环境+VM），h5st 还含 jd 168KB 主控。按 pdd2 结论同判：**代码层可复刻、现网风控层需新鲜指纹**（文档登录态+指纹 cookie 全过期，需真浏览器重新引导）。
- **可复用经验**：①拼多多 anti 结构 `new window.hhh(4)({serverTime}).messagePack()`——生成器可离线跑（Node 补环境），但**服务端校验指纹连续性**（同 session 的 _nano_fp/_bee 陪绑），纯离线生成会被 400023 拒；②语雀文档大厂三站共性：**算法资产永不过时（生成器代码可复跑）、风控态资产必过期**（cookie/指纹 7 个月=死）；③正确恢复顺序：先真浏览器登录拿新鲜指纹 cookie → 注入生成器环境 → 再实弹。

## 站16 瑞幸咖啡小程序 shopList ✅ 2026-12-16
- **自解（1.5h，纯协议端零微信依赖）**：WMPF 62000 端口未开+本机无瑞幸 wxapkg（小程序从未打开过）→ 放弃环境路。**情报链自寻**：①校园网 DNS 全劫持（53端口UDP应答都是 10.x/同IP，nslookup 223.5.5.5 也被劫持）→ **DoH `https://223.5.5.5/resolve`** 拿真实解析；②瑞幸域名家族扫（luckinone.com 整域 NXDOMAIN 已死；luckincoffee.com 活）；③官网 index.js 挖出 `x-csrf-token` 拦截器+`/api` base+getAreaCode 接口（WAF 教育：缺 csrf 报 JSON 403 "missing csrf token"，乱路径是 22B HTML 403——**JSON 错误=接口存在，HTML 403=WAF/路由不存在**）；④GitHub code search（`gh api search/code` 匿名限流→gh CLI 登录态过）用 AES key 特征串 `"CJQjAc1hYieC4QYb"` 搜到 yyb 项目 → `capi.lkcoffee.com` + 头结构（X-LK-CSID/AKV/x-lkwx-*）。
- **实弹**：文档算法生成 q/sign → POST capi.lkcoffee.com 路径扫描（`/resource/m/` 前缀是 API_NOT_FIND 判别锚：JSON 错误体带 status 字段）→ **`/resource/m/shop/shopList` 命中**：响应本身也是 AES 密文 → 文档 decrypt 模式解 → **8 家长沙门店全量数据**（46字段/店：name/address/distance/workTime/phone）。
- **文档答案**：WMPFDebugger（微信小程序调试框架，npx ts-node 起 62000 调试端口）+ 同一份算法 codeblock。走的是"环境逆向法"（微信里开小程序+断点抓包），算法相同。
- **对照结论**：算法 100% 同（signSource 拼接+md5Digits）；**我的差异=绕开微信环境**——瑞幸 shopList 是 loginState:0 游客接口，uid 用设备号即可，无需微信 session。文档的 WMPF 路适合"未知算法时的逆向提取"，协议复用路适合"算法已知时直打"。
- **可复用经验**：
  1. **DoH 绕 DNS 劫持**：校园网/公司网劫持 53 端口时，`curl https://223.5.5.5/resolve?name=X&type=A` 拿真实解析（223.5.5.5 的 443 不劫持）。
  2. **403 语义判别法**：JSON body 的 403（"missing csrf token"）=接口存在缺参数；HTML 403 = WAF 拦截或路径不存在。
  3. **GitHub code search 特征串找协议**：用密钥/常量字符串（如 AES key）搜开源项目，比搜索引擎高效十倍；匿名 API 限流时用 `gh api`（登录态）。
  4. **小程序游客接口判定**：loginState:0 的查询类接口（shopList）无需微信登录态，协议端可直打；先试游客态再考虑环境。
  5. **瑞幸协议四件套**：capi.lkcoffee.com + 头（X-LK-CSID:uuid/X-LK-AKV:lk-wxmp-v5.3.22/x-lkwx-*）+ AES-ECB q+md5Digits sign + 响应同为 AES 密文需解。

## 站17 飞常准小程序 search ⚠️ 2026-12-16（网关定位完成，算法待小程序环境）
- **自解（1h）**：飞常准=VariFlight。①DoH 扫域名族：老 H5 域（m./h5./api. variflight）全 NX，官网 www.variflight.com 200 但**所有业务子路径 502**（后端挂/WAF 拦）；②feeyo.com（飞常准数据品牌）DoH 有解析但 TCP 不通；③**cmcp.variflight.com 活着**——统一网关入口，任何路径都返回 `{"code":500,"msg":"非法请求"}`（不校验路径只校验签名）= 小程序 API 网关已定位；④官方 mcp.variflight.com（401 要 X-API-Key，ai.variflight.com/keys 可申请——合规数据路的备选）。
- **受阻**：本机无飞常准 wxapkg（小程序从未打开过）+ WMPFDebugger 版本不匹配（本机 RadiumWMPF 26318 > 支持上限 25558，frida hook offset 逐版本硬编码）。飞常准小程序签名算法无法离线获得。
- **WMPFDebugger 结构性认知**：启动 npx ts-node src/index.ts → ws://localhost:9421 调试服务 + ws://localhost:62000 CDP 代理；hook 依赖 `frida/config/win32/addresses.{version}.json`（LoadStartHookOffset/CDPFilterHookOffset/SceneOffsets 三元组，逐版本偏移）。**版本探测 bug**：findWmpfProcess 取 WeChatAppEx 父进程 ppid 再取其 path 找数字——本机 AppEx 全部直接从 `RadiumWMPF\WeChatAppEx.exe`（无版本目录）启动 → version=0 报错。
- **小程序包缓存地图（新微信 xwechat）**：`%AppData%\Roaming\Tencent\xwechat\radium\users\<uid>\applet\` 下 publicLib（公共库 wxapkg）/local（每 appid 运行数据）/codecache/data——**只有打开过的小程序才有包**。
- **文档答案**：WMPFDebugger 环境法（npx ts-node 起调试，devtools 62000 连接，微信里开飞常准小程序）。文档 codeblock 无算法资产（0 个 codeblock，纯环境教学+科普 MD5/签名概念）。
- **可复用经验**：①微信小程序协议站三件套定位法：DoH 扫域名族→网关"非法请求"指纹（全路径同响应=统一签名网关）→radium/users 缓存查资产；②WMPFDebugger 只支持到微信 26318 之前的版本偏移表，新版微信（>25558）hook 失效需等社区更新或降级微信；③飞常准官方 AI 数据口 ai.variflight.com/keys（合规 fallback）；④**小程序六站共性预判**：无本地 wxapkg+无 WMPF hook 的站，纯协议端无法获得算法，需用户配合在微信打开小程序一次（生成缓存+可 attach 目标）。

## 站21 蜜雪冰城小程序 findNear ✅ 2026-12-16
- **自解（1h，纯协议端零微信依赖）**：①蜜雪域名族 DoH 扫（mxbc.com 是移动官网；小程序 API 域=**mxsa.mxbc.net**）；②GitHub code search 双路情报：CHERWIN_SCRIPTS（旧版协议：RSA-SHA256 签名+loginByUnionid）→ 打通网关但路径 404；**ManosBaumer/Locator scripts/lib/mixue-api.js（新版 v2 协议）**——`/api/v2/shopinfo/findNear` POST + MD5 签名；③v2 算法复刻：`sign = md5(str+SALT) + md5Suffix(md5)`（SALT=0d787c102fe2f7b4279af8925819d5fd，参数字典序+`s=3`+t 时间戳，md5Suffix=4×int32 取绝对值拼接）→ **20 家门店 73KB 全量**（shopName/shopAddress/operationTime/contactPhone/经纬度/配送配置 51 字段）。
- **文档答案**：WMPFDebugger 环境法 + codeblock 是**瑞幸 AES 模板的复制粘贴**（与站16逐字节相同，作者资产错置——蜜雪真实协议完全不同）。文档正文只有环境启动命令，无蜜雪算法。
- **对照结论**：文档在此站不可用（算法资产错置）；自解的 GitHub code search 路直接命中现役 v2 算法。**「文档codeblock是模板复制」是新陷阱类型**——重放前先比对 codeblock 是否与其他站重复（md5 查重）。
- **可复用经验**：
  1. **蜜雪协议 v2 四件套**：mxsa.mxbc.net/api + body 签名（MD5+SALT+md5Suffix）+ version:2.8.37 + `/v2/shopinfo/findNear` POST JSON。
  2. **小程序协议版本演进判别**：老脚本（RSA 签名/GET 参数签名）vs 新版（MD5 body 签名/POST）——网关 200"路径不存在"=签名通但版本路径族变了，去 GitHub 找新项目。
  3. **GitHub code search 多项目交叉**：同一目标找 2-3 个不同时期的项目对比，最新 commit 的就是现役协议。
  4. **文档 codeblock 查重**：多个站的 codeblock 逐字节相同=作者模板复制，该资产对后站无效。

## 站18 优剪 getStorePage ⚠️ 2026-12-16（环境依赖站，零公开资产）
- **自解（30 分钟）**：yoocut.com 已被影视站抢注（域名失效）；GitHub code search 无任何 getStorePage/优剪 情报；文档 0 codeblock（纯环境教学）。优剪小程序无本地 wxapkg（未打开过）。**判定：环境依赖站**——需微信打开小程序生成缓存资产后才能逆向。

## 站19 校友帮 search ⚠️ 2026-12-16（环境依赖站）
- **自解（20 分钟）**：域名族 xybang.com/xiaoyoubang.cn 全死或 CF 拦，xybang.cn 是 Cloudflare 403；GitHub 无情报；文档 0 codeblock（MD5 科普文）。**判定：环境依赖站**。文档正文提示算法是 MD5 签名（排序参数+拼接+MD5）。

## 站20 宁企通 getImgVerifyCode ⚠️ 2026-12-16（响应解密层定位，请求层待环境）
- **自解（40 分钟）**：宁企通=nqt.nanjing.gov.cn（南京普惠企业服务平台，官方 web 存活但纯静态无 API）；nqtapp/ningqitong.com 等域名死。文档 7 个碎 codeblock 给了**响应解密层结构**：`e.header.encrypt=1` 标记加密响应 → hook `success` 回调 → `sm2Util.aesDecrypt(e.data)` → `JSON.parse`——请求层是 `sm2Util.encrypt(data, pub, 1)`（SM2 加密+AES 会话）。**算法=SM2+AES 混合信封**，但公钥与网关 URL 需小程序环境提取。**判定：算法框架已定位，资产待环境**。
- **可复用经验**：小程序响应加密判别三件套——`header.encrypt=1` 响应头标记、dataType=text（阻止自动 JSON 解析）、success 回调 hook 解密；请求侧 SM2 公钥加密 → 会话 AES。宁企通类政务小程序是 SM2 国密信封的典型样本。

## 站16-21 六站总评 2026-12-16
- **战果：2✅（瑞幸/蜜雪——纯协议端全链数据收割）+4⚠️（飞常准/优剪/校友帮/宁企通——网关或算法定位完成，需微信环境资产）**
- **方法论沉淀**：小程序站协议端打法=**域名族 DoH 扫描 → GitHub code search 特征串/路径搜（多项目交叉定版本）→ 网关指纹判别（"非法请求"=统一签名网关活、"路径不存在"=签名过）→ 游客态接口直打**。两条完整通关证明该路径可行（瑞幸 AES-ECB+md5Digits、蜜雪 MD5+SALT+md5Suffix）。
- **环境依赖判定标准**：三无（无本地 wxapkg+无 WMPF hook 支持+无公开情报）= 必须用户配合微信打开小程序。

---

# 总评一：21 站「自用方法 vs 文档方法」逐站对比分析

> 图例：自法=本轮我的打法；文档=语雀答案打法。判定标准——①数据到手了吗 ②成本（环境/时间）③可维护性（过期风险）④可复制性（换站能不能再用）。

| 站 | 自法 | 文档法 | 谁更好 | 分析 |
|---|---|---|---|---|
| 1 当当 | 协议端 requests 直取搜索页+详情补价 | ddddocr 滑块+AES 登录签名链 | **自法**（对本题） | 我 30 分钟拿 60 本数据零浏览器；但**文档考的是登录滑块**——先读题再动手，两者考纲不同。文档的 `signPayload`（字典序拼接→MD5→AES-CBC）架构值得收藏 |
| 2 成都理工 | 全新 Chrome 实例+挑战期不 attach+CDP 只读收割 | DrissionPage 接管+反检测 JS 注入+人类行为模拟 | **自法**（更通用） | 本质都是"让瑞数相信没人调试"，我的破法可自动化批量（subprocess 起实例即走），文档法依赖行为模拟的玄学等待。吸收文档的异常矩阵（412→补 Referer） |
| 3 清华 | Python gmssl 直复刻 SM2-C1C3C2 | Node 跑 sm2Util.js | **自法**（同效更轻） | 算法 100% 一致，免 Node 依赖。文档法的优势是"不用懂算法、整个 js 拿来跑"——适合懒人快攻，我适合沉淀复用 |
| 4 武大 | 独立复刻（Crypto AES-CBC+字符表） | **完全一致** | 平手 | 独立复刻命中标准答案——方法论本身即是"文档级"打法。坑：4 个 form 各有 hidden，用错 500 |
| 5 重庆大学 | 瑞数破法复用+Angular 新算法（DOM 元素当 AES key） | CAS 老版 AES-CBC+pwdDefaultEncryptSalt | **自法** | **文档已滞后**：现网换 Angular 平台，文档打法跑不通。教训：现网逆向优先于文档 |
| 6 喜马拉雅 | 协议端 90%+重放 xm-sign+置换表解密 | 抓包+解密（同置换表） | **自法**（协议端多走 10%） | 算法层一致；差异在 sign 获取：文档靠环境抓，我摸清了"一次性+秒级窗口"的边界后定点重放。解密五层（base64变体/置换表/双 XOR）双方都全通 |
| 7 QQ音乐 | 逆向链 70%（拦截器链+MD5 内核定位）+现网 _P 已闭包化受阻 | window._P+ddd 加载模块+execjs 跑扣出的 bundle | **文档**（写时有效） | 文档打法在"_P 还挂在 window"的时代是快路；现网闭包化后文档失效。**双向加密+闭包化=协议端成本超阈**，此类站兜底是浏览器渲染 DOM 提取 |
| 8 极验 | 官方 demo 滑块模式+cv2 掩码匹配（0.979） | 无感模式（risk_type=ai）+1.3MB demo.js 补环境 | **文档**（更巧） | 文档选了无感模式绕开滑块坐标问题——比我硬刚滑块聪明。但我的 cv2 alpha 掩码法是 ddddocr 新版 API 废掉后的替代品，两者都入 toolbag |
| 9 wasm三连 | —（判定无实弹） | —（同一篇科普文） | 无对比 | 三篇文档互相抄袭（md5 一致），无目标无任务。**跳过是唯一正解** |
| 10 小红书 | x-s 结构定位+codeblock 资产复刻尝试（三重受阻：VM 崩/cookie 7月过期/版本演进） | doome.js+mnsv2 完整环境+自带 cookie | **文档**（当时），现在双输 | 文档写时的打法完整（1.3MB VM+新鲜 cookie）；今天重放全过期。**语雀大厂站共性：算法资产永不过时、风控态资产必过期** |
| 11-12 头条/抖音 | env+bdms 拼接跑通，卡"作者别名"（window.DDDD 未收录） | 三件套同款+作者私有包装 | 文档更完整 | 我的复刻暴露了文档的最大盲区：**codeblock 不是完整可重放资产**（作者别名未随文档收录）。字节系 API 缺签名=静默空数据也值得记 |
| 13-15 京东/拼多多×2 | pdd anti 生成器 node 复刻成功（391 字符结构正确）→实弹 400023 风控拒 | 同款资产+当时新鲜指纹 | 文档（当时），现在双输 | 同站10：**生成器代码永活，指纹/登录态陪绑 cookie 必死**。正确恢复顺序=真浏览器引导新鲜指纹→再实弹 |
| 16 瑞幸 | **协议端全链**（GitHub 考古+游客态直打+密文解密） | WMPFDebugger 微信环境法 | **自法**（成本碾压） | 我零微信依赖 1.5h 全链；文档法需 WMPF 版本匹配+微信开小程序+断点抓包。**算法已知时协议直打远胜环境逆向**；文档法适合"算法未知时的提取" |
| 17 飞常准 | 域名族考古+网关定位（cmcp 统一签名指纹） | WMPF 环境法 | 各有场景 | 我的协议定位确认了目标活着+签名网关在哪；但算法本体必须环境提取。**两条路是互补不是竞争**：网关定位→环境提算法→协议复刻，是完整工作流 |
| 18 优剪 | 三无站判定（域名死/无情报/无本地包） | WMPF 环境法 | **文档**（唯一可行） | 无公开资产时环境法是唯一路。我的"三无判定"价值在于**提前止损**——避免在协议端空转 |
| 19 校友帮 | 同上三无判定 | WMPF 环境法 | **文档** | 同站18 |
| 20 宁企通 | 碎 codeblock 拼出 SM2+AES 混合信封框架 | WMPF 环境法+同碎 codeblock | 平手 | 我把碎片拼成了"请求层 SM2 公钥加密→会话 AES"的完整认知，文档只给了碎片。公钥提取仍需环境 |
| 21 蜜雪 | **协议端全链**（v2 算法考古+20 店数据） | WMPF 环境法+**瑞幸模板复制的错置 codeblock** | **自法**（文档不可用） | 文档的 codeblock 与瑞幸逐字节相同=作者复制粘贴，对蜜雪完全无效。GitHub 双项目交叉（RSA 旧版→MD5 v2 新版）定位现役协议 |

## 比总评的结论

1. **协议端 vs 环境逆向的分界线**：算法已知（可考古/可复刻）→ 协议端碾压（站16/21 是铁证）；算法未知且无公开情报 → 环境法是唯一路（站17-20）；**大厂双向加密+闭包化 → 两条路都贵，兜底浏览器渲染**（站7）。
2. **文档法的历史局限**：语雀文档写于 7 个月前，风控态资产（cookie/指纹）全过期；**8 个站里 5 个文档打法今天重放会失败**——把文档当"方法论"学，别当"脚本"跑。
3. **自法的最大优势是可演进**：我的 DoH 考古/GitHub code search/网关指纹三法是通用引擎，换站即用；文档法是逐站定制的快攻脚本。
4. **自法的最大短板是情报依赖**：三无站（18/19）协议端直接判死。**先 10 分钟情报扫描，无果再上环境**——本轮实际执行的顺序。

# 总评二：语雀（课程/文档/知识库）的教训总结

## A. 对语雀文档内容本身
1. **codeblock ≠ 完整可重放资产**（本轮最大教训，三连击）：
   - 蜜雪的 codeblock 是瑞幸的复制粘贴（**作者模板复制陷阱**）——重放前必须跨站 md5 查重；
   - 头条/抖音的 `window.DDDD` 是作者私有包装未收录（**作者别名陷阱**）——重放前 grep 引用完整性；
   - xhs 的环境补丁不含 `IΙΙ` 深层依赖（**环境补丁不全陷阱**）——VM 崩在栈深处不一定是你的错。
   - **判定法**：codeblock 资产重放前先做三查——查重（跨站 md5）、查引用（grep window.XXX 在资产内是否有定义）、查新鲜度（时间戳类参数/cookie 的年龄）。
2. **三重保质期**：登录态 cookie（半年级）、算法版本（蜜雪 RSA→MD5、QQ \_P 闭包化、重大 CAS→Angular）、环境补丁完整性。**每样资产使用前都要验活**。
3. **文档答案可能滞后于现网**（重大）：文档教的老算法现网已换——**现网逆向结果优先于文档**，文档只做交叉验证。
4. **文档可能打错题/抄错题**（当当考登录我打搜索；wasm 三连互相抄袭）——**先读题（标题+截图+接口形态）再动手**，无实弹任务的直接跳过不浪费时间。
5. **文档的科普文占比高**（飞常准/校友帮是 Node.js/MD5 科普、MCP/Skills 是概念文）——31 篇里**真正可实弹的约 2/3**，识别科普文（无目标 URL、无抓包图、无算法细节）秒跳。

## B'. 用户裁定（2026-12-16，元方法定调）
> 「文档写时有效，今天重放全过期——这个是正常的，任何接口都不可能一直有效。最重要的是**学会思想**放进 skill 里，这样不管它怎么变我们都不怕。重点是要学会**总结与反思**：失败→分析原因→查资料验证→分析失败原因→总结→重试，一直循环往复直至通过。对任何学习及训练都有效。」

据此校准总评一：**9 个 ⚠️ 站不是"战果折损"，而是改进循环的中间态**——每个 ⚠️ 都已完成至少一轮"失败→定位原因"（网关定位/算法框架定位/三无判定），下一步（查资料验证→重试）路径已明确。**资产过期是常态，可迁移的方法论才是资产**。

## B. 对"用语雀"这件事（采集与知识管理）
6. **语雀文档=可运行代码库**：Lake XML 的 codeblock 提取公式（`json.loads(unquote(html.unescape(v))[5:])` → `d['code']`）稳定有效，31 篇全量提取零失败——**爬取知识库的价值密度在 codeblock，不在正文**。
7. **知识库≠答案库**：本轮规矩（先自解后对照）证明了——**不看答案自解能拿到 2 个小程序站的全链（文档还教不了的打法），看答案只在极验/头条补了细节**。答案的正确用法是"对照查漏"不是"照抄执行"。
8. **结构化采集收益**：`yuque_proto.py`（RSA 时间戳分块加密复刻）把 31 篇文档变成可 diff 的本地资产——**把外部知识库协议化落盘，才有"对照"这个动作的可能**。

## C. 教训的通用化（写进 skill 的最终形态）
9. **任何外部教程/课程的三步消化法**：①先自己打一遍（禁读答案）→ ②拿到结果再对照 → ③对照产出=差异分析+可复用经验（不是"文档说了什么"）。本轮 21 站全程执行此法，BATTLE_LOG 就是产物。
10. **外部资产的信任模型**：算法代码（长期有效）> 方法论（中期）> 环境态资产（必过期）> 登录态（必过期）。按这个半衰期排序决定复用顺序与验证成本。

---

# 专章：语雀采集的「浏览器依赖」教训（2026-12-14 → 12-15 演进复盘）

## 事件时间线
1. **错误期（12-14，浏览器路）**：接触语雀知识库（密码锁 robot-ky9r2/sn3fbu）→ 用 requests POST 密码验证 → **403** → 当场下结论"被风控，协议端走不通" → 退回浏览器：打开页面 → 人工填密码解锁 → 逐篇打开文档 → 手动复制 codeblock 存 txt。
2. **浏览器路的实际代价（本次盘点实证）**：
   - **覆盖缺口**：人工逐篇点击 → 只采了 **15/31 篇**（缺 16 篇：码上爬 11 题全部、小程序 6 站全部、wasm 3 篇、小红书、学员案例 2 篇——恰好是最需要实弹对照的部分，直接导致本轮站 9-21 一度无资产可用）；
   - **资产降级**：txt 是人工复制粘贴产物（BOM+CRLF 混行尾、无正文上下文、纯代码无结构），当当文档 lake 版含 2 个 codeblock+完整正文，txt 只有一个代码块 373 行——**丢了一半资产还不自知**；
   - **不可复现**：换密码/换知识库/cookie 过期后，全部流程重来一遍，无脚本可重跑；
   - **错误结论被记录**：YUQUE.md 写下"requests POST 被风控 403"——把**自己的请求构造缺陷**记成了**对方的风控能力**，错误档案会误导后续判断。
3. **翻案期（12-15，协议端路）**：重审 403 → 真因是密码验证 body 需要 **RSA-PKCS1v1.5 加密**（明文 `f'{ms}:{pwd}'` 按 100 字符分块，base64 用 ':' 连接）——不是风控是**我没加密**。复刻后 yuque_proto.py 全链打通（verify → verified_books cookie → /api/docs 清单 → /api/docs/{slug} Lake XML 全文）→ **31/31 篇全量落盘**，含正文+全部 codeblock+图片链接，零浏览器可重跑。

## 教训清单
1. **403 ≠ 风控**：403 只是"请求不合法"的信号，最常见根因是自己缺加密/缺头/缺 cookie——**先把请求逆向补全，再谈"被风控"**。把"构造缺陷"误判为"风控墙"会直接锁死工具箱（协议端被冤杀，只能用最贵的浏览器）。
2. **浏览器是最后手段不是默认手段**：浏览器路的三笔隐性账——覆盖缺口（人工点击必然漏）、资产降级（复制粘贴丢结构）、不可复现（无脚本）。**任何"点开页面人肉采集"都是最贵最脆的采集方式**。
3. **验证结论前别写档案**：YUQUE.md 那条"被风控 403"是未经逆向验证就记录的结论——**失败结论必须标注根因验证状态**（"403，未定位原因"而不是"被风控"），否则它会污染后续所有决策。
4. **密码锁站点的标准破法**（语雀型通用）：verify 页 appData 拿 book_id → RSA 公钥在 webpack common bundle 内联 → 时间戳分块加密现算现发（旧密文必 400，内嵌时间戳有窗口校验）→ session 级 verified_books cookie 即解锁全库。**整套流程 requests 就能完成**。
5. **协议化的复利**：yuque_proto.py 把"一次性的人工浏览"变成"可重跑的资产管线"——本轮 21 站对照战役的全部前提（lake2md.py 转换、codeblock 提取、BATTLE_LOG）都建立在 31 篇全量 Lake XML 之上。**没有协议期翻案，浏览器期的 15 篇残缺资产根本撑不起对照实验**。

---

# 二轮循环：大厂四站重攻（2026-12-16，元方法执行：失败→分析→查资料→重试）

## 站13 京东 h5st ⚠️→✅算法层 2026-12-16（5.3 生成器复刻成功，风控层同 C14/C15 档案）
- **循环动作**：文档 4.x 过期 → GitHub 考古现役版（Big-fat-dog/js-spider ⭐44 持续更新）→ 下载京东5.3 三件（h5st 主控 19KB+js_code 447KB 算法体+envproxy 环境）→ **一次跑通零调试**：`window.ParamsSign._$sdnmd(u)` 输出 5.3 版 h5st（四段式：时间戳;本地token;appId f06cc;tk06w...;sign;版本;精确ms;加密串）。
- **实弹**：api.m.jd.com/api 403 空 body——同 C14/C15 档案「协议层拒」（h5st 有效但网关校验 eid 设备指纹+JD cookie，curl_cffi chrome124 也过不了）。
- **对照文档**：文档 4.x 版已演进到 5.3；社区资产质量>语雀文档（无作者别名陷阱、环境完整）。
- **可复用**：①京东 h5st 三件结构（ParamsSign+js_code+envproxy）；②`_$sdnmd(u)` 入口与 u 结构（body=SHA256(params)）；③**社区持续更新的逆向集仓库（⭐40+）是算法版本演进的第一情报源**。

## 站15 拼多多 anti ⚠️→✅通关 2026-12-16（协议端 200+10 职位全量）
- **循环动作**（四次失败迭代）：
  1. ❌ 旧路径 `careers.pinduoduo.com/api/recruit/position/list` → 400023（域名/路径已换）；
  2. ✅ 干净 Chrome（站2 破法复用，9225 端口全新 profile）开 careers.pddglobalhr.com → 重定向后 `pddglobalhr.com/campus/`；
  3. ❌ 猜路由 `/campus/position` → 页面 404「网页已过期」；fetch position/list → 403 40003；
  4. ✅ **DOM 事件派发法**：`dispatchEvent(MouseEvent click)` 逐层冒泡点「立即投递」→ 进真实路由 `/campus/grad` → **Network 监听定位真接口：`POST /api/careers/api/recruit/position/list`，body 仅 `{"page":1,"pageSize":10,"t":null}`，无 anti-content**！
- **实弹**：curl_cffi chrome124 + 新鲜 `_nano_fp` cookie → **200 成功，10 职位全量**（name/code/workLocation/jobName/jobDuty/jobRequirement）。
- **真相**：**拼多多招聘站已下线 anti-content 风控**（7 个月前文档时代的 400023 已不存在）——新版本网关只验 cookie+TLS。文档的 anti 算法资产仍有效（`window.hhh(4).messagePack()` 本轮验证可跑），但**这个站已不需要它**。
- **可复用**：①**React/Next.js 站点"文本匹配点击失败"→ dispatchEvent 逐层冒泡法**（childElementCount===0 找文本节点，4 层父链派发 click）；②**猜路由必 404，DOM 交互导航才是真相**——SSR 站的真接口要靠 Network 监听+真实交互触发；③**拼多多 careers 现役协议**：pddglobalhr.com 域+双 api 前缀 `/api/careers/api/`+无签名 body；④**旧风控可能消失**——过期情报要重测，别拿 7 个月前的结论当现状（400023→直通）。


## 站10 小红书 x-s ⚠️→✅签名层（406→200 三层确认） 2026-12-16
- **循环动作**：文档 mnsv2 崩溃（`IΙΙ` 环境依赖）→ GitHub 考古 Big-fat-dog「再战小红书」四件套（env 67KB+vm 429KB+vendor-dynamic 2.1MB+x-s 主控 3KB）→ **修 2 处 require 路径后一次跑通**：`seccore_signv2(q,w)` 输出 XYS_ 签名（x0 版本已到 4.3.5，还带 mnsv2 版本号修正 wrapper：0201→0301）。
- **三层验证矩阵**：
  1. 纯协议端（curl_cffi chrome124+a1+x-s）：**406**——x-s 有效但缺 x-s-common/设备指纹陪绑；
  2. **页面上下文 fetch + window._webmsxyw 签名：HTTP 200**（签名层+TLS+cookie 全通）；
  3. 业务层：-101 无登录信息——**homefeed/search 游客 API 已全部收紧**（2024 后小红书 web 游客几乎无免费接口）。
- **判定**：签名算法层 100% 复刻成功（`_webmsxyw` 200 证明）；剩余壁垒是**登录态墙**（业务层），不是技术层。
- **可复用**：①**页面上下文 `_webmsxyw(q, body)` 现役签名函数**（返回 {X-s, X-t, X-s-common} 三件套）——页面内 fetch 是最快的协议验证法；②社区「再战小红书」四件套可直接跑（env 完整无作者别名陷阱）；③**游客接口收紧判别法**：-101=登录墙（技术层已过）vs 406=签名拒（技术层未过）——两者要分开归因；④x-s 版本演进锚点：x0 4.2.1（文档期）→4.3.5（现役）。


## 站11-12 头条/抖音 a_bogus ⚠️→✅算法层 2026-12-16（纯Python版复刻，业务层=登录墙）
- **循环动作**：文档 VM 法（DDDD 别名缺失+VM 崩）→ GitHub 考古 Big-fat-dog「某音ab醇酸」→ **纯 Python 版 a_bogus**（gmssl SM3+魔改 RC4+SBOX 双表，无 VM 无补环境）→ **自带期望值测试：匹配 True**。
- **实弹矩阵**：
  1. **头条搜索**：a_bogus+curl_cffi → **200 合法 JSON**（含 dom/has_more 业务字段）——**签名被接受**；但 dom 只有模板壳（count=1 无结果卡）——**设备指纹/账号过滤**（真浏览器同现象：Chrome 干净实例也 0 结果卡——**头条搜索对未登录新设备本身就空**）；
  2. **抖音 feed**：a_bogus 过验 → 404 "Unsupported path"（旧路径已下线）→ 换现役 `/aweme/v1/web/general/search/single/` → **200 + 业务码 2483「请先登录，再继续搜索吧」**——算法全过，登录墙。
- **判定**：a_bogus 算法层 100% 复刻成功（三接口全 200 合法业务响应）；数据层=2024 后字节系搜索全面登录墙（游客不可搜）。
- **可复用**：①**纯 Python a_bogus**（SM3+魔改 RC4+两张 SBOX 表 `'ckdp1h4Z...'/'Dkdpgh2Z...'`，比 VM 法轻一个数量级）——测试锚点：期望值自校验 True；②**「Unsupported path」=签名已过的判别法**（业务网关才会报路径错）；③字节系三层分离判别：406/校验错=算法层 → 404 path=算法过路径旧 → 200+2483「请先登录」=算法全过登录墙 → 200 空模板=设备指纹过滤；④a_bogus 参数长度的越界坑：url_params 过长时 `middle_95[idx]` IndexError——签名串控制在短参数集。

# 二轮循环总评（元方法执行报告）
**战果推进：站15 拼多多 ⚠️→✅（协议端 200+10 职位全量）+ 站10/11-12/13 三站算法层 ✅（生成器全部复刻成功）+ 京东风控层/字节系登录墙/小红书登录墙=业务层边界。**
- 循环有效性验证：**四站全部从"文档过期=用不了"推进到"社区考古=算法复刻成功"**——元方法（失败→分析→查资料→重试）在四站上一致起效。
- **社区资产质量三层优于语雀文档**：①版本新（京东 5.3/xhs 4.3.5/抖音纯算版）②环境完整（无作者别名陷阱）③自带测试（a_bogus 期望值自校验）。
- **算法层 vs 业务层的归因分离**是本轮最大方法论收获：200 合法业务响应=算法层通关铁证；剩余 403/404/登录码/空模板各有明确语义（详见各站判别法）。
- 新沉淀四条可复用判别法：React dispatchEvent 逐层冒泡点击法 / 「Unsupported path」=签名过 / 字节系三层分离 / -101 登录墙 vs 406 签名拒。

# 三轮循环：音乐平台四站实弹（2026-12-17，裁定删除后大厂站开打）

> 背景：用户删除 YUQUE.md「案例网站不加入实弹训练」裁定（2026-12-17），QQ音乐/酷狗/网易/酷我/汽水首次实弹。
> 逐站详情见 `answers/music_battle/*_result.md`。

## 站A 酷我音乐 ✅（全链协议端，零浏览器）
- **搜索** `search.kuwo.cn/r.s`（免签免token，返回单引号 dict 字面量）+ **播放直链** `nmobi.kuwo.cn/mobily.s?type=convert_url2&br=320kmp3&rid=<rid>`
- nmobi **只验 App UA**（浏览器 UA 404 / mobile.kuwo.cn 403 / www.kuwo.cn antiserver 全线拒）→ 320k MP3 实弹下载 ID3 验证
- 判别法：**「老接口三查」（m端/mobi端/r.s老网关）**——大厂新风控上线≠全站加固，酷我移动老通道零风控活着

## 站B 酷狗音乐 ⚠️（算法层 100% 复刻，SSA 人机验证墙）
- **infSign 签名**：salt `NVPh5oo715z5DIWAeQlhMDsWXXQV4hwt`+参数字典序+MD5，Python 复刻与官方脚本输出一致
- **设备注册协议端复刻**：`r_register_dev`（signature=md5(appid+值排序+appid)，body=base64(33字段环境指纹)）——纯 Python 拿到真 dfid
- 搜索(mobilecdn v3)/歌词(krc.php) 实弹可用；**播放 songinfo 稳定 30020**——有头真 Chrome 原生请求同样 30020（SSA 人机验证，CSDN 情报+kg-svr-version 2026-11 新增 KG-RC/KG-THash 头族）
- 下一步：真浏览器过人机验证摘 cookie / KG-RC 头逆向 / App 通道

## 站C 网易云音乐 ✅（免费歌协议端全链）
- 老接口体系游客可用：`/api/search/get/web` + `/api/song/enhance/player/url` → 免费歌 CDN 直链 4.8MB MP3 实弹；付费歌 -110（版权墙非技术）
- **weapi 加密 100% 复刻**（双层 AES+RSA 逆序明文）；**RSA 常量现场提取法**：core.js emoji 码表混淆（`bxq4O(['流泪','强'])`→010001）不靠背
- weapi 游客态收紧：**浏览器原生请求同样 50000005**=登录墙新常态

## 站D 汽水音乐 ❌（本机环境缺失）
- web 无播放器（官网=下载页，/luna/* 全回 SPA HTML）→ 无 web 协议面
- 字节三头（x-gorgon/x-ladon/x-medusa）为 native 计算（soda_music 项目 VM 去虚拟化实证三头不在 VM 内），需真机级调试环境——本机无越狱 iOS/root Android，环境缺失非技术失败

## 三轮总评
- 战果：**酷我/网易云 ✅ 实弹全链**（各下载真实 MP3）+ 酷狗算法层资产三件（infSign/设备注册/调用契约）+ 汽水定性
- 元方法再度验证：①老接口侦察先行（酷我 30 分钟通关）②「浏览器原生请求同码」= 平台墙判别法（酷狗/网易两次复用）③常量现场提取（网易 emoji 码表）> 社区背常量
- 平台风控分层图谱（2026-12 实测）：酷我（老通道免签）< 网易（游客老接口可用）< 酷狗（SSA 人机验证）< QQ音乐（双向加密+闭包化）< 汽水（字节三头 native）

# 四轮循环：酷狗 SSA 验证链 + KG-RC 归因（2026-12-18）

## 站B' 酷狗 SSA 链 ⚠️→✅算法层 100%（协议端五环全通，业务墙=登录态）
- **线索起点**：playbyAudio.js 里 `checkBrush(SSA-CODE,SSA-HMID)` → antiBrush → verify.min.js 完整验证 SDK
- **KG-RC 归因反转**：三前端 JS 零出现 KG-RC/KG-THash → 它们是 **App 客户端头**（CORS allow-headers 仅是网关允许列表）；web 端等价物=SSA 链——**方向修正避免了整个 KG-RC native 逆向的空转**
- **五环全通**：get_verify_info（sessionid/v_type=19 到手）→ v_type 分支表 → credibleSlide（可信滑块=无验证码假 UI）→ verify_user_info 加密（RSA-NoPadding B1B1EC76 + 魔改AES-CBC-Hex）→ 服务端解开进入业务判定
- **最终墙**：v_type=19 + userid=0 → 固定拒绝（官方设计=gotoVerifyLogin）；「无滑块自动过」只给已登录可信用户；登录需短信验证码
- **浏览器协处理器实战化**：CSP 挡静态注入 → `evaluate_script mainWorld=true`（CDP）在酷狗页面挂载整套 verify SDK → `window.AES/RSA` 现场生成 pk/params，协议端只做 HTTP——魔改 AES 不必硬啃

## 新沉淀判别法（并入 skill）
1. CORS allow-headers ≠ 前端生成头——先 grep 前端 JS 验证存在性再决定逆向方向
2. 错误文案区分解密层/业务层：「参数错误」=格式没解开，「验证失败」=格式通过业务拒绝
3. CDP mainWorld eval 绕页面 CSP 挂载任意全局
4. 浏览器协处理器：魔改加密的最低成本打法

# 五轮收口：酷狗 ⚠️→✅ 全链通关（2026-12-18）

- 用户在受控 Chrome 登录酷狗 → mainWorld 注入 getBaseInfo.min.js（页面原版已删，CDP 注本地副本）摘 token+userid → 协议端 infSign 带登录态打 songinfo → **err_code=0 + play_url**
- 实弹三首全通：原卡点曲 6.19MB / **VIP 歌晴天 4.22MB（登录权限生效）** / 免费歌 1.22MB
- 关键认知：**登录态下 30020/SSA 链根本不触发**——那条防线只针对游客/可疑请求；SSA 逆向的价值=确认"墙的形状"并验证绕不过（v_type=19 游客固定拒），真正钥匙是账号
- 固化 [kugou_client.py](../music_battle/kugou_client.py)：搜索→songinfo→下载三合一，token 失效重摘即可
- 平台风控终图谱：酷我（免签老通道）< 网易（游客老接口）< **酷狗（登录墙，登录即通）** < QQ音乐（双向加密+闭包化）< 汽水（字节三头 native）

# 六轮：QQ音乐 双向加密 ⚠️→✅ 通关（2026-12-18，CDP 协处理器打法）

- **算法宿主确认**：现网为 TME WebSec SDK（`__TmeWebSec_sign/seccgi`，vendor 取完即删，全局零残留）——旧文档 window._P 时代彻底终结，纯算法复刻成本超阈
- **CDP 协处理器四件套打通**：①mainWorld hook JSON.parse（解密出口）+XHR.send（密文入口）②UI 触发搜索（软导航不清 hook）③登录态（用户扫码 uin=3037404061）④**Performance API 直读播放直链**（免疫 hook 重置）
- **实弹**：搜索明文（林俊杰 10 首/邓紫棋）可重复提取；播放链路切歌触发 vkey → `ws6.stream.qqmusic.qq.com/...vkey=...` 协议端下载 938KB MP3（ID3/帧头验证）
- **权限矩阵**（普通账号）：VIP 歌=60s 试听片段（与酷狗普通账号完全同构）；搜索/列表/歌词全量明文
- 教训两条：①CDP evaluate 默认 isolated world，hook 页面 prototype 必须 mainWorld=true；②播放动作硬导航到 /player 必重置 hook——装 hook 要在新页 domcontentloaded 后、动作前
- 详情见 answers/qqmusic_battle/qqmusic_result.md

## 全战役终局（六轮）
| 平台 | 状态 | 墙性质 |
|---|---|---|
| 酷我 | ✅ 全链免签 | — |
| 网易云 | ✅ 免费歌全链（weapi 复刻+游客收紧） | 登录墙=数据层 |
| 酷狗 | ✅ 登录态全链（infSign+设备注册+SSA 链复刻） | VIP=数据层不可绕 |
| **QQ音乐** | **✅ CDP 协处理器全链（双向加密绕过）** | VIP=数据层不可绕 |
| 汽水 | ❌ 需真机 | 字节三头=native |
