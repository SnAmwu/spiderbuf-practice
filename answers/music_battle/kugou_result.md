# 站B 酷狗音乐 ⚠️ 2026-12-17（算法层 100% 复刻，SSA 人机验证墙受阻）

## 已打通（三层算法资产全部到手）
1. **infSign 签名算法**（`staticssl.kugou.com/common/js/min/infSign.min.js`，纯 JS 自包含）
   - salt=`NVPh5oo715z5DIWAeQlhMDsWXXQV4hwt`；参数字典序拼 `k=v` → salt 前后包裹 → **标准 MD5**
   - Python 直复刻与官方脚本输出一致；Node 跑官方脚本 `kugou_node/run*.js` 现算现发
   - 默认参数族：`{srcappid:2919, clientver:20000, clienttime:ms, mid:ms, uuid:ms, dfid:'-'}`
2. **设备注册协议端复刻**（`registerDev.v1.min.js` 逆向）
   - `POST userservice.kugou.com/risk/v1/r_register_dev`，signature=md5(appid+值排序拼接+appid)
   - body=base64(完整环境指纹 JSON)，字段 33 个（hasLied*/webgl/canvas/fonts/audioKey/clientDfid 级联）
   - **纯 Python 构造指纹注册成功，拿到真 dfid**（`1tznAl28vARe1DmqbX1Foffz`）
3. **play/songinfo 调用契约**（playbyAudio.js 逆向）
   - 参数：appid=1014/platid=4/encode_album_audio_id 或 hash+album_id+album_audio_id/token/userid
   - 免费老接口 `mobilecdn.kugou.com/api/v3/search/song`（搜索）、`m.kugou.com/app/i/krc.php`（歌词）**实弹可用**

## 受阻点：err_code 30020
- wwwapi.kugou.com 全部播放接口稳定 30020（免费歌/付费歌/新旧 mid/有无 sec 头均一样）
- **有头真 Chrome 原生点播放也 30020** → 不是代码问题，是环境/行为分墙
- CSDN 2022 情报：30020=人机验证（SSA 网关，响应头 `kg-svr-version: add_header_params_t_20261105` 起新增 KG-RC/KG-THash 头族校验）
- 旧 mid 一次 30020 后 SSA-CODE 恒定 → mid 级拉黑，换新 mid 也立即 30020 → 可能 IP 级评分

## 下一步路径（按成本排序）
1. 真浏览器内触发并过掉酷狗人机验证（滑块/点选），摘 cookie 后协议端复用
2. KG-RC/KG-THash 头生成算法逆向（2026-11 新网关参数，社区尚无资料）
3. 移动端 App 通道（salt 体系不同，成本高）

## 判别法沉淀
- 「err_code=30020 + 浏览器原生请求同样报错」= 平台级人机验证墙，不是参数错
- 酷狗设备注册可以纯协议端过（指纹字段全公开可构造），但**注册成功≠播放放行**——SSA 评分是行为级不是单点级
