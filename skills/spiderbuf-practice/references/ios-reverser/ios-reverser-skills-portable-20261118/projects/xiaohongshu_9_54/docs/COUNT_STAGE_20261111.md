# 计数实验阶段记录（2026-11-11 13:15）

## 已确认
- 判官：匿名 www page interactInfo.likedCount（60/180s 仅早期信号，聚合延迟 10min–2h，最终以 30–60min 后读数为准）；organic 基线在 fresh 帖上 ≈0/57min。
- 645（10:20 前后）：own-feed 帖 6af3ca99 走 preload→metrics(200/data.success)→sleep8→like，page 1→2 计入；P1b（05:42）同配方 0→1 永久。
- 真机 like 同帖即时计入（630→631）。
- M=0（656，无 metrics）→ 0/80min 不计；老号 is_spam=true M=1（122682）→ 0/59min 不计。
- 指定帖 6ae9d53c：696→700 共有 +4，但 organic 无法完全排除（6af3dcba 出现两次 organic 增长）。
- 传输层/头/计数器/会话激活/版本变体/设备变体 全部排除（27/27 头、33/33 xycp、h2 已测）。

## 待判（进行中）
- 645 账号对指定帖强制 like 是否计入（账号级 vs feed来源级判据）。
- feed 真实下发路径（follow 作者 → 等目标帖进 feed → 用 feed item xsec 走 M→like）。
- 真机 App 逐号登录打底（方案 A，需用户批准）。

## 阻塞
- 纯协议账号池：idx 700+ 多为未注册号（login -14018，rc=4）；已注册旧号基本全部 is_spam 被标记。
- 关注仍 -9113/is_spam 影子。
