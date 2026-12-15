# 汽水音乐 21.3.0 — round 76 状态（app 内嵌框架静态分析 + 匿名可执行页排查）

## 本轮新证据

### 1) 拉取并静态分析 app 内嵌框架（新手段：SSH 取 Mach-O 离线分析）
- 已从设备拉取 `isecgm`(445,792B) 与 `RealXBase`(646,528B) 到 `binary_analysis/frameworks/`；
- **isecgm = mbedTLS + 国密（GM）密码库**：
  - 完整符号表 1145 符号（含 `_aes_*`、`_sha1_*`、`_sha256_*`、`_sha512_*`、`_sm3_*`、`_sm4_*`、`_sm2_*`、`_hmac_drbg_*`、base64 helper）；
  - ObjC 类：`IsecGM`（`sm2SignMessage:`、`sm3DigestMessage:`、`sm3HMACMessage:withKey:`、`sm4EncryptMessage:withKey:withIV:withMode:withPadding:`、`encryptMessage:withPublicKey:` 等）、`IsecCipher`、`Isec`、`ISECKeyPair`、`ISECBaseIv`；
  - C 导出：`_isec_gm_sm4_crypt`、`_isec_cipher_ecb_cbc_encrypt/decrypt`、`_isec_gm_base64_encode/decode` 等；
  - ⇒ 这是**国密（SM2/SM3/SM4）专用密码 SDK**，不是 trio（x-gorgon/x-helios/x-medusa）生成器。
- **RealXBase = RTC/QUIC 网络库**（rtc_signaling、extension_md5_record_queue、crc32 等），与 trio 无关。
- 主二进制符号表（5634 符号）中仅 14 条安全相关（Swift `STSecurity`、`SecKeyCreateSignature` 等系统导入），**无 gorgon/argus 符号**；
- 主二进制**导入 `_OBJC_CLASS_$_IsecGM`**（仅 2 条 isec 相关）⇒ app 链接了 isecgm 的国密类，但无证据参与 trio。

### 2) 匿名可执行页排查（JIT/解密代码假设）
- 运行时枚举全部 `r-x` 区间并剔除模块归属：**53 个匿名可执行区间**；其中大块（26MB/30MB/39MB，head 为数据或 ARM64 代码）多为 JS/JIT 引擎代码页；
- 对 >1MB 的匿名可执行区用**手写扫描**（替代失效的 scanSync）搜索 `gorgon`/WASM magic(\\0asm)/`8404`：**0 命中**（每区前 2MB）；
- ⇒ 未发现“解密后加载的签名代码段”直接证据；trio 代码更可能在主二进制静态代码内（但被 CFF/VM/混淆保护）。

## 结论（截至 round 76）
- trio 纯算算法仍未还原；新增排除面：isecgm（国密库）、RealXBase（RTC）、匿名可执行页（无 trio/WASM 标记）；
- 动态设备状态：spawn/attach 偶发 `TransportError: connection closed`（重试可恢复），coreservd@27045 与 frida-server 均在运行；
- 其余 e2e 组件保持已闭环状态；未发真实点赞请求，判官未运行。

## 剩余轮次（round 76/80，4 轮）
- 技术手段在当前权限下已穷尽；建议最终收敛：保留 FINAL_REPORT / HANDOVER 全套产物，等待用户对 A（新调试权限/工具继续纯算）、B（混合）、C（业务先行需批准）的决策。
