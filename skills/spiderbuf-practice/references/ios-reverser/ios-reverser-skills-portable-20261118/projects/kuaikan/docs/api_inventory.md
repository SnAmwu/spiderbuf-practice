# 快看漫画 HTTP/2 接口清单(抓包解析)

来源: `kuaikan_20260712_200632.jsonl`

- h2 请求(去重后): **90**  原始: 135
- h2 响应状态分布: {'200': 134, '403': 1}
- 请求域名分布: {'dig.bdurl.net': 1, 'analytics.oceanengine.com': 1, 'ipv4.kkmh.com': 2, 'ipv6.kkmh.com': 2, 'api.kkmh.com': 75, 'pay.kkmh.com': 9, 'init.kkmh.com': 1, 'vod-settings.volcvod.com': 1, 'api-access.pangolin-sdk-toutiao1.com': 5, 'api-access.pangolin-sdk-toutiao.com': 7, 'sf3-fe-tos.pglstatp-toutiao.com': 3, 'lf-cdn-tos.bytescm.com': 1, 'sf6-fe-tos.pglstatp-toutiao.com': 1, 'toblog.ctobsnssdk.com': 3, 'mi.gdt.qq.com': 1, 'appcache.kkmh.com': 1, 'klink.volceapplog.com': 2, 'toblog.volceapplog.com': 3, 'social.kkmh.com': 3, 'xlog.jd.com': 4, 'janapi.jd.com': 1, 'mssdk.volces.com': 4, 'v5-ex-be-pack.pglstatp-toutiao.com': 1, 'p3-be-pack-sign.pglstatp-toutiao.com': 3}

## 接口列表(按域名分组)

### analytics.oceanengine.com
- `POST /sdk/app`

### api-access.pangolin-sdk-toutiao.com
- `POST /api/ad/union/sdk/settings/?aid=5000546&version_code=7.0.1.3&device_platform=iphone`
- `POST /api/ad/union/server_bidding/pre_fetch/?aid=5000546&version_code=7.0.1.3&device_platform=iphone`
- `POST /api/ad/union/sdk/get_ads/?aid=5000546&version_code=7.0.1.3&device_platform=iphone`

### api-access.pangolin-sdk-toutiao1.com
- `POST /api/ad/union/sdk/stats/batch/?aid=5000546&version_code=7.0.1.3&device_platform=iphone`

### api.kkmh.com
- `POST /v1/promote/quick_attribute`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `GET /v2/scheme/list?new_device=false`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `GET /user/scene/api/lifecycle/info`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `POST /v3/ad/show`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `GET /v2/app/common_config/business_config`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `GET /v2/h5/topic/avg/chapter/preload`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `GET /v2/icons/bottom`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `GET /v2/app/app_cloud_config/list_by_version_sdk`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `GET /v2/app/common_config/game_switch`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `GET /v1/business/activities/get?gender=1&is_new_device=false`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `GET /v1/checkin/api/check/access_info`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `GET /v1/deeplink/evoke/attribute?firstOpen=0&platform=iOS&protocolDirectPass=0&userAction=3`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `POST /v1/device/active`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `GET /v2/app/young_config/get`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `GET /v3/ad/gift/activity/list`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `POST /v3/ad/sdk/config`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `GET /v1/danmu/bubble`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `GET /v2/app/privacy_policy/pop`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `POST /v3/ad/material/cache`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `GET /v2/checkin/task_center/global_task?ab_identity=s_task_mhxq_c&comic_id=0&need_combo_task=false&task_type=1&topic_id=0`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `GET /v1/business/mine/business_config?gender=1`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `POST /v1/device/did/create`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `GET /v2/topic/fav/timeline_tab_v2?filter_id=0&last_refresh_time=1783857708572&order_type=by_update&since=0&size=20`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `GET /v1/ironman/discovery_v2/tab_list_v3?gender=1&location=6`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `GET /v1/checkin/api/new_user/tab_info`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `POST /v3/ad/upload`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `GET /v1/business/fake_push/info?gender=1&page_source=26&slide_comic=0`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `POST /v1/pull_old/open_app`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `POST /horadric/api/logcollection/v2/event/add`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `GET /v2/topic/discovery_v2/list?cold_boot=1&extra_info=&gender=1&recommend_type=&refresh_times=3&since=0&size=10&tab_id=201`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `POST /v1/app_data`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `POST /v1/business/resource/report`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `GET /v2/timeline/all_status?max_since=0&operator_count=4&start_time=1783856201771&test=s_N_UI_a`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `GET /v1/freestyle/home_recommend/creator/notification`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `GET /v1/freestyle/home_recommend/list_cards?feedType=13&gender=1&page_num=1&refresh_type=1&source=2`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `POST /v3/ad/batch/upload`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `GET /v1/business/role_group/banner/list?gender=1`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `GET /v1/checkin/api/benefit/pop_and_assign`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `GET /v2/checkin/task_center/checkin_list_for_home_page_pop`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `GET /user/scene/api/back_benefit/pop`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `GET /v1/checkin/api/churn_risk/user/module_info`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `GET /v2/passport/user/configs`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `GET /v2/app/kklog/check`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `GET /v3/ad/ipdx/query`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `POST /v3/ad/kk_brand/show`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `POST /v1/device/push_info`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `GET /v2/app/ios_update_info`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `POST /horadric/api/logcollection/v2/event/add/heartbeat`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`

### appcache.kkmh.com
- `GET /appcache/appcache.json`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`

