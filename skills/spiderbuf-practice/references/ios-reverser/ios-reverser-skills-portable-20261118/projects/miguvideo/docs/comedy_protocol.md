# 喜剧+剧场 — 本地纯协议

> 2026-08-21 e2e：独立身份（非真机模板）打通。不连设备、不走浏览器。
> 判官：`code=200` + 页 title=`喜剧+剧场` + 楼层带 `pID`。

## 链路

```
GET display-sc.miguvideo.com/display/v3/static/{pageId}
  → groups[].components[].dataSourceRequest
GET {uri}/{poolId}
```

| 常量 | 值 |
|---|---|
| pageId | `cca27f7a71b84f68b3f1a43b9421fb38` |
| 无 query `sign` | `responseEncryption=false` |
| 楼层 URL | `uri` + `/` + `poolId` |

分类跳转是另一张 display 页（同一套头）：

| 分类 | pageID |
|---|---|
| 欢乐剧集 | `9a4d2a91db6b42a184237ab66fa689ee` |
| 爆笑电影 | `7e83dc49f7154f34b1dc0e99965c73ba` |
| 解压综艺 | `cf88754f4fa74a36b02cea306e5a7d48` |

## 本地要算的头

| 字段 | 来源 |
|---|---|
| `l_t` | 启动 unix 秒 |
| `l_s` | `MD5(l_t + clientid)` |
| `csessionid` | `clientid + idfv + UUIDv4` |
| `buss_id` | 每请求 32 hex |
| `clientid` / `idfv` / `sdkceid` / cookie | 本地生成一次，写入 `artifacts/local_identity.json`（**不复用真机**） |

其余（`appversion` / `appid` / channel）是 App 常量。

**不需要**：`mrule/check`、`playurl` `sign`、活动 RSA。那些不在喜剧楼层链上。

## 入口

```bash
.venv\Scripts\python.exe projects\miguvideo\scripts\comedy_client.py
```

产物：`artifacts/comedy_local/report.json`（本轮 12/12 楼层 `code=200`，焦点图含 `pID=713683269` 等）。
