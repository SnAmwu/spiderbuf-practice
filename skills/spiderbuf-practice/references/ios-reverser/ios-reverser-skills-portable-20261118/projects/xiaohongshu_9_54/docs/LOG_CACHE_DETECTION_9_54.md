# 小红书 9.54 日志缓存 / 日志检测面 & “补所有日志”执行记录

> 用户 m13213 指令：「你需要注意一下里面有log缓存检测记得补所有日志」
> 项目：`projects/xiaohongshu_9_54` ｜ App 9.54（9540813）｜ iPhone X iOS 16.7.15（palera1n）
> 时间：2026-11-10 Asia/Shanghai

## 0. 结论先行

1. **「log 缓存检测」确认存在**：App（XHSLog / XYLogCollector / LBLogFileManage + CocoaLumberjack）把日志滚动写入 `Documents/logFileV2/`、`Documents/logTmp/`、`Documents/logFile/`、`Documents/logZip/`，服务端下发 `ios_infra_log_file_count_config`、`ios_infra_log_filter_data`、`ios_infra_log_collect_enable_exp_opt_v2` 等配置控制「日志文件计数 / 过滤 / 采集」策略；日志经 `vesta.xiaohongshu.com/api/infra/log/upload` 等链路上报。即服务端可感知设备本地日志数量与内容面。
2. **历史日志已全部取证**：从首启备份 `container.tar` 提取 45 个 `logFileV2/*.log`（45.0MB，2026-11-07 21:36 → 11-09 04:39）+ 3 个 crash zip + 5 个 `logTmp` 分片，落盘 `artifacts/logs/`（原始 tar 见 `artifacts/logs/xhs954_logs.tar`，66,549,760B）。
3. **日志文件本体是加密/自定义二进制**（1MB 滚动、帧头 `02 00 05 02 00 41 04…`、无 ASCII 遗留、无 zlib/gzip/zstd/lz4/xz magic）→ 属「可采集、待解密」状态；解密所需的 key/算法线索与 `XYLogCollector`/`ios_xhs_log_conf`/`savedLevel` 关联，后续可从 App 二进制 `logFileV2` 写入函数旁定位。
4. **抓包补全**：原 `hooks/xhs954_fullnet.js` 已经全量落盘 Frida 事件（无 tag 过滤）；**缺口是 OS 日志与应用文件日志**。已新增：
   - `hooks/xhs954_logwatch.js`：hook `open/openat/fopen/opendir/stat` + `NSFileManager`（目录枚举/属性/存在性/创建/删除/枚举器），只在路径命中日志目录时 emit `tag=logwatch` 事件；
   - `scripts/dyn/xhs954_capture.py` 新增 `--js-extra`，可与 fullnet 同时加载（`--js-extra hooks/xhs954_logwatch.js`）。
5. crash 报告 `ios_diagnostics crash_list filter=xingin` 当前为 0 条（历史 crash 已包含在上述 `logZip` 的 3 个 crash zip 内，2026-11-09 03:26–03:48，关联 device `A4A86D77-FD4E-42AA-B450-E28616ABF79`）。

## 1. 静态证据：日志系统与检测配置键

二进制 `binary_analysis/discover.954.bin` 串扫描命中（地址为二进制偏移）：

| 类别 | 证据 |
|---|---|
| 日志目录/格式 | `Documents/logFile`(0x15c8bec2)、`Documents/logFileV2`(0x15c8bed4)、`Documents/logTmp/`、`Documents/logZip/`、`zipLogFile`、`filterLogFilesWithStrategy`、`ios_enable_adhoc_log`、`ios_log_lazy_init`、`maxFileCount`、`savedLevel`、`ios_xhs_log_conf` |
| 采集器 | `XYLogCollector`、`com.XYLogCollector.serialQueue`、`iOS_app_log_filter_enable`、`iOS_app_log_filter_launch_safe_mode`、`(uploadLog)report event dispatch into event bus, fileName = %@`、`start upload log: %@, timestamp: %lld`、`log/log-detail?fileId=` |
| 服务端配置键 | `ios_infra_log_file_count_config`(0x15c8cd9d)、`ios_infra_log_filter_data`(0x15beb983，含 `categoryStr/tagStr/largeCount/logTime/contentLogCount`)、`ios_infra_log_collect_enable_exp_opt_v2`、`ios_infra_log_collect_enable_exp_opt`、`ios_infra_log_fiter_max_config`、`ios_infra_log_fiter_max_count`、`ios_infra_log_xhslog_push_enble`、`ios_infra_login_log_disable`、`ios_infra_close_app_state_log`、`maxLogFileCount`(0x15c09b47)、`maxFileCount`、`expireDays` |
| 异常/APM/Sentry | `ios_infra_exception_monitor_*`、`ios_infra_sentry_log`、`ios_infra_sentry_log_report`、`ios_infra_sentry_upload_log`、`ios_infra_sentry_url`、`ios_infra_xysentry_max_*`、`ios_infra_anr_report_type`、`ios_infra_metrickit_{cpu,disk,hang,watchdog,launch}_exception`、`ios_infra_heart_beat` |
| 系统日志相关 | `ssl_key_log_file`、`SSLKEYLOGFILE`、`/var/mobile/Library/Logs/AppleSupport/{.gidfile,general.log}` |
| 第三方日志 | `LBLogFileManage`（云日志/上传/日切/镜像）、`dailyLogFile`、`dailyLogFileMirror`、`LelinkKitLogFileLastIndex` |

