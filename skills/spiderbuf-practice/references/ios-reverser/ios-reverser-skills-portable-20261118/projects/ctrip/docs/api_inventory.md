# 携程旅行 HTTP/2 接口清单（Frida SSL 抓包解析）

来源: `ctrip_20260717_231559.jsonl`

- h2 请求(去重后): **18**  原始: 41
- h2 响应状态分布: {'200': 40, '400': 1}
- 请求域名分布: {'m.ctrip.com': 13, 'openspeech.bytedance.com': 1, 'ubtlog.ctrip.com': 2, 'dimg04.c-ctrip.com': 1, 'bd-d.tripcdn.cn': 5, 'ma-adx.ctrip.com': 19}

## 接口列表(按域名分组)

### bd-d.tripcdn.cn
- `GET /images/1me1v12000t5jfvd1B7E5_W_800_0_R20_Q80.jpg_.avif?proc=namelogo/d_100`
- `GET /images/1h65g12000oc2qw205B9D_R_48_48.jpg_.avif`
- `GET /images/0zg4m12000t3mz8zr73FE.jpg_.avif`
- `GET /images/0zg5j12000t5mdpuo0AE8.jpg_.avif`
- `GET /images/0zg5h12000sur6gkfEB6D.jpg_.avif`

### dimg04.c-ctrip.com
- `GET /images/0zg0g12000stwzhc9239F.jpg`

### m.ctrip.com
- `POST /restapi/soa2/23196/json/getServerIP?__gw_os=IOS&__gw_platform=APP&__gw_appid=99999999&__gw_ver=894.002`
  签名/鉴权 header:
    - `x-ctx-privacyrestrictedmode: 0`
    - `x-ctx-agingaccessiblemode: 0`
    - `x-ctx-personal-ads-recommend: 1`
    - `x-ctx-locale: zh-CN`
    - `x-ctx-ubt-pageid: sdk_app_launch`
    - `x-ctx-currency: CNY`
    - `x-ctx-ubt-sid: 1`
    - `x-traceid: 99999999-12001057790335419290-1784301362-1`
    - `duid: (null)`
    - `x-ctx-personal-recommend: 1`
    - `x-ctx-ubt-vid: 28B26D47764446268E7FFB3F3EF3EA18`
    - `cid: 12001057790335419290`
    - `x-ctx-unit: METRIC`
    - `x-ctx-group: ctrip`
    - `x-ctx-clientversion: 894.002`
    - `x-ctx-ubt-pvid: 10`
    - `x-ctx-transactionid: 4F6750A8-FD28-4799-B19B-1F23AAFF071B`
    - `x-ctx-region: CN`
    - `x-payload-source: `
- `POST /restapi/soa2/18088/getAppStaticResource?__gw_os=IOS&__gw_platform=APP&__gw_appid=99999999&__gw_ver=894.002`
  签名/鉴权 header:
    - `x-ctx-region: CN`
    - `x-ctx-agingaccessiblemode: 0`
    - `x-ctx-personal-ads-recommend: 1`
    - `x-ctx-locale: zh-CN`
    - `x-ctx-ubt-pageid: sdk_app_launch`
    - `x-ctx-currency: CNY`
    - `x-ctx-ubt-sid: 1`
    - `x-traceid: 99999999-12001057790335419290-1784301363-7`
    - `x-ctx-ubt-vid: 28B26D47764446268E7FFB3F3EF3EA18`
    - `x-ctx-personal-recommend: 1`
    - `cid: 12001057790335419290`
    - `x-ctx-unit: METRIC`
    - `x-ctx-group: ctrip`
    - `x-ctx-clientversion: 894.002`
    - `x-ctx-ubt-pvid: 10`
    - `x-ctx-transactionid: B04A7701-80BE-4B18-8F55-23578D8D2AAD`
    - `x-ctx-privacyrestrictedmode: 0`
    - `x-payload-source: `
