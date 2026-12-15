# 咪咕视频 6.6.25 数据接口（冷启动 spawn 首轮）

> 2026-08-21，`systemagentd@27045` + `libboringssl` SSL hook。ALPN = http/1.1 为主，少量 h2。
> 业务明文已出。模块里还有 `Cronet` / `Tquic` / `LibNetWork`，本轮业务接口走系统 TLS，未另钩 QUIC。

## 业务域

| Host | 职责 |
|---|---|
| `app-sc.miguvideo.com` | 启动配置 / 导航 / 会员权益 / HTTPDNS |
| `v1-sc.miguvideo.com` | 参数表 / 规则引擎 / 分享通道 |
| `v2-sc.miguvideo.com` | 节目静态缓存 / 推荐内容池 / 搜索榜 |
| `v3-sc.miguvideo.com` | 节目 datavo |
| `display-sc.miguvideo.com` / `display.miguvideo.com` | 首页/频道楼层 |
| `recommend-dy.miguvideo.com` | 动态推荐 merge |
| `play.miguvideo.com` | **播放地址** `playurl` |
| `v.miguvideo.com` | 活动 / 对时 / mrule |
| `vmesh.miguvideo.com` | 灰度 / 用户标签 / 海外用户类型 |
| `migu-app-umnb.miguvideo.com` | 鉴权 / 分辨率 |
| `passport.migu.cn` | 登录通行证 |
| `jadeiteapp.migu.cn` | 搜索 spotlight / hotword |
| `public-deliver4.miguvideo.com` | 运营位投放 |

## 关键接口

- `GET play.miguvideo.com/playurl/v1/play/playurl` — 带 `sign` + `salt`
- `POST display.miguvideo.com/recommend/v3/common/data-list`
- `POST recommend-dy.miguvideo.com/recommend-dynamic/dataSource/v1/recommend/merge`
- `GET display-sc.miguvideo.com/display/v3/static/{pageId}`
- `GET v3-sc.miguvideo.com/program/v4/staticcache/datavo/{cid}/…`
- `GET v2-sc.miguvideo.com/program/staticcache/v1/recommend/contentPool/…`
- `GET migu-app-umnb.miguvideo.com/authen/videoResolutionQuery`
- `GET passport.migu.cn/client/ckRequest` · `funcManager`
- `GET jadeiteapp.migu.cn/search/spotlight` · `search/hotword`
- 多接口带 `clientId` + `sign`（活动/投放/对时）

完整 req/resp：`artifacts/flows_full.json`（`parse_flows.py` 产出）。
