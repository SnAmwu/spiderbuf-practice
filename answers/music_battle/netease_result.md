# 站C 网易云音乐 ✅ 2026-12-17（免费歌协议端全链，MP3 实弹下载）

## 通道（三层接口形态实证）
1. **老接口体系（游客可用，本轮主力）**
   - 搜索：`GET https://music.163.com/api/search/get/web?s=<kw>&type=1&limit=10` 免签免token
   - 歌单详情：`GET /api/song/detail/?id=<sid>&ids=[<sid>]`
   - 播放直链：`GET /api/song/enhance/player/url?id=<sid>&ids=[<sid>]&br=320000`
     - 免费歌（fee=8）：**200 返回真实 CDN url**（m10/m801.music.126.net）→ 4.8MB MP3 下载成功（ID3 头）
     - 付费歌（fee=1）：`url:null, code:-110` = 版权墙（账号权限问题，非技术）
2. **weapi 体系（游客态已收紧）**
   - 加密复刻 100% 成功：两层 AES-CBC（preset `0CoJUm6Qyw8W8jud` + 随机16位secKey）+ RSA(010001, modulus `00e0b509...b8e7`) 逆序明文
   - **常量提取法**：core.js 里 RSA 常量是 emoji 码表混淆（`bxq4O(['流泪','强'])`→拼出'010001'；`BH8O.md` 全表→modulus）——现场提取不靠背
   - 实弹结果：**真实浏览器原生 cloudsearch 请求也返回 `{"code":50000005}`**（17字节）→ 50000005=游客 weapi 拒绝，新常态；登录态+csrf_token 才有数据
3. **eapi 体系（App 网关）**：interface3 静默空 body——缺 App 伪装头族（os/appver/schema），扩展项未深挖

## 判别法沉淀
- 「浏览器原生请求返回同一错误码」= 平台级策略墙（登录墙/风控），排除自身实现错误——本轮两次用到（酷狗30020/网易50000005）
- 老接口不会全下线：`music.163.com/api/...` 体系至今活着，**游客可搜可免费听**，weapi 只是登录态入口
- 付费歌 fee=1 → -110；免费歌 fee=8 → 200：搜索结果里按 fee 字段先过滤，避免空手打播放接口
