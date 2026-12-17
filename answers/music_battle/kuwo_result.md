# 站A 酷我音乐 ✅ 2026-12-17（全链协议端，零浏览器）

## 通道
- **搜索**：`search.kuwo.cn/r.s` 老接口免签免token
  `http://search.kuwo.cn/r.s?all=<kw>&ft=music&rformat=json&encoding=utf8&pn=0&rn=10`
  → 返回类 dict 字面量（单引号 JSON），abslist 含 rid/ARTIST/SONGNAME/FORMS/MINFO
- **播放直链**：`nmobi.kuwo.cn/mobily.s`（移动端老接口，**仅认 App UA**）
  `https://nmobi.kuwo.cn/mobily.s?type=convert_url2&br=<bitrate>&rid=<rid>`
  UA 必须 App 型（如 `koow uat/2.9.7 (Android 12; Mi 11)`）——浏览器 UA 404、mobile.kuwo.cn 403
- **验证**：320k MP3 直链 200，头字节 `ID3\x03` 实弹下载成功（kuwo_test.mp3）

## 关键发现
1. **同一域名族多主机风控不一致**：www.kuwo.cn/api/www/* 全线 "The request is illegal!"（需 secret+H5 风控 token），但 search.kuwo.cn / nmobi.kuwo.cn 老接口体系零风控还活着——**移动端老接口是酷我的免签通道**
2. **UA 是唯一门禁**：nmobi 只验 User-Agent 形态，无签名无 cookie 无设备指纹
3. 音质档位 br 参数：96k/128k/320k mp3、2000k flac（未全验证，320k 实证）
4. web 端新接口（antiserver 体系）才需要 secret+reqId 链——不需要打它

## 复用判别法
- 「老接口三查」：查 m 端 / 查 mobi 端 / 查 r.s 老网关——大厂新风控上线≠全站加固，老通道经常还在（酷我=活例）
