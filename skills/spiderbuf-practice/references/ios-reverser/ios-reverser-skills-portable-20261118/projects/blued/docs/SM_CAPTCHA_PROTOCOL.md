# 数美验证码 fverify 协议完整还原（滑块/点选通用）

> 2026-11-05。来源：反向 `captcha-sdk.deobf.js` @163850..165900 + Cloak 真实流量
> （`E:/cr/cloak_ishumei_logs/{hook,net}.log`）解密对拍 5/5 验证。
> 注意：Blued 主线不使用验证码，本文件是独立成果（其它产品可直接复用）。

## 1. 加密原语

```
getEncryptContent(key, plaintext) = base64( DES-ECB-ZeroPad(key, plaintext) )
```
- ZeroPadding：补 `0x00` 到 8 的倍数，恰好 8 倍数则不补
- key = 8 字符 ASCII
- 自检：`enc('ed4576ba','hello') == 'UgnWaap2sqQ='`、`enc('b06aad3b','hello') == '0CE4GCORlls='`

## 2. 参数谱系（反混淆变量 → 参数）

| 参数 | 明文来源（JS 变量） | key | 实测明文 |
|---|---|---|---|
| `ox` | `_data.mouseData` | `b06aad3b` | 轨迹 JSON `[[x,y,t],...]` |
| `sp` | `_data.selectData` | `735c85df` | 点选类与 ox 相同；**滑块不发 sp** |
| `gt` | `endTime - startTime` | `ed4576ba` | 耗时毫秒字符串，如 `"2159"`、`"833"` |
| `or` | `mouseEndX / trueWidth` | `f0e5bc10` | 浮点比率，如 `0.26666666666666666`；**仅滑块** |
| `sn` | `_data.trueWidth` | `cfa425d6` | 实测 `"300"` |
| `xb` | `_data.trueHeight` | `04a24a06` | 实测 `"150"` |
| `eg` | `_data.console` | `3f6a0c6f` | 实测 `"1"` |
| `gr` `fq` `fr` `lo` `te` `xz` | smcp 设备指纹 | 未还原 | 跨会话固定，硬补复用 |

对应 JS（`captcha-sdk.deobf.js`）：
```js
_0x44e6ca = _data.mouseData;   _0x5cde8f = _data.selectData;
_0x5c44ae = _data.endTime;     _0x2fc036 = _data.startTime;
_0x5951dc = _data.mouseEndX;   _0x15a2c4 = _data.trueWidth;
_0x1e1f59 = _data.trueHeight;  _0x1d55aa = _data.blockWidth;
// 滑块分支（含 blockWidth）
or = GEC(_0x5951dc/(_0x15a2c4-_0x1d55aa), 'f0e5bc10')
// 另一滑块/点选分支
or = GEC(IXfjZ(_0x5951dc,_0x15a2c4), 'f0e5bc10')
gt = GEC(_0x5c44ae-_0x2fc036, 'ed4576ba')
```

## 3. 端口与参数集

```
conf      GET /ca/v1/conf      ?organization&appId&model&lang&channel&rversion&sdkver&captchaUuid&callback
register  GET /ca/v1/register  ?...&data={}&callback        → bg/fg/k/l/rid/order/bg_width/bg_height
fverify   GET /ca/v2/fverify   ?ox&or&gt&sn&xb&...&rid&captchaUuid&organization&protocol&sdkver&rversion&act.os&ostype&callback
```
- **fverify 是 v2，不是 v1**
- `protocol=207`、`sdkver=1.1.3`、`rversion=1.0.4`、`ostype=web`、`act.os=web_pc`
- 一次 fverify 共 **21 个参数**（9 固定指纹 + 12 会话/答案）

## 4. 真实样本反解（5/5 一致）

用 `f0e5bc10` 解 `or`、`b06aad3b` 解 `ox`、`ed4576ba` 解 `gt`：

| rid | gt | or | ox 终点 x | 终点/or |
|---|---|---|---|---|
| ...140239 | 2159 | 0.26666666666666666 | 80 | **300.000000** |
| ...140414 | 885 | 0.47333333333333333 | 142 | **300.000000** |
| ...140417 | 833 | 0.43333333333333335 | 127 | 293.08（取整误差） |
| ...142357 | 577 | 0.5333333333333333 | 160 | **300.000000** |
| ...142359 | 1042 | 0.6566666666666666 | 197 | **300.000000** |

**结论：`or = 终点 x / trueWidth(=300)`，且 ox 轨迹本身就是 CSS 像素（0..300）。**
滑块 `ox` 形态：`[[0,-21,0],[87,-13,100],[92,-14,201],...]`，t 为相对毫秒；
允许多次过冲回弹（样本 140239 先到 120 再退回 80）。

点选类：`ox`/`sp` 明文相同，`[[0.211,0.324,1786168971577],...]`——**归一化 0~1 + 13 位绝对 ms**。

## 5. 工具

| 脚本 | 用途 |
|---|---|
| `scripts/sm_captcha_v2.py` | 按成品协议形态的 fverify 客户端（v1 错误形态） |
| `scripts/sm_captcha_v3.py` | 修正版：v2 端点 + 9 指纹 + `or` 参数 + 人化轨迹 |
| `scripts/sm_oracle_from_logs.py` | 从 Cloak 日志提取并解密真实 fverify 参数 |
| `scripts/sm_or_denominator.py` | 反推 `or` 分母（5/5 = 300） |
| `scripts/sm_gap_eval.py` | 离线判官：真实 (bg, fg, 标准答案) 三元组 |
| `scripts/sm_gap_*.py` | 缺口定位评分实验（白度/平坦度/边缘/IoU，均未达可用精度） |

## 6. 未闭合（仅缺口定位，与协议无关）

协议层全部闭合；唯一未解是**从图片像素求缺口 x 的纯 CV 算法**：

- 真实缺口 = 拼图块同形的**半透明白覆层**，但覆层保留了场景纹理，
  所以"白度阈值 / 低纹理 / 边缘相关"三类指标都失败（离线 1/3、平均偏差 16~130px）
- 参考项目的 `mmcaptcha.slider_gap` 走**视觉大模型**（doubao），不是 CV 算法
- 因此工程上应采用视觉模型出 x，再喂 `or = x/(bg_width/2) / trueWidth`

**注意**：这条与 Blued 主线无关（见 `SM_SCOPE_CORRECTION.md`），不要在此继续投入。
