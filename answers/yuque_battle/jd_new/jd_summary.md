# 站13 京东 h5st 二轮循环战果
## 通了什么
- **h5st 5.3 版生成器 100% 复刻成功**（Big-fat-dog/js-spider 考古，持续更新项目）：
  - 架构：`window.ParamsSign`（js_code.js 447KB 算法主体）+ envproxy 环境 + localStorage WQ_dy1_vk 缓存
  - 入口：`h5st = new window.ParamsSign({...})._$sdnmd(u)`，u={appid:functionId,client,clientVersion,t,body:SHA256(params)}
  - 输出四段式：`{时间戳;本地token;appId(f06cc);tk06w...;sign;5.3;精确ms;加密串;...}`
  - 一次跑通零调试（社区资产质量>语雀文档资产：无作者别名陷阱）
## 受阻层（非算法）
- api.m.jd.com/api 403 空 body：h5st 有效但网关校验**eid 设备指纹+JD 侧 cookie**（TLS 指纹 curl_cffi chrome124 也过不了）——同 C14/C15 档案「协议层拒」
- search.jd.com/Search SSR = 2.7KB 挑战页（无 cookie 引导）
## 循环定位
- 算法层 ✅（可复跑，比文档 4.x 新一代）→ 风控层待真浏览器 cookie 引导（下一步：干净 Chrome 实例拿 eid+cookie 后注入协议端）
