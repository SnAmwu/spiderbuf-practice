# 小红书 登录链路 完整请求+响应

来源: `reg_chain_20260922_212004.jsonl`
- 总交互(请求↔响应): **12**  其中登录相关: **0**
- 状态码分布: {'200': 12}
- 域名分布: {'?': 3, '??': 1, 'apm-fe.xiaohongshu.com': 3, 'apm-native.xiaohongshu.com': 3, 'doh.pub': 1, 'lng.xiaohongshu.com': 1}
- brotli 解压: 可用


---
# 一、登录相关接口

---
# 二、其余全部接口

## 1 [h2] `POST https://?/api/collect` → 200
**请求头**
- `:method: POST`
- `:scheme: https`
- `:path: /api/collect`
- `batch: true`
- `accept: */*`
- `content-encoding: gzip`
- `x-ext-xhs-trackertype: 5`
- `accept-language: zh-CN,zh-Hans;q=0.9`
- `accept-encoding: gzip, deflate, br`
- `biz-type: apm_fe`
- `content-length: 1960`
- `charset: utf-8`
- `user-agent: discover/9.45.2 (iPhone; iOS 15.8.8; Scale/3.00) Resolution/1080*1920 Version/9.45.2 Build/9452801 Device/(Apple Inc.;iPhone9,4)`
**请求体**
```
<1960 bytes binary> 1f8b0800000000000213ed9b5d8c54571dc0b90bece0e2472529a114eb76dda6
```
**响应头**
- `:status: 200`
- `date: Tue, 22 Sep 2026 13:21:31 GMT`
- `content-type: text/json; charset=utf-8`
- `content-length: 41`
- `access-control-allow-origin: *`
- `access-control-allow-credentials: true`
- `access-control-allow-methods: GET,POST,OPTIONS,HEAD`
- `access-control-allow-headers: Accept,Authorization,Cache-Control,Content-Type,DNT,If-Modified-Since,Keep-Alive,Origin,User-Agent,X-Client-Build,X-Client-Platform,X-Client-Version,X-Mx-ReqToken,X-Requested-With,X-Sign,Batch,request...`
**响应体**
```
{
  "code": 0,
  "msg": "Success",
  "success": true
}
```

## 2 [h2] `POST https://?/api/collect` → 200
**请求头**
- `:method: POST`
- `:scheme: https`
- `:path: /api/collect`
- `batch: true`
- `accept: */*`
- `content-encoding: gzip`
- `x-ext-xhs-trackertype: 5`
- `accept-language: zh-CN,zh-Hans;q=0.9`
- `accept-encoding: gzip, deflate, br`
- `biz-type: apm_fe`
- `content-length: 1380`
- `charset: utf-8`
- `user-agent: discover/9.45.2 (iPhone; iOS 15.8.8; Scale/3.00) Resolution/1080*1920 Version/9.45.2 Build/9452801 Device/(Apple Inc.;iPhone9,4)`
**请求体**
```
<1380 bytes binary> 1f8b0800000000000213ed9a4f6c54451cc7fbb6b45b9740b0fe0929686add48
```
**响应头**
- `:status: 200`
- `date: Tue, 22 Sep 2026 13:21:35 GMT`
- `content-type: text/json; charset=utf-8`
- `content-length: 41`
- `access-control-allow-origin: *`
- `access-control-allow-credentials: true`
- `access-control-allow-methods: GET,POST,OPTIONS,HEAD`
- `access-control-allow-headers: Accept,Authorization,Cache-Control,Content-Type,DNT,If-Modified-Since,Keep-Alive,Origin,User-Agent,X-Client-Build,X-Client-Platform,X-Client-Version,X-Mx-ReqToken,X-Requested-With,X-Sign,Batch,request...`
**响应体**
```
{
  "code": 0,
  "msg": "Success",
  "success": true
}
```