### dig.bdurl.net
- `GET /q?host=analytics.oceanengine.com&f=2&aid+13`

### init.kkmh.com
- `GET /v1/config`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`

### ipv4.kkmh.com
- `GET /v1/get/ip`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`

### ipv6.kkmh.com
- `GET /v1/get/ip`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`

### janapi.jd.com
- `POST /ansdk/v1/initData`

### klink.volceapplog.com
- `POST /service/2/device_register/`
- `POST /service/2/app_alert_check/?aid=374031&tt_info=EjkgIAIDHYvfKcC_MlXpgH_0YU9Bec-DQrPBbqGwRV0VkSMUwCNG6yGqvhwnjCMHKY-10Z4q3olHRJWRIwn1O86EjpBR74uKe41BWXyiSJB2TYJsVDy8CebZB9d1Gs5uVxGEf6pvHngH4R6UyoTC4u6OlM9cbmJCCfD3effTra4bD1iLuwjIQetDGLYipRZXd_NicACov84_VZNVUYhETrhXZDWVP4d2MZIpk6Iep04yWwC100i7Si8ZuFrf6dGJF0mTRGveRMiWpp4gwUHlFlWkr_GXjcUCkUGprOPYUrR2xd_AkbJ3TAsFeLDx2b33NIwSJpuQbl2YFrdvMrW4kzxF9Dy4WoJVH_PRPKLdbXhnG3ZJipYwCVRXXPG-YXPncqhw4VNiK-NPWN2TXUUN9bW3Ugxtq11Lson3X4pbMgRQSIF6cTkTQRP54f_JdPHSJPAI5vCYB2jUyj19pp8saTCDv8kRbeeXNMNpN8cDRrIdqTQ6vE0zEBV4EipGLpW6OMW7MYc6Yd9goW8P01YI3JzoNMGTj8BUXkv_3rPr-C3Yf2NOG2m7cYSTfWVB8CfuL02WFjl4XU4F41fETry2lwC_J8IkayonzDdQGmwDqeUd5LyOBuL5ZBz1QU_PpCtdMxf0ItNXcQ9u8GNpHplpaTwH8woZNGvV_EuEX5ScjZ-vO_0cEPzek6ZeQ6i3YY1XguTYL0VP`

### lf-cdn-tos.bytescm.com
- `GET /obj/static/ad/play-comp/playable-component-sdk/package.ugen.json?aid=5000546&version_code=7.0.1.3&device_platform=iphone`

### mi.gdt.qq.com
- `HEAD /`

### mssdk.volces.com
- `POST /ri/report_otob?lc_id=754698424&platform=iOS&device_platform=ios&sdk_ver=v07.01.02-ml-iOS&sdk_ver_code=117506561&app_ver=8.18.0&version_code=68690&aid=&sdkid=1371&subaid=5060545&iid=&did=&bd_did=&client_type=business&region_type=ml&mode=2`
- `POST /mscc/common_setting_otob?lc_id=754698424&platform=iOS&device_platform=ios&sdk_ver=v07.01.02-ml-iOS&sdk_ver_code=117506561&app_ver=8.18.0&version_code=68690&aid=&sdkid=1371&subaid=5060545&iid=&did=3867935171654563&bd_did=&client_type=business&region_type=ml&mode=2`

### p3-be-pack-sign.pglstatp-toutiao.com
- `GET /ad.union.api/feee16328594f8cf72b4d62580428643~tplv-qgppglrh0x-noop.jpeg?lk3s=93179448&x-expires=1942272000&x-signature=kgYt6BBI6dFKS6yHB%2BcL3e8jy8Q%3D`
- `GET /ad-app-package/cc4a6a4085c477433322cf8dd37b69b0~tplv-qgppglrh0x-cs:100:100:q75.image?lk3s=93179448&x-expires=1942272000&x-signature=o8fqecp445Jb1eyb%2FqbJ8tPD5oo%3D`

### pay.kkmh.com
- `GET /v1/vip/me?non_iap_supported=0`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `POST /v2/kb/recharge_good/iap_good_ids`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `GET /v1/payment/common/app/iap_good_ids?non_iap_supported=0`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `POST /v1/pay/member_good/iap_good_ids`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `GET /v1/vip/nameplate/list_all?non_iap_supported=0`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `GET /v1/pay/user/profile?non_iap_supported=0`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `GET /v1/vip/banner/open_app?non_iap_supported=0`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `GET /v1/vip/skin/detail?non_iap_supported=0&non_iap_supported_device=false&skin_id=-1`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `GET /v1/fox/config/static_url?non_iap_supported=0`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`

