# 常见问题排查

| 现象 | 可能原因 | 处理 |
|---|---|---|
| `ModuleNotFoundError: tk_material_rpc` / 其他 tk_* | 没有在包根目录运行 / sys.path 不对 | 在包根目录执行；用 `examples/` 下脚本（已处理路径） |
| `ModuleNotFoundError: frida` | 未装依赖 | `pip install -r device/requirements.txt` |
| `未找到运行中的 TikTok 进程` | App 未启动/名称不匹配 | 启动 App；`frida-ps -U` 核对 |
| attach timeout / 脚本崩溃 | 后台挂起、relay 断、版本不匹配 | 切前台重试；检查 relay；确认 43.8.0/438034 |
| `oracle block 未就绪` | App SDK 未初始化 | 等界面出现再 extract；重启 App 后重试 |
| 签名返回 200 但 0 字节 | ①材料过期(kh 太老) ②请求过快被风控采样 ③X-Argus 与 query 设备身份不一致 ④body 与签名不一致 | 重新 extract；间隔 ≥25s；让 query 设备身份与材料同源；核对 body |
| `status_code:8 登录已过期` / 需要登录的接口失败 | Cookie 失效/账号态过期（与四神无关） | 换有效 Cookie；设备签名本身可正常通过公开接口 |
| 1002/参数错误 | query/body 与抓包不一致、content-type 不对 | 原样保留 query 顺序与参数；GET/POST 方法一致 |
| 连续请求后全部 0B | IP/账号被临时风控 | 冷却 5–30 分钟；降低频率；换出口 |
| 换台设备/换天跑就失败 | 用了旧 materials.json | 每会话重新 extract（见 docs/EXTRACT_USAGE.md） |
| 代理连接失败 | 端口不对（例：照抄别人 7897） | 使用贵方可用代理；示例默认 7892 仅为本项目环境 |
| 脚本/材料被改回旧版 | 某些同步目录（如微信临时目录 RWTemp）会被客户端还原 | 把交付包解压到普通目录使用，勿在临时同步目录里改 |