## 3 [h2] `POST https://?/api/collect` → 200
**请求头**
- `:method: POST`
- `:scheme: https`
- `:path: /api/collect`
- `batch: true`
- `accept: */*`
- `content-encoding: gzip`
- `x-ext-xhs-trackertype: 5`
- `accept-language: zh-CN,zh-Hans;q=0.9`
- `accept-encoding: gzip, deflate, br`
- `biz-type: apm_fe`
- `content-length: 736`
- `charset: utf-8`
- `user-agent: discover/9.45.2 (iPhone; iOS 15.8.8; Scale/3.00) Resolution/1080*1920 Version/9.45.2 Build/9452801 Device/(Apple Inc.;iPhone9,4)`
**请求体**
```
<736 bytes binary> 1f8b08000000000002137d934f68134b18c03b691bebfa148954247858961c1e
```
**响应头**
- `:status: 200`
- `date: Tue, 22 Sep 2026 13:21:43 GMT`
- `content-type: text/json; charset=utf-8`
- `content-length: 41`
- `access-control-allow-origin: *`
- `access-control-allow-credentials: true`
- `access-control-allow-methods: GET,POST,OPTIONS,HEAD`
- `access-control-allow-headers: Accept,Authorization,Cache-Control,Content-Type,DNT,If-Modified-Since,Keep-Alive,Origin,User-Agent,X-Client-Build,X-Client-Platform,X-Client-Version,X-Mx-ReqToken,X-Requested-With,X-Sign,Batch,request...`
**响应体**
```
{
  "code": 0,
  "msg": "Success",
  "success": true
}
```

## 4 [h2] `? https://??` → 200
**请求头**
**响应头**
- `:status: 200`
- `date: Tue, 22 Sep 2026 13:21:23 GMT`
- `content-type: text/json; charset=utf-8`
- `content-length: 41`
- `access-control-allow-origin: *`
- `access-control-allow-credentials: true`
- `access-control-allow-methods: GET,POST,OPTIONS,HEAD`
- `access-control-allow-headers: Accept,Authorization,Cache-Control,Content-Type,DNT,If-Modified-Since,Keep-Alive,Origin,User-Agent,X-Client-Build,X-Client-Platform,X-Client-Version,X-Mx-ReqToken,X-Requested-With,X-Sign,Batch,request...`
**响应体**
```
{
  "code": 0,
  "msg": "Success",
  "success": true
}
```

## 5 [h2] `POST https://apm-fe.xiaohongshu.com/api/data` → 200
**请求头**
- `:method: POST`
- `:scheme: https`
- `:path: /api/data`
- `:authority: apm-fe.xiaohongshu.com`
- `content-type: application/octet-stream`
- `batch: true`
- `accept: */*`
- `content-encoding: gzip`
- `x-ext-xhs-trackertype: 5`
- `accept-language: zh-CN,zh-Hans;q=0.9`
- `accept-encoding: gzip, deflate, br`
- `biz-type: apm_fe`
- `charset: utf-8`
- `user-agent: discover/9.45.2 (iPhone; iOS 15.8.8; Scale/3.00) Resolution/1080*1920 Version/9.45.2 Build/9452801 Device/(Apple Inc.;iPhone9,4)`
- `content-length: 939`
**请求体**
```
<939 bytes binary> 1f8b0800000000000213ed975b6f9b481480ff8a354f6d65c85c18609ca7266e
```
**响应头**
- `:status: 200`
- `date: Tue, 22 Sep 2026 13:21:26 GMT`
- `content-type: text/json; charset=utf-8`
- `content-length: 41`
- `server: nginx`
- `access-control-allow-origin: *`
- `access-control-allow-credentials: true`
- `access-control-allow-methods: GET,POST,OPTIONS,HEAD`
- `access-control-allow-headers: Accept,Authorization,Cache-Control,Content-Type,DNT,If-Modified-Since,Keep-Alive,Origin,User-Agent,X-Client-Build,X-Client-Platform,X-Client-Version,X-Mx-ReqToken,X-Requested-With,X-Sign,Batch,request...`
- `xhs-request-time: 0.001`
**响应体**
```
{
  "code": 0,
  "msg": "Success",
  "success": true
}
```

