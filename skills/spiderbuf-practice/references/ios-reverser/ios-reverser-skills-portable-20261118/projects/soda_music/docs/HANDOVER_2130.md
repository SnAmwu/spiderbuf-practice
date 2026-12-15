# 汽水音乐 21.3.0 三头专项交接（round 72，用于继续纯算攻关）

## 目标回顾
纯协议纯算点赞 e2e：判官 = 点赞请求 200 + added_to_liked_playlist=true + media_v2 refetch state.is_collected=true。当前唯一缺口 = **B1 三头生成算法**（x-gorgon 26B/52hex、x-helios 36B/48b64、x-medusa 4B ts+变长加密体/942B b64）。其余链路已闭环（G0/B2'/B3/埋点/业务链模板）。

## 已确定事实（可复用的坐标）
### 调用链与关键观察点
- 三头生成发生在**签名线程**；`http_sign_gen_all` 遥测发射器 = **0x10CD465BC**（参数 http_sign_gen_all/error 等事件名），发射后 **4ms** 内请求 dump 头块出现。
- **请求 dump 头块捕获点 0x10CEC2780**：entry 时 x0 = 完整头块文本（大写头名，HTTP dump 格式），可稳定捕获 trio 真值（用于对拍）。
  - 重要修正：该头块是 **HTTP 请求 dump/日志**（同区域格式串 `%s %s HTTP/1.1\r\n%s\r\n`、`generate headers:%s`），大写头名仅日志展示；**线上真实头为小写**。
- 签名 VM 调用链（帧链实证，np190）：
  `0x10CEC2780 → 0x10CEC3FF0 → 0x10CEC2D10 → wrapper 0x10CDF5288 → VM#1 0x10CD78BA4（签名控制程序）`；VM 内 host-call 回调 = out[0]，`blr x8 @0x10CD7B384`。
- VM#1 签名控制程序：0x11097CA30（5376 words/0x5400B，全量 VM 汇编已产出）；与真机捕获 progHex 逐字节一致；只执行 43 字/86 op；无 hash/hex/base64、无 20/32/36B 缓冲 ⇒ **trio 不在 VM 字节码内**。
- 多会话实测：signer trampoline 0x10CDE7C48 在 122 blob 会话中 **0 调用** ⇒ 多数请求走纯 native 路径。
- 小写安全头注册表：**0x10D3F1514**（35 头名，x-gorgon@+0x2E8、x-khronos@+0x2D0、x-ladon@+0x300、x-tython@+0x318、x-argus@+0x330）；唯一 caller 0x10D3F0EEC（builder）→ apply 0x10D3F185C。
- 每请求 apply 实测（np238）：builder/apply 在请求构建时调用（对象含 POST 等）；apply(x0=config 对象, x1=0x12 索引) 返回堆对象。

### 关键 VA 速查
| 项 | VA |
|---|---|
| gen_all 遥测发射器 | 0x10CD465BC |
| 请求 dump 头块入口 | 0x10CEC2780 |
| VM 签名控制链 | 0x10CEC3FF0 / 0x10CEC2D10 / 0x10CDF5288 / 0x10CD78BA4 |
| VM host-call site | 0x10CD7B384（blr x8） |
| VM 签名程序 | 0x11097CA30 |
| 小写头注册表 + builder/apply | 0x10D3F1514 / 0x10D3F0EEC / 0x10D3F185C |
| 签名 VM thunk（每程序一个） | 0x10CDE5954（程序 0x11097CA30 的 wrapper 调用点） |
| Host 回调 thunk 例 | 0x10CDE7C48（trampoline，多会话 0 调用） |

## 已排除（负面证据）
- VM#1 全部程序/执行 trace/帧（trio 不在其中）；VM#0 native 链 CFF devirt（无 crypto/编码）；
- native 消费方 0x10CEC4618/0x10CDD46A8（字符串/序列化助手）；
- 安全头注册表/builder/apply 层（头名+配置字典，非数值计算）；
- Argus/BDXSecureKit 类族（Lynx/Web 校验，非 trio）；
- 常见 crypto 导出（CC/boringssl SHA/MD5）、SHA1 block 0x10CD46618（trio 会话 0 调用）；
- AES 候选密钥（2276×16B + 873×32B，ECB/CBC 全失败）；trio raw/hex/b64 不在已捕获输入/帧/堆材料。

## 采集数据（回放/对拍用）
- np205/np207/np219：sig 现场（程序/locals/tables/out/heap/depth2）+ blob 真值配对；
- np220：完整 medusa b64（1021/1037B）+ gorgon/helios；
- np232：802 模块清单；np233：isecgm 无 trio 字符串；
- np238：每请求 builder/apply 调用证据。
路径：`projects/soda_music/dynamic/runs/`；脚本：`dyn_probe1xx–239*.js`；devirt 产物：`projects/soda_music/devirt/vm1_2130/`。

## 建议的继续方向（按优先级）
1. **锁定 trio 数值生成点（native）**：以 0x10D3F185C apply 的输出对象为锚，追其消费者（谁把 35 头名槽位写入请求头 map）；轻量 hook（仅参数/返回，不 dump 大内存）在请求窗口内抓 20B/36B 缓冲；注意 watchdog（热 hook 会终止）。
2. **Argus/安全插件类之外**：检查是否还有未解析的 ObjC 类族（按 class name 关键词 sign/token/secure/gorgon/helios/medusa 扫 __objc_classlist）。
3. **medusa 加密体**：定位流式加密函数（4B ts + 变长 payload），检查 key/IV 派生（可能来自 MSSDK native 生成或设备字段）。
4. 若纯算长期不可得：与用户确认混合方案（设备侧签名 + PC 纯协议主链）或业务先行（批准真实请求）。

## 设备与合规
iPhone X / iOS 16.7.15 / App 21.3.0 已登录；Keychain 未动；全程未发送真实点赞/业务请求；判官未运行。
