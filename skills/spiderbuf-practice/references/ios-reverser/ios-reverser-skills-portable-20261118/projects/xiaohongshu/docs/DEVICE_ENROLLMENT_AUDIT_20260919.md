# 设备注册谱系审计 — warmup v3 全面修复 (2026-09-19)

依据 `.claude/skills/ios-protocol-signature` 谱系要求，以 `capture/full_trace_v4.jsonl`
(09-18 真机冷启动→vfc 金样本) 为基准对本仓注册链做全量对拍与修复。

## 一、基线事实（金样本形态）

- 真机是**已注册设备正常冷启动**（无 register 链），启动调用为 **1.2s 并发脉冲**，homefeed 最先。
- `slot_worker.do_boot` 设计（先注册后模拟启动）与此自洽：注册链由 `XHSDevice.bootstrap()`
  8 步完成，随后 warmup 模拟"正常启动+使用"。

## 二、本次修复内容

### warmup_v2 → warmup_v3（`scripts/warmup_v2.py` 内 `warmup_v3()`）
1. **补 20 个缺失端点**（v2 只覆盖 22，金样本启动族 ~42）：
   racing×3 / launch×2 / cny2026 / query_badge_exp / upload_permit(取3代表真机30+) /
   feresource / empty_push / cold_start_config / media_strategy / navigator /
   beautys_group+abgroup / text2img / capa_configlist / image_template /
   verify_resources / signoff_flow / reach_msg
2. **时序对齐**：真机为 0.05-0.15s 间隔并发脉冲（A: 0-1.4s 主脉冲 / B: 2.5-4.5s / C: 4.9-6s），
   v2 的 5 阶段大停顿已废弃；homefeed 从"阶段4末尾"提前到"第一枪"（真机形态）。
3. **参数值级对齐**：racing flags / capa config 列表 / navigator common_params /
   upload_permit(bid=22&scene=xhslog) / media_strategy(caller=redplayer_ios+当日日期) 等全部取金样本原值。

### slot_worker 已切换 warmup_v3；实测（7892 出口）boot→39s 完成，新增端点 24 个 200/0。

## 三、端点状态谱系（诚实分层, 2026-09-19 00:14 实测）

| 层 | 端点 | 状态 | 定性 |
|---|---|---|---|
| 注册链 | cfg/register/profile/mint/activate/prb/edith_config/authority/cold_start | 200/0 | ✓ 健康 |
| 启动无会话族 | racing×3, launch×2, me/authority×2, flag_exp, celestial, ads_engage, update_device, uginfo, reobpage, badge_clear, check_update, feresource, navigator, hf_categories, beautys_group, abgroup, capa, image_tpl, verify_res, emoji, config v1/v2, device_params | 200/0 | ✓ v3新增大多在此层 |
| 会话门族(-100) | homefeed(-100,见四), note_preload, cny2026, getflowlist, redconfig×2, im×3, reddot, update_badge×2, badge_exp, upload_permit×3, teenager, media_strategy, smiles×2, text2img, signoff_flow, reach_msg | 460或200带-100 | **登录会话门**：金样本为登录态设备，游客身份预期被拒；check_code+login 后应打开（待验证） |
| body未知族 | ads_record(400), empty_push(400,-1), login_validate(400,-1) | 400 | 金样本未捕 body，按 `{}` 发被拒；无伤害，留 body-unknown |

## 四、homefeed -100 现象定性（重要，非代码回归）

- 22:01-23:35 同代码同链路 homefeed=200/0（多轮实测）；
- 00:14 起三种出口（直连/思雨天/7892）**全部** 200/-100 items=0；
- 注册链同时仍全受理（gid/sid 照发），racing/launch 照常 200/0；
- 结论：**指纹族被切严格档**（当晚 ~6 设备注册 + ~20 次派发的累积）。
  不是请求构造问题。恢复手段：时间冷却/换指纹族素材/降低注册频率。
  判官注意：homefeed code=0 作判官前先确认当前档位。

## 五、已知边界（不修，有据）

- DVF x105/x107 清挑战 OPEN（材料齐，按 skill 禁止空打）；
- vas/x110/x111 金样本零命中，保持关闭；
- 460 家族在登录后是否转 200：**未测**（等下一次真实 SMS 闭环时顺带验证）；
- 金样本无响应侧捕获（请求侧对拍≠响应对齐），响应语义以我们实测分层为准。

## 六、文件锚点

- `scripts/warmup_v2.py` — warmup_v3()（金样本全序）
- `webapp/slot_worker.py` — do_boot 已切 v3
- `capture/full_trace_v4.jsonl` — 基准
- `scripts/secure_gen.py` — secure v3（vfc/check_code，字节级==真机blob）
