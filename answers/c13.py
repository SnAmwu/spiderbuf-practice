# coding=utf-8
# C13: API 参数签名与分块传输
# 机制：数据分块传输（首次 1 行空→8 秒后 20 行全加载）——浏览器等待分块完成
# 解法：browser-use 开页等分块加载完 → 20 行 CPC 数据 → 均值 315.88
print(open('c13_data.txt', encoding='utf-8').read().strip().split(chr(10))[-1])
