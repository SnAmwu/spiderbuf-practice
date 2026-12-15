# iOS 设备代理/信任残留清理（2026-11-13）

> 背景：设备上小红书表现为“没有网络”。系统层实测网络正常；清理的是抓包遗留的代理配置与 Reqable 根证书。
> 本次没有杀小红书进程，App 需人工彻底退出后重开。

## 1. 清理前证据

系统网络正常：

- `en0` = `PROXY_HOST` + IPv6 `240e:...`，`scutil --nwi` Reachable；
- `scutil --proxy`：`HTTPEnable=0`、`HTTPSEnable=0`、`ProxyAutoConfigEnable=0`；
- 设备上 TCP 443 可连 `ssh.github.com`、`as/www/edith.xiaohongshu.com`。

遗留物：

- `/var/protected/trustd/private/TrustStore.sqlite3` 有 1 条用户根证书：
  `CN=Reqable CA (May 3, 2026, 76C18C55), O=Reqable LLC, Shanghai`，
  sha256 `7e8d3e9d95445907af3d3139408afc5bb5f79ebf646bc838f57284aad8ac0be1`；
- `/var/protected/trustd/private/PriorMitmRoots.plist` 记录了上述 hash 和
  `0cbfb4900db5d7d764b5c0a9c1a2b53b804242ecd539324e31cd78ee10f6a5fe`；
- `/var/preferences/SystemConfiguration/preferences.plist` 有两个 NetworkService 的
  `Proxies` 字典残留 `HTTPProxy/HTTPSProxy=127.0.0.1`、`HTTPPort/HTTPSPort=7894`，
  但 `HTTPEnable/HTTPSEnable=0`（未生效）；
- 小红书二进制含反 MITM/代理探测字符串：`Charles/Fiddler/Burp/mitmproxy/OWASP ZAP/Wireshark/BlueCoat/Squid`、
  `[tls-probe] handshake`、`SecTrustEvaluate`、`CFNetworkCopySystemProxySettings`。

## 2. 已执行清理

设备备份目录（原始文件，mobile:mobile）：

```text
/var/mobile/TrustCleanBackup_20261112-083939/
├── TrustStore.sqlite3
├── PriorMitmRoots.plist
└── preferences.plist
```

清理内容：

1. `TrustStore.sqlite3`：`DELETE FROM tsettings`，行数 1 → 0，`integrity_check=ok`。
2. `PriorMitmRoots.plist`：清空为 `[]`（trustd 重启后仍为 `[]`）。
3. `preferences.plist`：递归删除所有 `Proxies` 字典中的
   `HTTPProxy/HTTPPort/HTTPSProxy/HTTPSPort/ProxyAutoConfigURLString`，
   保留 `*Enable=0` 与 `ExceptionsList`。
4. 重启 `trustd`、`configd`（`killall trustd`；`killall -9 configd`）。

权限保持原样：

- `TrustStore.sqlite3` mobile:mobile 644
- `PriorMitmRoots.plist` 282:wheel 600
- `preferences.plist` root:wheel 644

## 3. 清理后验证

- `TrustStore.sqlite3`：0 行；
- `PriorMitmRoots.plist`：`[]`；
- `preferences.plist`：`127.0.0.1` / `7894` / `HTTPProxy` 计数均为 0（等待 6s 后复查仍为 0）；
- `scutil --proxy` 仍为全 0；
- `scutil --nwi` en0 IPv4/IPv6 Reachable；
- 设备 TCP 443 仍可连 `as.xiaohongshu.com`；
- `trustd`、`configd` 均已由 launchd 重启。

本地证据：`artifacts/device_diag/`（`TrustStore.sqlite3`、`PriorMitmRoots.plist`、
`preferences.plist`、`clean/`、`*.after.*`）。

## 4. 仍需人工操作 / 后续

