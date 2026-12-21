# yt-dlp 蒸馏手册（yt-dlp/yt-dlp → 爬虫 skill）

> 蒸馏日期：2026-12-21。来源：yt-dlp master README（2515 行）+ CONTRIBUTING.md（830 行）+ wiki/EJS + supportedsites.md。
> 定位：视频/音频站采集与逆向的**基础设施层**认知——什么时候直接用 yt-dlp 碾压、什么时候读它的 extractor 源码当逆向情报、什么时候自己写 extractor/plugin。
> 原始文档存档：`E:\YMBCC\_work\ytdlp_distill\`（README.md / CONTRIBUTING.md / EJS.md / supportedsites.md）。

## 一、定位与选型（对爬虫工作的意义）

1. **数千站 extractor 开源情报库**：yt-dlp 的 `yt_dlp/extractor/<site>.py` 是世界上最大的"各视频站协议逆向"开源合集（1800+ extractor，含 B 站、TikTok、Twitch、Twitter、SoundCloud、国内各站）。**逆向一个视频站之前先 grep yt-dlp 源码**——签名算法/po_token/API host/player_client 常有现成答案（与"GitHub code search 找协议"同属第一优先级情报动作）。
2. **版本通道纪律**：`stable`（月更、常"过期"）→ `nightly`（推荐常规用户）→ `master`（每 push 必最新）。**站方改动导致 extractor 破坏时，第一反应是 `yt-dlp --update-to nightly/master` 或试 nightly 版**，而不是自己修——90% 的"yt-dlp 不能用了"是版本过期（90 天以上版本会警告）。
3. **下载 = 逆向子问题**：反爬视角看 yt-dlp 的三大武器：①`--cookies-from-browser`（直接吃浏览器登录态，绕过手工 cookie 导出）②`--impersonate`（curl_cffi TLS 指纹伪装，对付 TLS 指纹检测站）③EJS（本地 JS 引擎跑站方 JS 挑战，对付 YouTube 类 nsig/po_token）。三者分别对应本 skill 的"登录态复用/指纹对抗/JS 挑战求解"三大方法论。

## 二、安装与依赖速查

```bash
# Windows 本机（skill 主机为 win32）
# 官方 exe：https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp.exe
# pip 装法（含 EJS 挑战脚本）：
python -m pip install -U "yt-dlp[default]"
# TLS 指纹伪装版：
python -m pip install -U --pre "yt-dlp[pin,pin-curl-cffi]"
# 更新通道切换
yt-dlp --update-to nightly    # stable → nightly
yt-dlp --update-to master     # master 通道（最新修复）
yt-dlp -U                     # 当前通道内自更新
```

- Python 3.11+；**强烈推荐**：`ffmpeg`/`ffprobe`（合并视频音频流必须，注意要二进制不要 pip 同名包）、`yt-dlp-ejs`（YouTube 必需）、一个 JS 运行时（deno 推荐）。
- 依赖对照：`pycryptodomex` 解 AES-128 HLS；`curl_cffi`（impersonate）；`secretstorage`（Linux 上 Chrome cookie 解密）；`mutagen`（缩略图嵌入）。
- GitHub API 限流（自更新 403）：设 `YTDLP_UPDATER_TOKEN` 或直接 `--update-to CHANNEL@TAG` 绕过 API 检查。

## 三、EJS：JS 挑战求解架构（yt-dlp 最值得学的反爬设计）

**问题**：YouTube 会下发 JS 挑战（nsig 签名/po_token），纯 Python 复刻跟不上站方改 JS。
**yt-dlp 的答案**：不再用 JSInterp/PhantomJS 纯 Python 复刻（已废弃），而是**拉一个真 JS 引擎（deno/node/quickjs）在本地跑站方原版 JS**——挑战脚本维护在独立仓库 `yt-dlp/ejs`（yt-dlp-ejs）。

1. **运行时优先级**（`--js-runtimes`）：`deno`（默认启用，受限权限，最安全最快）> `node`（`--js-runtimes node`）> `quickjs` > `bun`（已弃用，1.3.14 后不支持）。
2. **EJS 脚本来源**（按安装方式）：官方 PyInstaller exe / zipimport 二进制 → 已捆绑；pip 装 → 装 `[default]` 依赖组自带 `yt-dlp-ejs` 包；或 `--remote-components ejs:npm`（仅 deno/bun 可拉 npm）/ `--remote-components ejs:github`。
3. **对齐本 skill 方法论**：这正是"补环境 vs 协议端"之外的第三条路——**原生 JS 执行**（不需要补完整浏览器环境，受限沙箱跑挑战代码即可）。自写逆向时同思路：与其 Python 复刻魔改算法，不如 Node/deno 直接跑扣出来的原 JS。deno 跑法（权限受限+无网络文件访问）是安全参考实现。
4. JSC Provider 插件接口（`yt_dlp/extractor/youtube/jsc/README.md`）：只有基础 JS Challenge Provider API 公开，EJS 挂钩 API 仍是私的（开发中）。

## 四、命令行反爬相关选项（Workarounds/Network/Auth 精选）

### 网络与伪装
```bash
--proxy socks5://user:pass@127.0.0.1:1080/   # HTTP/HTTPS/SOCKS 代理
--impersonate chrome-110                      # curl_cffi TLS 指纹伪装（chrome/edge/safari 目标）
--impersonate=""                              # 伪装任意可用 client；--list-impersonate-targets 列出目标
--source-address IP                           # 绑定客户端 IP（多出口轮换）
-4 / -6                                       # 强制 IPv4/IPv6
--socket-timeout N                            # 超时
--xff default|never|CIDR|国家码               # 伪造 X-Forwarded-For 绕地域限制
--geo-verification-proxy URL                  # 验证 IP 用的代理（下载仍走 --proxy）
```
注意：README 明说**强制 impersonate 所有请求可能拖慢下载并降低稳定性**——只在 TLS 指纹检测站开。

### 限速礼貌（大站抓取纪律，与 skill 的"克制节奏"方针一致）
```bash
--sleep-requests 0.75     # 每次请求间隔（元数据抓取阶段）
--sleep-interval 10 --max-sleep-interval 20   # 每次下载前随机睡眠区间
--sleep-subtitles 5
-r 50K / --limit-rate 4.2M
-R 10 / --retries infinite
--throttled-rate 100K      # 低于此速率视为被限速 → 重新提取
--http-chunk-size 10M      # 绕服务端带宽限流（分块）
-t sleep                   # 预设=上述全套礼貌参数
```

### 登录态三通道
```bash
-u USER -p PASS -2 二步码          # 账密（netrc 更安全：machine youtube login xx password yy；--netrc 启用；--netrc-cmd 'gpg --decrypt ~/.authinfo.gpg' 加密存储）
--cookies FILE                     # Netscape 格式 cookie 文件（会同时回写更新 jar）
--cookies-from-browser BROWSER[+KEYRING][:PROFILE][::CONTAINER]
# 支持 brave/chrome/chromium/edge/firefox/opera/safari/vivaldi/whale
# 例：--cookies-from-browser firefox:default::mycontainer；Windows 上直接读 Chrome/Edge 最常用
--username token --password <localStorage的accessToken>   # jiocinema 类 token 登录
```

### 输出与元数据
```bash
-o "%(title)s [%(id)s].%(ext)s"     # 默认模板；%(upload_date>%Y-%m-%d)s 日期格式化
-P "home:~/videos" -P "temp:~/tmp"  # 分类型路径（subtitle/thumbnail/infojson 等）
--write-info-json                   # 全量元数据 JSON（逆向情报：看 extractor 能拿到什么字段）
-J / --dump-json                    # 打印单视频 info dict JSON（不下载）
--flat-playlist                     # 列表只取一层（快速摸清单，部分元数据缺失）
--print after_move:filepath         # 后处理完成后的真实文件路径
--match-filters "!is_live & like_count>?100"   # 过滤表达式（字段比较/正则/与或）
--download-archive FILE             # 已下载记录（增量采集去重利器）
```

## 五、Format Selection 速查（爬虫拿流时用）

```bash
-f "bv+ba/b"      # 默认：最佳纯视频+纯音频合并，否则最佳合并流
-f "ba/b"         # 只要音频
-S "res:720"      # 排序法（推荐）：最高 720p 封顶，无 720 以下则取最小
-S "+size,+br"    # 要最小的文件（代替 -f worst 的正确姿势）
-S "ext"          # 容器优先（mp4>mov>webm>flv / m4a>aac>mp3...）
-f "bv*[ext=mp4]+ba[ext=m4a]/b[ext=mp4]"
```
- 过滤语法：`[height<=?720][tbr>500][protocol^=http][protocol!*=dash][vcodec~='^h26[45]']`（`?` = 值未知也放行；`!` 取反；`~=` 正则）。
- `--audio-multistreams` / `--video-multistreams` 才允许合并多流（默认禁）。
- `-N 8`：HLS/DASH 分片并发下载（提速大招）。`-F`/`-v -F` 列出全部格式与排序结果。
- **worst 陷阱**：`-f worst` 是全维度最差；要"小文件"用 `-S +size`。

## 六、EXTRACTOR ARGS（单站行为微调——逆向时的高价值情报）

语法：`--extractor-args "KEY:ARG=VAL1,VAL2;ARG2=..."`（CLI 中 `-` 可替代 `_`；可叠加多条）。全站通吃：`use_phantomjs`。

**YouTube（打 YT 的核心旋钮，全部是逆向情报）**：
```bash
--extractor-args "youtube:player_client=tv,mweb,web_safari"   # 客户端伪装选择
# 可用：web web_safari web_embedded web_music web_creator mweb ios ios_producer visionos
#       android android_vr tv tv_downgraded tv_samsung tv_simply
# 默认 tv_samsung,visionos（无 JS 运行时则去掉 tv_samsung）；登录 cookie 下 tv_downgraded,web
# web_creator/web_music 部分格式需要 po_token；web_creator 必须登录；- 前缀排除如 default,-web
--extractor-args "youtube:po_token=web.gvs+XXX,web.player+XXX"   # 手工供 PO Token（gvs/player/subs 三 context）
--extractor-args "youtube:fetch_pot=auto|always|never"           # PO Token 拉取策略（默认 auto）
--extractor-args "youtube:visitor_data=XXX"                      # 覆盖 Innertube visitorData
--extractor-args "youtube:innertube_key=XXX;innertube_host=youtubei.googleapis.com"
--extractor-args "youtube:player_skip=webpage,configs,js,initial_data"  # 减请求/避限流（可能缺格式）
--extractor-args "youtube:formats=incomplete,missing_pot"        # 收含 PO Token 缺失的格式
--extractor-args "youtube:max_comments=all,all,1000,10,2"        # 评论抓取量控制
--extractor-args "youtube:comment_sort=top"                      # top|new
```

**generic（任意 HLS/DASH 站的万金油）**：
```bash
--extractor-args "generic:impersonate=safari,chrome-110"   # 首页请求伪装（false 关闭）
--extractor-args "generic:hls_key=ABCDEF1234567980,0xFEDCBA0987654321"   # 手工供 AES-128 key+IV（绕 key 服务器）
--extractor-args "generic:fragment_query=xxx;variant_query=xxx;key_query=xxx"  # query 透传控制
--extractor-args "generic:is_live=false"                    # 强制非直播判定
```

**其他高价值**：`twitter:api=graphql|legacy|syndication`（未登录走 syndication）；`tiktok:app_info=<iid>/trill/34.1.2/2023401020/1180`+`api_hostname`（移动端 API 直打，逆向 TikTok 时这就是现成的 app 伪装参数集）；`instagram:app_id=ios|web`；`soundcloud:formats=hls_opus,http_aac`；`twitch:client_id=...`；`bilibili:prefer_multi_flv`。

## 七、插件体系（自扩展通道）

- 类型：`extractor`（URL 匹配即自动生效，**优先于内置**）与 `postprocessor`（`--use-postprocessor NAME`）。命名空间包 `yt_dlp_plugins/extractor|postprocessor/*.py`，类名以 `IE`/`PP` 结尾才被导入（`_` 前缀私有）。
- 安装位置（Windows）：`%APPDATA%\yt-dlp\plugins\<pkg>\yt_dlp_plugins\` 或 exe 同目录 `yt-dlp-plugins\`；也支持 pip 安装与 `.zip/.egg/.whl`。`YTDLP_NO_PLUGINS=1` 全禁。`--verbose` 确认加载。
- **替换内置 extractor**：`class MyPluginIE(BuiltInIE, plugin_name='myplugin')` → 直接顶替内置实现（修站/改行为不用 fork 整个项目）。模板仓库 `yt-dlp/yt-dlp-sample-plugins`。
- 供应链警示（README 原话）：所有插件**导入即执行**、**无任何检查**——只装可信来源的插件。

## 八、Embedding（Python API——写采集器时优先于 CLI 解析）

```python
from yt_dlp import YoutubeDL

# 只取元数据（协议端采集：不下载拿 info dict）
with YoutubeDL({'quiet': True}) as ydl:
    info = ydl.extract_info(URL, download=False)
    print(json.dumps(ydl.sanitize_info(info)))   # sanitize_info 保证可 JSON 序列化

# 下载 + 音频提取
ydl_opts = {
    'format': 'm4a/bestaudio/best',
    'postprocessors': [{'key': 'FFmpegExtractAudio', 'preferredcodec': 'm4a'}],
}
with YoutubeDL(ydl_opts) as ydl:
    ydl.download(URLS)

# match_filter 过滤、progress_hooks 进度、cookiefile/cookiesfrombrowser/impersonate 均有对应 param
```
- CLI 开关→API 参数互转工具：`devscripts/cli_to_api.py`。所有可用参数看 `help(yt_dlp.YoutubeDL)` 或 `yt_dlp/YoutubeDL.py`。
- 禁解析人类可读 stdout（会变）；用 `-J/--print/--progress-template/--exec`。
- `ydl.download_with_info_file(f)` 可用之前 `--write-info-json` 落盘的 JSON 离线复跑。

## 九、写一个 Extractor（新站支持流程，Contributing 蒸馏）

```python
# yt_dlp/extractor/yourextractor.py
from .common import InfoExtractor

class YourExtractorIE(InfoExtractor):
    _VALID_URL = r'https?://(?:www\.)?yourextractor\.com/watch/(?P<id>[0-9]+)'
    _TESTS = [{
        'url': 'https://yourextractor.com/watch/42',
        'info_dict': {
            'id': '42', 'ext': 'mp4',          # 只有 id+ext 是运行必需
            'title': '...',                     # 断言值支持 'md5:'/'re:'/'count:'/类型
        },
    }]
    def _real_extract(self, url):
        video_id = self._match_id(url)
        webpage = self._download_webpage(url, video_id)
        title = self._html_search_regex(r'<h1>(.+?)</h1>', webpage, 'title')
        return {'id': video_id, 'title': title,
                'description': self._og_search_description(webpage)}
```

1. 注册：`yt_dlp/extractor/_extractors.py` 加 import（类名必须 `IE` 结尾）。
2. 测试：`hatch test YourExtractor`（失败会打印缺字段/正确值，抄回来即可；多测试自动编号 `_1/_2`，`_all` 跑全量）。等价底层：`python -m devscripts.run_tests`。需登录的测试在 `test/local_parameters.json` 放 `{"usenetrc": true}` 或 `username/password/cookiefile/cookiesfrombrowser`。
3. 工程管理：`hatch`（`hatch run setup` 装 pre-commit；`hatch fmt`/`hatch test`）。提交规范 `[yourextractor] Add extractor`。
4. **info dict 契约**：强制字段仅 `id` + `url`/`formats`（+成人站 `age_limit`）；其余全可选——提取必须容错。

### 代码规范核心（写健壮爬虫通用，照抄即受益）
- 可选字段一律 `meta.get('summary')`，禁 `meta['summary']`（KeyError 会打断整个提取）。
- 嵌套取值用 `traverse_obj(meta, ('user', 'name'))`，禁 `.get()` 链和 `try_get`。列表过滤 `traverse_obj(data, ('thumbnails', ..., {'url': 'url', 'height': 'h'}))`。
- 迭代可能为 None 的列表：`data.get('thumbnails') or []`。
- 网页正则提取可选项：`fatal=False` 或 `default=None`。
- **fallback 叠加**：`title = meta.get('title') or self._og_search_title(webpage)`（多源互补，站方改版不致死）。
- 正则纪律：不用的组用 `(?:...)`；**宽松写法**（`<span[^>]+class="title"[^>]*>` 而非精确 style 属性；引号兼容 `class=(["\'])title\1`）；少用非贪婪 `.*?`（灾难回溯）；能删的符号就删。行宽软限 100。
- 无头测试价值观：**extractor 代码 = 对第三方数据布局的最小依赖面**，这是它"旧版本也能撑到更新发布"的根源——自写采集器照此规范可直接提升寿命。

## 十、其他要点

- **支持的站清单**：`supportedsites.md`（1800+，`--list-extractors` 动态查；未列站仍可能被 generic/embed 处理——"唯一可靠的判断方式是直接试"）。
- 与 youtube-dl 的默认差异：默认输出模板 `%(title)s [%(id)s].%(ext)s`；默认格式选择 `bv*+ba/b`；`--no-abort-on-error` 默认开；Python 3.11+ 才支持。
- 下载分段/章节：`--download-sections "*10:15-inf"`（需 ffmpeg）；`-N` 分片并发；`--hls-use-mpegts`（直播防损坏）。
- 直播：`--live-from-start`（实验性，仅 YT/Twitch/TVer 等）；`--wait-for-video MIN[-MAX]` 等待预约流。
- 配置文件：Windows 推荐 `%APPDATA%\yt-dlp\config`（每行一个开关，无引号空格差异）；`--ignore-config` 全禁。
- AI 贡献政策（上游）：yt-dlp 官方仓库明确 **No AI/LLM 贡献政策**（自动 PR 会被拒）——向上游提 PR 时注意；fork 自用不受限。
