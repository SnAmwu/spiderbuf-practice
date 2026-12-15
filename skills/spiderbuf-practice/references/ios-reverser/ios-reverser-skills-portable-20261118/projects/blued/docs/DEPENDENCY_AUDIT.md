# 设备身份依赖链完整审计（2026-11-06）

## 当前链路（全部纯协议，不依赖真机）

### 已自包含 ✅

| 层 | 端点 | 数据来源 | 真机依赖 |
|---|---|---|---|
| **数美 V4** | `POST fp-it.fengkongcloud.com/deviceprofile/v4` | 合成设备指纹 JSON | **零** |
| **Blued DNA** | `POST passport.irisgw.cn/passport/device` | 白盒 AES + 合成画像 | **零** |
| **auth** | `POST passport.irisgw.cn/passport/3rd/message/auth` | 白盒 AES (EK1) | **零** |
| **name/binding/reg-pre** | `POST passport.irisgw.cn/passport/*` | 白盒 AES + bcsign | **零** |
| **profile PUT** | `PUT social.irisgw.cn/users/{uid}` | 明文 JSON + 加密 token auth | **零** |

### 设备画像当前状态

**全部是 Android 画像**：
- `DeviceProfile` 字段: `android_id`, `sdk`, `fingerprint`, `ro.build.*`
- V4 inner `a6 = "android"`, UA 是 `Dalvik/2.1.0`
- 机型池: Xiaomi MI 8, Huawei P30 等 Android 设备
- 采集字段: `ro.boot.hardware`, `gsm.sim.state`, `arm64-v8a` ABI

### 不是问题（服务端视角）

1. **V4 指纹发给数美服务器**（fengkongcloud.com），不是发给 Blued
2. **Blued 只拿到 boxid**（数美返回的设备 ID），不看到原始指纹
3. **数美同时处理 Android/iOS 设备**，不关心客户端实际平台
4. **安卓项目在生产环境用这个方案日注册成功**，证明可行

### 如果需要 iOS 画像（可选优化）

需要改动：
- V4 inner: `a6="ios"`, `a2=idfv`, `a16` 改为 iOS build settings
- 设备字段: `brand="Apple"`, `model="iPhone"`, 无 `android_id`
- b17 改 iOS ABI
- UA 改 iOS SDK 格式

**暂不改的理由**：
1. Android 画像已证明能出有效 boxid
2. Blued 服务端不校验 boxid 的平台来源
3. 改成 iOS 画像需要大量额外逆向（iOS Smsdk 的 113 字段格式）

## 数盟/IUNI duId 的角色

| 线路 | duId 用法 | 当前状态 |
|---|---|---|
| **iOS Bangcle 线**（我们之前的） | `dev_dna = duId` 从 IUNI `/i/mdna/report` 获取 | ✅ 已实现 `iuni_client.py` |
| **安卓白盒 AES 线**（现在用的） | 不需要 duId，用 `bld_did_enc` 替代 | ✅ `mint_dna()` 从 `/passport/device` 获取 |

**结论**：切换到白盒 AES 线后，**IUNI/数盟不再是必要依赖**。`bld_did_enc`（Blued 自己的设备注册）替代了 `dev_dna`（数盟 duId）。

## 最终架构

```
纯协议客户端（零真机依赖）
  ├─ 1. 合成 Android 设备画像（device.py → DeviceProfile）
  ├─ 2. POST 数美 V4 → boxid（服务端签发，替代 iOS CFF 里的 64B 盒）
  ├─ 3. POST /passport/device → bld_did_enc（替代 iOS 的 IUNI duId）
  ├─ 4. POST auth identify/verify（白盒 AES EK1/3w 信封）
  ├─ 5. POST /passport/name → 检查昵称（白盒 AES + bcsign）
  ├─ 6. POST /passport/binding → 完成注册（白盒 AES + bcsign）
  ├─ 7. POST /passport/noauth/reg-pre → 提交 profile（白盒 AES）
  └─ 8. PUT /users/{uid} → 最终资料（明文 + 加密 token auth）
```

**数美（shumei）**：✅ 通过 V4 协议获取 boxid，不需要本地生成 64B
**数盟（shuzilm）**：✅ 不再需要，bld_did_enc 替代
**真机**：✅ 零依赖
**中间态**：✅ 零依赖