1. **手动彻底退出小红书再打开**（不要用 Frida/spawn）。旧进程可能仍持有旧的证书/网络检测结果。
2. 若重开后仍报网络异常：下一个可疑项是启动安全模式标记
   `kXYLaunchSafeMode_lastViewController=XYAuthAgreementConfirmViewController`
   与 `ios_crash_checker_userDefaults=3`（多次 `forced-by-corea` 崩溃）；
   清理前需备份 App 的 `com.xingin.discover.plist` 并停 App 写入。
3. 若安全模式清理后仍异常：按账号/IP 风控处理（冷却 24–48h 或换网络/账号），
   不再高频发请求。
4. 需要恢复 MITM 抓包时：从设备备份目录取回 `TrustStore.sqlite3` 与
   `PriorMitmRoots.plist`，替换后 `killall trustd`；不要从旧本地副本直接覆盖设备当前文件。

## 5. 安全模式标记清理（2026-11-13 08:46）

清理代理/CA 并重启 App 后，首页仍停在登录引导弹窗、发现页空白。App prefs 显示：

- `kXYLaunchSafeMode_lastViewController = XYAuthFlowKit.AuthGuestWelcomeController`
- `ios_crash_checker_userDefaults = 3`
- `KAppLaunchTimes = 4`

此前多次 `discover-*.ips.forced-by-corea` 来自 Frida hook 被 coreservd 杀掉，符合启动安全模式触发条件。已备份并清理：

```text
/var/mobile/TrustCleanBackup_20261112-083939/app_prefs/
├── com.xingin.discover.plist
└── xy_safe_mode.plist
```

- 删除 `kXYLaunchSafeMode_lastViewController`
- `ios_crash_checker_userDefaults` 设为 `0`
- 保留 `KAppLaunchTimes` / `xy_safe_mode.plist`（后者只有 `kSafeModeDeviceIdKey`）
- `killall -9 cfprefsd` 后由 launchd 重启（pid 75992）

需要人工彻底退出小红书再打开，让 App 重新读 NSUserDefaults。若仍空白，下一步按服务端风险/guest 会话方向取证（捕获启动时的 CFNetwork 错误、检查 guest session/feed 响应），不再重复清信任库。

## 6. 根因定位：不是网络/代理/安全模式，是 guest 登录态（2026-11-13 08:50）

清理并重启后首页仍空白，抓 `tcpdump` + `tidevice syslog` 复现一次“重新加载”：

- 设备侧 TCP/UDP 443 均有流量，QUIC/TLS 建连；CFNetwork 多个任务 `status 200`、`finished successfully`；
- 无 `NSURLError`/TLS alert/大范围 RST；系统网络与 App 网络栈都正常；
- `SafeModeCore/main_report_num=0`、`assist_report_num=0`，**安全模式未激活**（之前清掉的 prefs 标记只是 lastViewController 记录）。

启动 feed 监控 KV（`com.xingin.discover.launch.feed.kv`）解出三段 launch 记录：

| 字段 | 当前 guest（08:29/08:30/08:41） | 旧容器登录态（Nov 7 备份） |
|---|---|---|
| `Current_XYAUUser.guest` | `true` | `false` |
| `bind_phone` | `false` | `true` |
| `login_status` | `1` | `2` |
| `feed_request_result` | `0` | `1` |
| `feed_not_exposed` | `1` | `0` |
| `feed_request_time` / `feed_response_time` | 有（请求确实发出并返回） | 有 |

结论：App 发出的 feed 请求有返回，但 `feed_request_result=0`、`feed_not_exposed=1`；旧登录态样本是 `result=1 / not_exposed=0`。当前容器是 `guest=true`、`bind_phone=false`，即 **数据/Keychain 清空后没有登录**，首页 feed 不向 guest 暴露（登录 banner 也在页面上）。这不是 WiFi/代理/证书/安全模式问题。

下一步：在 App 内点“去登录”，用手机号/微信/Apple 登录一个账号；登录后再看 feed。若要保留 guest，需另行验证 9.54 当前服务端是否允许 guest feed（本机旧样本显示登录态才 `feed_not_exposed=0`）。
