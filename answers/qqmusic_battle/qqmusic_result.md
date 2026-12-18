# QQ音乐 双向加密 实弹通关（2026-12-18，站7 ⚠️→✅）

## 最终打通路径：CDP 协处理器（页面劫持）而非算法复刻

### 为什么不走算法复刻
- 现网算法宿主 = **TME WebSec SDK**：vendor.chunk 从 `window.__TmeWebSec_sign`（签名）/`__TmeWebSec_seccgi`（加解密）取函数后**立即 delete**，全局零残留——比旧文档「window._P 闭包化」更彻底
- 请求拦截器链（vendor 美化源 1474-1560/1620-1690 行）：`ie.getSecuritySign(data)` → `re.encrypt(data)` → URL 换 musics.fcg + `encoding=ag-1&sign=zzc...`；响应侧 `JSON.parse(re.decrypt(s.response))`
- 纯算法复刻 = 逆向整个 TME WebSec SDK（VM 级），成本超阈

### 实战四步（全部 CDP mainWorld）
1. **登录态**：用户扫码（uin=3037404061，qqmusic_key/qm_keyst cookie）
2. **搜索捕获**：mainWorld hook `JSON.parse`（解密出口）+ XHR send（密文入口）→ 搜索"林俊杰"软导航不清 hook，**3 密文请求 + 3 明文响应**全捕获，song.list 提取成功；再搜"邓紫棋"验证可重复
3. **hook 失败根因**（两次教训）：①eval 上下文默认 isolated world，prototype 独立副本必须 `mainWorld=true`；②页面硬导航（播放跳 /player）重置 hook，须在新页 domcontentloaded 后重装
4. **播放直链**：player 页切歌触发 vkey 请求 → **Performance API**（`performance.getEntriesByType('resource')`）直接读出完整 CDN 直链（不受 hook 重置影响）→ 协议端下载 `ws6.stream.qqmusic.qq.com/...mp3?guid&vkey&uin` → 200 实弹

### 普通账号权限矩阵（与酷狗同构）
| 歌 | 结果 |
|---|---|
| 手写的从前-周杰伦 (VIP) | ⚠️ 60s 试听片段（938KB@128kbps，完整版应 297s） |
| 搜索/列表/歌词 | ✅ 全量明文 |

VIP 歌完整版需真 VIP 账号——权益墙与酷狗同构，服务端按 userid 决定下发哪个 vkey 文件。

## 判别法沉淀
1. **CDP 协处理器四件套**：mainWorld hook JSON.parse（明文出口）+ XHR.send（密文入口）+ UI 触发（软导航保 hook）+ Performance API（直链出口，免疫 hook 重置）
2. isolated world vs mainWorld：CDP evaluate 默认隔离世界，hook 页面 prototype 必须 mainWorld
3. 「SDK 取完即删」（TME WebSec 模式）比「window._P 闭包化」更彻底——纯算法路彻底死，页面劫持是唯一短路径
4. 硬导航（播放跳 player）必重置 hook——装 hook 要在目标页 domcontentloaded 之后、触发动作之前