## 6 [h2] `POST https://apm-fe.xiaohongshu.com/api/data` → 200
**请求头**
- `:method: POST`
- `:scheme: https`
- `:path: /api/data`
- `:authority: apm-fe.xiaohongshu.com`
- `content-type: application/octet-stream`
- `batch: true`
- `accept: */*`
- `content-encoding: gzip`
- `x-ext-xhs-trackertype: 5`
- `accept-language: zh-CN,zh-Hans;q=0.9`
- `accept-encoding: gzip, deflate, br`
- `biz-type: apm_fe`
- `charset: utf-8`
- `user-agent: discover/9.45.2 (iPhone; iOS 15.8.8; Scale/3.00) Resolution/1080*1920 Version/9.45.2 Build/9452801 Device/(Apple Inc.;iPhone9,4)`
- `content-length: 858`
**请求体**
```
<858 bytes binary> 1f8b0800000000000213ed966d6bdc3810c7bf8ad1abb6d88e244bb6bc79d564
```
**响应头**
- `:status: 200`
- `date: Tue, 22 Sep 2026 13:21:30 GMT`
- `content-type: text/json; charset=utf-8`
- `content-length: 41`
- `server: nginx`
- `access-control-allow-origin: *`
- `access-control-allow-credentials: true`
- `access-control-allow-methods: GET,POST,OPTIONS,HEAD`
- `access-control-allow-headers: Accept,Authorization,Cache-Control,Content-Type,DNT,If-Modified-Since,Keep-Alive,Origin,User-Agent,X-Client-Build,X-Client-Platform,X-Client-Version,X-Mx-ReqToken,X-Requested-With,X-Sign,Batch,request...`
- `xhs-request-time: 0.030`
**响应体**
```
{
  "code": 0,
  "msg": "Success",
  "success": true
}
```

## 7 [h2] `POST https://apm-fe.xiaohongshu.com/api/data` → 200
**请求头**
- `:method: POST`
- `:scheme: https`
- `:path: /api/data`
- `:authority: apm-fe.xiaohongshu.com`
- `content-type: application/octet-stream`
- `batch: true`
- `accept: */*`
- `content-encoding: gzip`
- `x-ext-xhs-trackertype: 5`
- `accept-language: zh-CN,zh-Hans;q=0.9`
- `accept-encoding: gzip, deflate, br`
- `biz-type: apm_fe`
- `charset: utf-8`
- `user-agent: discover/9.45.2 (iPhone; iOS 15.8.8; Scale/3.00) Resolution/1080*1920 Version/9.45.2 Build/9452801 Device/(Apple Inc.;iPhone9,4)`
- `content-length: 638`
**请求体**
```
<2638 bytes binary> 1f8b0800000000000213ed9c5f8c5c551dc77bb7b4b32c016b0d48d602cbb2c2
```
**响应头**
- `:status: 200`
- `date: Tue, 22 Sep 2026 13:21:36 GMT`
- `content-type: text/json; charset=utf-8`
- `content-length: 41`
- `server: nginx`
- `access-control-allow-origin: *`
- `access-control-allow-credentials: true`
- `access-control-allow-methods: GET,POST,OPTIONS,HEAD`
- `access-control-allow-headers: Accept,Authorization,Cache-Control,Content-Type,DNT,If-Modified-Since,Keep-Alive,Origin,User-Agent,X-Client-Build,X-Client-Platform,X-Client-Version,X-Mx-ReqToken,X-Requested-With,X-Sign,Batch,request...`
- `xhs-request-time: 0.072`
**响应体**
```
{"code":0,"msg":"Success","success":true}{"code":0,"msg":"Success","success":true}
```

