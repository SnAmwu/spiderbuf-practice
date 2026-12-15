# 数美 SDK（iOS）白盒拆解 — 交付状态文档

> R1-R13 实证轮次汇总。每条结论有实验锚点（详见 `SM_WHITEBOX_LOG.md` 对应轮次）。
> 未闭合项显式列出，无伪装。

## 一、已纯算闭合（f(入参)→密文）

| 组件 | 算法 | 验证 | 实现 |
|---|---|---|---|
| v4 `data` | `base64(AES-256-CBC(key=MD5(key16).hexdigest 的 ASCII 32B, IV="0102030405060708" ASCII, raw-deflate(inner, L9, wbits=-15)))` | **与真机密文逐字节一致**（R1 首验 + R2 二轮独立复验） | `shumei_ios_pure._aes256_cbc/_deflate_raw` |
| v4 `ep` | `RSA-PKCS1v15(iOS公钥, key16=16 小写字母)` | 公钥运行时导出（140B DER）；算法标识 `algid:encrypt:RSA:PKCS1` 实测 | 同上 |
| v4 `tn` | `RSA-PKCS1v15(iOS公钥, 32 位 MD5 hex)` | 同上 | 同上 |
| cloudconf 全体 | `{organization, data:{bb(64B), pri=RSA(32 小写字母), sid, sdkver:3.13.1, os:ios, enc:1, md5:""}}` | 实发 1100（多次） | `sm_cloudconf.py` / `r4_bb_verdict.py` |
| inner 生成 | 98 字段：15 动态全破译 + 66 静态继承 + CONST/TIME/RANDOM | 双样本交叉（R1/R2 冷启动） | `shumei_ios_pure.mutate_inner` |

## 二、已破译字段（编码层）

统一编码规律：**`~x`（按位取反）+ hex**（a54/a82/a125 均适用）。

| 字段 | 语义 | 动态性 | 纯算策略 |
|---|---|---|---|
| a54 | **进程 environ 的 JSON**（11 键）；动态 4 字节 = XPC_SERVICE_NAME 实例号 | 实例号每次变 | 设备 container_uuid 构造 + 随机实例号 |
| a58 | **= cloudconf 的 bb**（跨接口同源） | 每次变 | 与 bb 同源生成 |
| a66 | **已注入 dylib 清单**（越狱/frida 指纹） | 随注入集 | **空串**（纯算设备无注入） |
| a125 | **/usr/lib 符号链接目标**（Dopamine 越狱路径） | 设备级 | 净化为 `/usr/lib` |
| a90 | ARM64 指令/代码签名特征值 | 跨次不变 | 继承 |
| a101 | OTA 挂载点（preboot UUID） | 设备级 | 继承/派生 |
| a112 | 网络/IO 累计计数器（t1,t2） | 递增 | base+增量 |
| a82 | 运营商区数值组（us,310,240） | 跨次不变 | 继承（量纲 UNKNOWN，非阻塞） |

## 三、v4 1902 排除矩阵（全部实测）

公钥 / padding(PKCS1+OAEP×4) / 时间戳新鲜度 / **inner 内容（真机原样重发）** /
http-https / 4 host / appId 类型与取值 / tn 5 口径 / 缺字段 / cloudconf 前置同会话 /
**a58==bb 同源绑定** / 请求头形态（无UA/仅CT/Conn-Close）/ 请求间隔<1s。

**当前阻断**：org 级限流（02:15 触发，持续 >3h，安卓基线一并 1902）——
所有线上结论在基线恢复前不可判定。R4/R5 部分排除结论已相应降级。

## 四、执行链（已就绪，待基线恢复）

```
python -I e2e.py prepare <号> --ios --boxid-ios
  → iOS dna（/passport/device, rH）+ iOS 数美纯算 boxid + iOS dev_id
python -I e2e.py finish <号> <码>
  → 8 步注册链
python -I account_status.py <json> --login <码>
  → 唯一有效存活判据（4036501=锁定）
```

## 五、回归门（防退化，每次改动必跑）

```
selfcheck.py       13/13（含 shumei_ios_pure 自检）
audit_delivery.py  11/11（含字段纯算覆盖 + 越狱指纹净化强制检查）
align_audit.py     12 PASS / 0 DIFF（与真机抓包逐项对齐）
```

## 六、未闭合（显式）

| # | 项 | 阻断原因 |
|---|---|---|
| 1 | **v4 1100 基线**（iOS 通道） | org 级限流（>3h 未恢复） |
| 2 | 服务端字段校验面 | 依赖 #1 |
| 3 | a82 精确量纲 | 无交叉证据（上下文已定） |
| 4 | 账号可用性（4036501 锁定） | 独立主线；判据已立（login verify） |
| 5 | encode=10 与 encode=2 的服务端语义差异 | 单变量已定位断点（encode=10+compress=1→1902），待基线复核 |