- `POST /restapi/soa2/11600/heartBeat.json?__gw_os=IOS&__gw_platform=APP&__gw_appid=99999999&__gw_ver=894.002`
  签名/鉴权 header:
    - `x-ctx-region: CN`
    - `x-ctx-agingaccessiblemode: 0`
    - `cookie: _n_cid=12001057790335419290`
    - `x-ctx-personal-ads-recommend: 1`
    - `x-ctx-locale: zh-CN`
    - `x-ctx-ubt-pageid: home`
    - `x-ctx-currency: CNY`
    - `x-ctx-ubt-sid: 1`
    - `x-traceid: 99999999-12001057790335419290-1784301368-29`
    - `x-ctx-ubt-vid: 28B26D47764446268E7FFB3F3EF3EA18`
    - `x-ctx-personal-recommend: 1`
    - `cid: 12001057790335419290`
    - `x-ctx-unit: METRIC`
    - `x-ctx-group: ctrip`
    - `x-ctx-clientversion: 894.002`
    - `x-ctx-ubt-pvid: 11`
    - `x-ctx-transactionid: 39121549-7959-4FCF-80A7-011F337E9D32`
    - `x-ctx-privacyrestrictedmode: 0`
    - `x-payload-source: C1CECCDC6347957AC2A8BFF1FFBCDCAE38475A6A04DC32D5566A5B42B0971DF7C67829F5361`
- `POST /restapi/soa2/16250/incrQueryTrans`
  签名/鉴权 header:
    - `cookie: _n_cid=12001057790335419290`
- `POST /restapi/soa2/18088/getAppConfig`
- `POST /restapi/soa2/33314/json/report`
  签名/鉴权 header:
    - `cookie: _n_cid=12001057790335419290`
- `POST /restapi/soa2/13916/json/tripAds`
  签名/鉴权 header:
    - `x-ctx-personal-ads-recommend: 1`
- `POST /restapi/soa2/23196/json/getUbtServerIP`

### ma-adx.ctrip.com
- `GET /_ma.gif?key=pm&c=eAFdUttu2zAM_Rc_14Zulqy92WmMbsDmrk3RtW-KpbpCEtvzJWgx7N9HSukeahg2echDUjz6kxj7du_m2Q_9V5t8SfK65Nei4imtqzoVZV2lZbWl6YZt8poRWcpaJ1eJ6RwkE7RGf3YTODQjWQTGCBSZFhmDlL1pD900rL3dHH17MPsjkpdpdRicTI-N_e3r0CPQmtNofNd7RCnJKVcc4egzQgBTShPOc0E109iz9ct7iMOE6E7OLDDWpxLWmWOAeK61ZpJJSkihtJAUSNadfRsp5PKk-P_0-Yj9ZyzvIx7n9qb5sUVwHmNbsF8mc8IYlu9cb8OecF5_GneRhiHwAgVORunuoXm6uyFU_No8fts9Pjd33382mAT0t0st3y-uX3avLlTHgifTQozAdj6eAB6wezmOsHDIGSy6cdH6SgA0zAg098E8g03zTAXNxqOJCnBNJUMBxgnWAylR5cn9Xt28hLmFs5Yrl6dEWpcKY2S6LyhLSevyF6UKbgu8BvOwTpcFF0WQbV4ms7guSgeHzzXHy7WGqmCcg8GKislroZQUQoBoxVbVdcVrvoW3pEXy9x-XVL0a&ts=1784301367381&firstImp=0`
  签名/鉴权 header:
    - `cookie: _n_cid=12001057790335419290`

### openspeech.bytedance.com
- `GET /api/v3/sauc/bigmodel_async`

### ubtlog.ctrip.com
- `POST /ubtlog/getflamegraphinfo`
  签名/鉴权 header:
    - `x-ctx-personal-ads-recommend: 1`
    - `x-ctx-agingaccessiblemode: 0`
    - `x-ctx-ubt-pageid: sdk_app_launch`
    - `x-ctx-ubt-sid: 1`
    - `x-ctx-ubt-vid: 28B26D47764446268E7FFB3F3EF3EA18`
    - `x-ctx-personal-recommend: 1`
    - `x-ctx-clientversion: 894.002`
    - `x-ctx-transactionid: 195D6C8A-472F-412E-B02F-F7D74C3AB870`
    - `x-ctx-ubt-pvid: 10`
    - `x-ctx-privacyrestrictedmode: 0`
    - `x-payload-source: `
- `POST /ubtlog/getPush`