### sf3-fe-tos.pglstatp-toutiao.com
- `GET /obj/ad-pattern/tetris/app.b771bd852dab97ce12dc.bundle.js`
- `GET /obj/union-ugeno/ugen_dsl_5_202502071502.json?aid=5000546&version_code=7.0.1.3&device_platform=iphone`

### sf6-fe-tos.pglstatp-toutiao.com
- `GET /obj/ad-pattern/renderer/package.json?aid=5000546&version_code=7.0.1.3&device_platform=iphone`

### social.kkmh.com
- `GET /v1/graph/config`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `GET /v1/graph/homepage/comicVideo/v3/configs?feedType=49`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`
- `POST /v1/graph/unified_feed`
  签名/鉴权 header:
    - `x-device: I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`
    - `package-id: com.kuaikan.comic`

### toblog.ctobsnssdk.com
- `POST /service/2/device_register_only/?app_name=%E5%BF%AB%E7%9C%8B%E6%BC%AB%E7%94%BB&channel=App%20Store&device_platform=iphone&sdk_version=3400&use_apm_sdk=1&app_version=8.18.0&os=iOS&host_appid=5060545&version_code=8.18.0&device_id=850357215571720&os_version=15.7.2&device_model=iPhone9,4&aid=164362`
- `POST /service/2/log_settings/?app_name=%E5%BF%AB%E7%9C%8B%E6%BC%AB%E7%94%BB&channel=App%20Store&device_platform=iphone&sdk_version=3400&use_apm_sdk=1&app_version=8.18.0&os=iOS&host_appid=5060545&version_code=8.18.0&device_id=850357215571720&os_version=15.7.2&device_model=iPhone9,4&aid=164362`
- `POST /service/2/app_log/?app_name=%E5%BF%AB%E7%9C%8B%E6%BC%AB%E7%94%BB&channel=App%20Store&device_platform=iphone&sdk_version=3400&use_apm_sdk=1&app_version=8.18.0&os=iOS&host_appid=5060545&version_code=8.18.0&device_id=850357215571720&os_version=15.7.2&device_model=iPhone9,4&aid=164362`

### toblog.volceapplog.com
- `POST /service/2/app_log/?aid=374031`
- `POST /service/2/log_settings/?device_platform=iphone`

### v5-ex-be-pack.pglstatp-toutiao.com
- `GET /c1273c0c2c90db50bb4b0b5b2490f173/6a54d072/video/tos/cn/tos-cn-v-0000c0069/b9abc0d0d836433b9e09887fb115fd22/toutiao.mp3?a=18316&ch=0&cr=6&dr=0&cd=0%7C0%7C0%7C6&br=125&bt=125&ds=5&ft=Oizv~77JWH6BM.lOhJr0PD1IN&mime_type=audio_mpeg&qs=13&rc=M3BrODM6Zjt5ZTMzNDgzM0BpM3BrODM6Zjt5ZTMzNDgzM0BpbjZqcjRfLnBgLS1kMTBzYSNpbjZqcjRfLnBgLS1kMTBzcw%3D%3D&btag=80000e00010000&dy_q=1783856864&l=021783856864121fdbddc090000041e0000000000000159b2cbd4`

### vod-settings.volcvod.com
- `GET /vod/settings/v1?aid=374031&player_version=2.10.98.102-tob-lls&bundle_id=ce10aab6fc14672d9245e21eb5047399&app_name=Kuaikan&app_channel=App%20Store&app_version=8.18.0&sdk_version=1.10.98.3-premium&device_platform=iPhone&timestamp=1783857994&ttsdk_version=1.33.2.2-premium&device_type=iPhone9,4&volc_license_ids=101411&signature=81d5d33b4c47ac8ee45bc731dc6d43aab68d2fa6&player_unique_id=54707A20A70B4B63B9F70AA447D9CF8A_1783856201603_374031&device_id=FOJCJ2B2S6NJJCQHSKEVTRTY5PWEAGVND5YN6DEQ4FRTD2ZD4J5A01&os_version=15.7&st_version=&settings_version=0.0.6-alpha5`

### xlog.jd.com
- `POST /v1/an`