### 1.1 上传链路（URL 证据）

- `https://vesta.xiaohongshu.com/api/infra/log/upload`
- `https://vesta.xiaohongshu.com/api/infra/v2/log/ackCommand`
- `https://vesta.xiaohongshu.com/api/infra/v2/log/failed`
- `https://vesta.xiaohongshu.com/api/infra/log/ackCompleted`
- 同族环境：`https://vesta.rnote.com/api/infra/...`、`https://qa.sit.xiaohongshu.com/api/infra/...`
- APM：`https://apm-native.xiaohongshu.com/api/collect`、`https://apm-fe.rnote.com/api/data`
- Sentry relay（DSN，多项目号）：`https://<32hex>@new-sentry-relay.xiaohongshu.com/<num>`
- 日志详情页（人工排查）：`https://vesta.devops.xiaohongshu.com/apm/log/log-detail?fileId=`

## 2. 运行期证据：历史日志实物

- 来源：`/var/jb/tmp/xhs954_firstlaunch_bk_20261109_2057/container.tar`（首启前旧容器备份，1,502,115,840B）。
- 提取方式（设备端，GNU tar 无 `--include`，用 `tar -tf | grep` 生成清单 + `-T` 解出）：
  ```sh
  tar -tf container.tar | grep -E 'Documents/(logFile|logFileV2|logTmp|logZip)/' > /tmp/logs.list
  tar -xf container.tar -T /tmp/logs.list        # 53 个文件 / 64,964KB
  tar -cf /var/jb/tmp/xhs954_logs.tar .          # 拉回主机 vs ios_pull
  ```
- 主机产物：`artifacts/logs/xhs954_logs.tar`（66,549,760B）→ 解包 `artifacts/logs/D8B62F55-…/Documents/…`：
  - `logFileV2/*.log` 45 个，共 45.0MB，覆盖 2026-11-07 21:36:33 → 2026-11-09 04:39:24；
  - `logZip/` 3 个 crash zip（4.3–4.9MB/个，2026-11-09 03:26/03:36/03:48）；
  - `logTmp/` 5 个滚动分片；`logFile/` 0 个（V2 已替代）。
- 格式探针（首个文件前 200KB）：头 `02 00 05 02 00 41 04 BF 13 77…`；整体高熵；无 `78 9c`/`1f 8b`/`28 b5 2f fd`/`04 22 4d 18`/`fd 37 7a 58 5a` magic；仅 1 段 12+ 可打印 ASCII → **加密/私有编码的日志帧**，每条记录疑似 TLV（`02 00` len、`05` type…）。

## 3. 检测面判读（结合风控）

- 服务端可通过配置 `ios_infra_log_file_count_config` 指定日志文件数量阈值/策略，客户端按配置统计目录并触发过滤、采集与上报（`ios_infra_log_filter_data` 中 `largeCount/logTime/contentLogCount` 即为过滤维度）。
- 推论（待服务器侧证据，未定级）：**设备本地日志的数量/时间戳/文件内容可被服务端用于识别「恢复备份」「容器迁移」「非自然首次安装」等状态**——这与我们反复「清容器 / 清 keychain / 恢复备份」的实验直接相关；后续每次擦除应保留「擦除前日志快照 + 擦除后目录计数」证据对。
- 日志上传请求走 www/vesta 域，Frida 抓包（CRN hook）可覆盖；但上传体若 gzip/加密需另解。

## 4. 已做的补全动作

1. `hooks/xhs954_logwatch.js`：日志目录/文件操作观察器（C + NSFileManager 双路径），emit `tag=logwatch`；与 fullnet 无冲突。
2. `scripts/dyn/xhs954_capture.py` 支持 `--js-extra`（逗号分隔多脚本），例如：
   ```powershell
   .\.venv\Scripts\python.exe projects/xiaohongshu_9_54/scripts/dyn/xhs954_capture.py `
     --mode attach --pid <PID> --hold 120 --js-extra projects/xiaohongshu_9_54/hooks/xhs954_logwatch.js
   ```
3. 历史全部日志+crash 日志落盘 `artifacts/logs/`；后续每窗口结束应再用 SSH 打包含 `Documents/logFile*` 的增量日志（命令同上，改为当前容器路径）。

## 5. 待办

- [ ] 解密 `logFileV2` 帧格式（定位写入函数：字符串 `ios_xhs_log_conf`/`savedLevel` 交叉 xref；可能白盒/AES）。
- [ ] 抓一次 `vesta/api/infra/log/upload` 的完整请求（含 body）验证日志上传体加密方式。
- [ ] 把 `ios_infra_log_file_count_config` 实际下发的值抓下来（config 响应体——目前 fullcap 里未含该 key，需要 config 响应全量解码）。
- [ ] 每次擦除实验保留「日志目录计数前后对照」证据。
