# 材料提取（device/extract_materials.py）

## 用法

```bash
python device/extract_materials.py --out device/materials.json
```

成功输出示例：

```
device=... pid=1234
材料已写入: .../device/materials.json
  frame=182B counter=1234 r3tail=01d01718 kh=1792400788 (age=0s)
```

## materials.json 字段

| 字段 | 含义 |
|---|---|
| `lane_b.frame_template` | 182B（L7）/180B（L9）frame 模板 hex |
| `lane_b.counter` | frame f15 计数器；每签一次 +2（`sign_headers.py` 会自动回写） |
| `lane_b.r3tail` | payload 尾部 4B（本项目样本为 `01d01718`） |
| `lane_b.kh` | frame f12//2 = **采集 Unix 秒**；签名 header 的 X-Khronos 必须等于它 |
| `extracted_at` | 提取时间（人读） |

## 有效期与刷新策略（重要）

- 材料的 kh 是"采集那一秒"，服务端有**时间窗**校验：跨会话/跨 App 重启/换设备/隔一段时间后材料会失效；
- 本项目实测：同一材料在采集后 **25 秒** 内第二次签名仍被接受；**跨天必然失效**；
- 保守做法：**每次运行/每个新会话前重新 extract 一次**（一次约 1–2 秒），不要长期缓存 materials.json；
- `sign_headers.py` 会打印 age（秒），>300s 会提示重新提取。

## 常见提取失败

| 现象 | 处理 |
|---|---|
| `未找到运行中的 TikTok 进程` | 启动 App；用 `frida-ps -U` 确认 |
| `oracle block 未就绪` | App 还没完成初始化/版本不匹配（需 43.8.0/438034）；等界面出现后重试 |
| `lane-B 材料反推失败` | App 当前签出的不是 lane-B 族：重启 App/等待后再试；或改天换会话 |
| attach 超时 | 检查 relay/USB 连接；App 后台挂起时先切前台再 attach |
