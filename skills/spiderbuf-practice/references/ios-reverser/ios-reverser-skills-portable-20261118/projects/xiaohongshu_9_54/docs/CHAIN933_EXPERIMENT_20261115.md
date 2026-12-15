# 9.33.4 四段式归因链 · 9.54 复刻实验（2026-11-15 21:36–21:38 CST）

## 0. 为什么做这一轮

用户后台确认：此前 expo4 的 63 号「直接开详情页 + metrics rt1/2/3」**小眼睛/曝光均 0 增量**。
根因判断：expo4 是 **note-detail 直连浏览**，没有 homefeed 归因、也没有 T2 埋点；它不是 9.33.4 那条成功链。

9.33.4 的成功链（`projects/xiaohongshu_9_33_4/xhsProject_PY/eye_service.py`）是四段式：
```
① GET  rec.<host>/api/sns/v6/homefeed?…&push_note_id=<note>   要求目标进 data[]
② POST edith.<host>/api/sns/v1/note/metrics_report
        report_type=3, trace.source="explore_feed&homefeed_recommend",
        trace.request_id="060b8628-b611-47b9-b402-1b9c16b6a0d6"（固定）
③ POST t2.<host>/api/v2/collect   gzip(帧批) + X-Ext-XHS-TrackerType: 5
```
**不请求详情页**。

> 证据边界：9.33.4 自己的文档 `EYE_CHAIN_9_33_4.md` §22/§302 明确写「代码没有回读公开小眼睛计数，只能证明 homefeed 第一条 + metrics 200 + T2 有响应」。因此本轮是**复刻实验**，判官仍是用户的创作者后台。

## 1. 本轮执行（9.54 / 9540813 profile）

目标笔记 `6af96a3900000000260260dd`（作者 `60c337450000000001004ac6`），每号 1 次，一号一代理。

| 格 | 账号 | reqid | T2 形态 | 结果 |
|---|---|---|---|---|
| 冒烟 | 509 | 固定 | 单帧（目标详情） | all_ok |
| A | 512 / 515 / 516 | 固定 | 单帧（目标详情） | 3/3 all_ok |
| B | 517 / 521 / 522 | 固定 | **多帧**：10 帧印象批 + 目标详情帧 | 3/3 all_ok |

统一实测（每号）：
- homefeed 200，`code=0`，**目标 index=0**
- 归因三件套长度：`note 24 / track 21 / ubt 98 / track_info 172 / author 24`
- metrics rt=3：200 / `code=0` / `success=true`
- T2：单帧 1,596B 或 10 帧 14,723B，均 200 `{"code":0,"msg":"Success"}`

**时间窗（供后台对照）：2026-11-15 21:36:33 → 21:38:10 CST（= 设备 PST 05:36:33 → 05:38:10）**，共 7 个账号各 1 次。

## 2. 产物

| 内容 | 路径 |
|---|---|
| 逐号全量记录（请求头/体 + 响应头/体，不截断） | `artifacts/logs/chain933/<idx>_<ts>.json` |
| 汇总行 | `artifacts/logs/chain933/summary_20261115_21{37,38}*.jsonl` |
| 执行器 | `scripts/lead/expo_chain933.py`（`--reqid fixed|random`、`--t2-mode single|multi`） |

## 3. 下一轮待验证变量（若本窗仍为 0）

1. **request_id**：固定 vs 随机（本轮全固定；9.54 真机是随机）。
2. **T2 批内容**：当前多帧批用的是 chainC 会话的 10 条他人笔记作印象批；更保真的是用**我们这次 homefeed 响应里的 10 条 item** 逐帧填槽。
3. **homefeed 参数**：9.33.4 用 `refresh_type=1` / `last_card_position=4` / `unread_*`；9.54 模板是 `refresh_type=2` / `last_card_position=-1`。
4. **rt=1 曝光**：9.33.4 不发 rt=1；但 9.54 真机一次浏览是 rt1→rt3→rt2。归因是否要求 rt=1 先行，未验证。

---

## 4. 目标短链核对（2026-11-15 21:5x）

用户提供短链 `https://xhslink.cn/o/9UtFR5OkaTC`，实测 302 →
`https://www.xiaohongshu.com/discovery/item/6af96a3900000000260260dd?...&xsec_token=CBuO2IKWmNIGooVgM0csq2p2yaeADz5g5TjcIgnyMKvtc=&xsec_source=app_share&apptime=1794730558`
→ **note_id 与本轮全部实验一致（`6af96a3900000000260260dd`）**，目标无错配。
附带可用材料：分享态 `xsec_token=CBuO2IKW…`（44 字符）、`xsec_source=app_share`、`share_id=00b06e08…`。
