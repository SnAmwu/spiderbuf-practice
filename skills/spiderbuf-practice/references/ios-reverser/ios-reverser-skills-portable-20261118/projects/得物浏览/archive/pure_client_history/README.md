# iOS 历史研究脚本

本目录保存原 `pure_client` 中不属于 GUI 活动运行闭包、也不是测试入口的历史 iOS 逆向、采集、诊断与回归脚本。

- 正式 GUI 入口仍为 `pure_client/ios_protocol_gui.py`。
- 归档脚本不得被正式 iOS 运行闭包导入。
- 需要单独运行历史脚本时，同时将 `pure_client` 和本目录加入 `PYTHONPATH`。
- 归档测试通过 `pure_client/research_test_support.py` 临时加载本目录，不会污染 GUI 运行路径。

这些文件只用于历史证据与实验复现，不作为当前 iOS 6.1.5 正式客户端的完成证据。
