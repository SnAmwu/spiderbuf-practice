# 汽水音乐 21.3.0 — round 64 状态（安全头注册表深挖 + VM 主机调用假设否定）

## 本轮结论
1. **安全头注册表（0x10D3F1514）** 已完全解析：35 个头名的 std::string 槽位表（0x18 步进），含 x-khronos@+0x2D0、**x-gorgon@+0x2E8**、x-ladon@+0x300、x-tython@+0x318、x-argus@+0x330；唯一 caller **0x10D3F0EEC**（配置对象 builder，≈0x500B）→ 调用 apply **0x10D3F185C**（序列化/字典 set/串追加）构建“头名→配置值”字典，**无任何 SHA/AES/base64 引用** ⇒ 注册表层不含 trio 数值计算。
2. **槽位偏移扫描不可区分**：全 __text 扫 {0x240+0x18k}∪{0x2E8/0x300/0x318/0x330} 命中 6508 函数（大量同布局布尔开关结构巧合）；必须锁定配置对象单例基址后再查。
3. **VM 主机调用假设否定**（np214/np215）：out 回调 0x10CDE7C48、metadata thunk 0x10CD90FA4 在“VM 入口→blob”窗口内 **0 次调用** ⇒ 它们不是 VM 主调用的 host function 分发点；VM#1（0x110B38A30 签名程序）的 host 调用机制仍未定位。
4. 二进制内确有 **AES S-box 5 处 / 逆 S-box 8 处、hex 表 19 处、base64 charset 35 处**（task-130），但尚未定位到 trio 编码调用点。

## 已确定的完整链路（不变）
- TTNet 请求管线 → 安全/配置头注册与配置字典（本文件）→ worker/VM#0 链（0x10CEC2D10→3FF0→2780，CFF 平坦化）+ VM#1 签名程序（0x110B38A30 一类，soda-vm 可回放 ins=2071）→ VM 返回后 native 段改写 q1 缓冲（140B）→ 4ms 内生成含三头的安全头 blob（0x10CEC2780 入参可捕获）。
- 三头结构：gorgon 26B=`84 04`+2B+2B+20B；helios=base64(36B)；medusa=base64(4B LE ts+938B 加密体)。
- 已排除：ObjC/TTHttpRequest setValue 路径、常见 hash 导出、SHA1 block 0x10CD46618（trio 会话 0 调用）、注册表/builder 层、VM out 回调 thunk。

## 下一步（剩余轮次可选）
- A（纯算续）：锁定配置对象单例基址（扫 qword==0x10D3F0EEC 的 8B 指针 + TTNet 初始化链），再以基址扫 [base+0x2E8/0x2F0/0x2F8] 写值点 → 值填充调用链 → hex/base64/AES/SHA 引用。
- B（混合）：设备侧轻量签名（Frida 调签名 VM/管线）+ PC 纯协议主链（可立即 e2e，需用户接受“依赖真机”）。
- C（业务先行）：用 21.1.0 已验证链路 + 设备签名跑点赞链判官（需用户批准发真实点赞请求）。

## 判官与红线
- 未发任何真实点赞请求；判官未运行；设备在线、App 21.3.0 已登录、keychain 未动。