## 8 [h2] `POST https://apm-native.xiaohongshu.com/api/collect` → 200
**请求头**
- `:method: POST`
- `:scheme: https`
- `:path: /api/collect`
- `:authority: apm-native.xiaohongshu.com`
- `accept: */*`
- `content-type: application/octet-stream`
- `x-ext-xhs-trackertype: 5`
- `charset: utf-8`
- `content-encoding: gzip`
- `user-agent: discover/9.45.2 (iPhone; iOS 15.8.8; Scale/3.00) Resolution/1080*1920 Version/9.45.2 Build/9452801 Device/(Apple Inc.;iPhone9,4)`
- `content-length: 720`
- `accept-encoding: gzip, deflate, br`
- `accept-language: zh-CN,zh-Hans;q=0.9`
**请求体**
```
<720 bytes binary> 1f8b08000000000002135d523d6fd4301826b994b66e8f42cac7491d38a06b82
```
**响应头**
- `:status: 200`
- `date: Tue, 22 Sep 2026 13:21:53 GMT`
- `content-type: text/json; charset=utf-8`
- `content-length: 41`
- `access-control-allow-origin: *`
- `access-control-allow-credentials: true`
- `access-control-allow-methods: GET,POST,OPTIONS,HEAD`
- `access-control-allow-headers: Accept,Authorization,Cache-Control,Content-Type,DNT,If-Modified-Since,Keep-Alive,Origin,User-Agent,X-Client-Build,X-Client-Platform,X-Client-Version,X-Mx-ReqToken,X-Requested-With,X-Sign,Batch,request...`
**响应体**
```
{
  "code": 0,
  "msg": "Success",
  "success": true
}
```

## 9 [h2] `POST https://apm-native.xiaohongshu.com/api/collect` → 200
**请求头**
- `:method: POST`
- `:scheme: https`
- `:path: /api/collect`
- `:authority: apm-native.xiaohongshu.com`
- `accept: */*`
- `content-type: application/octet-stream`
- `x-ext-xhs-trackertype: 5`
- `charset: utf-8`
- `content-encoding: gzip`
- `user-agent: discover/9.45.2 (iPhone; iOS 15.8.8; Scale/3.00) Resolution/1080*1920 Version/9.45.2 Build/9452801 Device/(Apple Inc.;iPhone9,4)`
- `content-length: 720`
- `accept-encoding: gzip, deflate, br`
- `accept-language: zh-CN,zh-Hans;q=0.9`
**请求体**
```
<720 bytes binary> 1f8b08000000000002135d523d53d4401836b920b070a2c18f9ba1f0d46b1393
```
**响应头**
- `:status: 200`
- `date: Tue, 22 Sep 2026 13:22:43 GMT`
- `content-type: text/json; charset=utf-8`
- `content-length: 41`
- `access-control-allow-origin: *`
- `access-control-allow-credentials: true`
- `access-control-allow-methods: GET,POST,OPTIONS,HEAD`
- `access-control-allow-headers: Accept,Authorization,Cache-Control,Content-Type,DNT,If-Modified-Since,Keep-Alive,Origin,User-Agent,X-Client-Build,X-Client-Platform,X-Client-Version,X-Mx-ReqToken,X-Requested-With,X-Sign,Batch,request...`
**响应体**
```
{
  "code": 0,
  "msg": "Success",
  "success": true
}
```

## 10 [h2] `POST https://apm-native.xiaohongshu.com/api/v2/collect` → 200
**请求头**
- `:method: POST`
- `:scheme: https`
- `:path: /api/v2/collect`
- `:authority: apm-native.xiaohongshu.com`
- `accept: */*`
- `content-type: application/octet-stream`
- `x-ext-xhs-trackertype: 5`
- `charset: utf-8`
- `content-encoding: gzip`
- `user-agent: discover/9.45.2 (iPhone; iOS 15.8.8; Scale/3.00) Resolution/1080*1920 Version/9.45.2 Build/9452801 Device/(Apple Inc.;iPhone9,4)`
- `content-length: 696`
- `accept-encoding: gzip, deflate, br`
- `accept-language: zh-CN,zh-Hans;q=0.9`
**请求体**
```
<696 bytes binary> 1f8b08000000000002137d924f4854411cc79d5dfff5a4b00d42960e8bbe4348
```
**响应头**
- `:status: 200`
- `date: Tue, 22 Sep 2026 13:22:07 GMT`
- `content-type: text/json; charset=utf-8`
- `content-length: 41`
- `server: nginx`
- `access-control-allow-origin: *`
- `access-control-allow-credentials: true`
- `access-control-allow-methods: GET,POST,OPTIONS,HEAD`
- `access-control-allow-headers: Accept,Authorization,Cache-Control,Content-Type,DNT,If-Modified-Since,Keep-Alive,Origin,User-Agent,X-Client-Build,X-Client-Platform,X-Client-Version,X-Mx-ReqToken,X-Requested-With,X-Sign,Batch,request...`
- `xhs-request-time: 0.026`
**响应体**
```
{
  "code": 0,
  "msg": "Success",
  "success": true
}
```

