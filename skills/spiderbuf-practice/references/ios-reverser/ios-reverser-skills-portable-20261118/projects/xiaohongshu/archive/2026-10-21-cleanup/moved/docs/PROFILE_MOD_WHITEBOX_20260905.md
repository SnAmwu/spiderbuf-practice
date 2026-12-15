
## ★关键白盒结论 (2026-09-05 凌晨)
1. predit body(真机): {"user_id":"<24hex>","clear_temp_user_info":true,"new_page_exp":"1"}
2. pre_save/user/info: XYAPIEdithRouter 泛型 dict 透传, body 字段=上层直接传(nickname/gender/birthday/image)
3. xy-common-params 真机全字段: SUE,active_ctry,app_id,auto_trans,build(9452801),channel,data_ctry,deviceId,device_level(-1),device_model(phone),did(32hex),dlang,fid,gid(56hex),holder_ctry,id_token(VjEA...),identifier_flag,is_mac,lang(zh-Hans),launch_id,mlanguage,nqe_score,overseas_channel,platform,project_id,sid,t,teenager,tz,uis,version(9.45.2)
4. 纯算已同步: SDK_VER=2.2.37, BUILD=9452801, version=9.45.2, active_ctry=CN, UA 9452801
5. -103 实验矩阵: 无sid=200(-100) / 游客sid=460 / login sid=-103 / 换真机mini头仍-103 / 预热无效
6. 结论: -103 = 服务器要求「会话绑定的设备与当前请求设备一致」, 我们新设备 login 时 XHS 记录了新设备指纹,
   但 user_token 对应账号的历史设备信任不迁移 → 敏感写接口(资料修改)拒绝. 纯算层面已无参数缺失.
7. 突破方向: ①真机上用 XYPHHomeTabbarController 选中「我」tab 的 UI 自动化(XYTab 无法 a11y 激活, 需
   touchesBegan 模拟或 RAC 命令) ②或 register 时 nation=US 的全新账号(无历史设备绑定) 试点 pre_save


## ★★★ 突破: user/info 的 body 是 KV 列表结构 (2026-09-05)
- 游客号(未绑手机)测试: body=[{"key":"nickname","value":"xxx"},...] → 200 + **-9128「请先绑定手机或实名认证后再修改」**
- -9128 是业务规则(未实名不能改资料), 不是协议错误! → **KV 列表结构正确, 接口已通**
- 之前 -103/400 的原因: body 用 {nickname:...} dict 格式被网关判为违规/参数缺失
- 终验脚本已备: scripts/profile_kv_final.py (bootstrap→mint→activate采纳→check→login→re-mint→predit→pre_save(KV)→user/info(KV)→回读)
- 待办: 等用户提供 19173105770 新验证码 → 跑 profile_kv_final.py 完成登录态终验
- 头像链(已白盒): GET permit(bid=23,scene=avatar) → POST ros-upload?uploads → PUT part1/2 → POST complete → predit → pre_save → user/info(KV: key=image,value=CDN地址)
- 昵称审核: 改昵称后进审核期; 性别/生日无审核 → 批量场景优先 gender/birthday, 昵称一次到位


## ★-14008 日限额错误码 (2026-09-05 晚)
- vfc 对同号码当日短信条数超限 → -14008「已超过今天发送短信条数限制」(HTTP 200, success=false)
- 19173105770 今日配额已打满(大量实验), 明日重置后可用
- 终验流程已全部就绪: profile_kv_final.py (KV body 结构, -9128 已证明接口通, 只差登录态验证)
- 明日流程: vfc_fullboot.py 发码 → 用户回码 → profile_kv_final.py 19173105770 86 <code> 昵称 → 预期 code=0 → 回读验证