## 11 [h2] `GET https://doh.pub/dns-query?name=apm-fe.xiaohongshu.com` → 200
**请求头**
- `:method: GET`
- `:scheme: https`
- `:path: /dns-query?name=apm-fe.xiaohongshu.com`
- `:authority: doh.pub`
- `user-agent: discover/9452801 CFNetwork/1335.0.3.4 Darwin/21.6.0`
- `accept: application/dns-json`
- `accept-language: zh-CN,zh-Hans;q=0.9`
- `accept-encoding: gzip, deflate, br`
**响应头**
- `:status: 200`
- `server: nginx`
- `date: Tue, 22 Sep 2026 13:21:21 GMT`
- `content-type: application/json`
- `content-length: 372`
**响应体**
```
{
  "Status": 0,
  "TC": false,
  "RD": true,
  "RA": true,
  "AD": false,
  "CD": false,
  "Question": [
    {
      "name": "apm-fe.xiaohongshu.com.",
      "type": 1
    }
  ],
  "Answer": [
    {
      "name": "apm-fe.xiaohongshu.com.",
      "type": 5,
      "TTL": 276,
      "data": "lb-ohtjikul-jmn2p8ec53b49d7r.clb.ap-shanghai.tencentclb.com."
    },
    {
      "name": "lb-ohtjikul-jmn2p8ec53b49d7r.clb.ap-shanghai.tencentclb.com.",
      "type": 1,
      "TTL": 42,
      "data": "121.233.238.187"
    }
  ]
}
```

## 12 [h2] `POST https://lng.xiaohongshu.com/api/collect` → 200
**请求头**
- `:method: POST`
- `:scheme: https`
- `:path: /api/collect`
- `:authority: lng.xiaohongshu.com`
- `accept: */*`
- `content-type: application/octet-stream`
- `x-ext-xhs-trackertype: 5`
- `charset: utf-8`
- `content-encoding: gzip`
- `user-agent: discover/9.45.2 (iPhone; iOS 15.8.8; Scale/3.00) Resolution/1080*1920 Version/9.45.2 Build/9452801 Device/(Apple Inc.;iPhone9,4)`
- `content-length: 729`
- `accept-encoding: gzip, deflate, br`
- `accept-language: zh-CN,zh-Hans;q=0.9`
**请求体**
```
<729 bytes binary> 1f8b08000000000002137d924d68134114803b691bebfa83442a123c2c4b0e52
```
**响应头**
- `:status: 200`
- `date: Tue, 22 Sep 2026 13:21:20 GMT`
- `content-type: text/json; charset=utf-8`
- `content-length: 41`
- `access-control-allow-origin: *`
- `access-control-allow-credentials: true`
- `access-control-allow-methods: GET,POST,OPTIONS,HEAD`
- `access-control-allow-headers: Accept,Authorization,Cache-Control,Content-Type,DNT,If-Modified-Since,Keep-Alive,Origin,User-Agent,X-Client-Build,X-Client-Platform,X-Client-Version,X-Mx-ReqToken,X-Requested-With,X-Sign,Batch,request...`
**响应体**
```
{
  "code": 0,
  "msg": "Success",
  "success": true
}
```