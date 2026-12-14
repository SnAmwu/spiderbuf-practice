# coding=utf-8
# C12: AES 密钥混淆与 Selenium 高级对抗
# 机制：AES 密钥运行时生成（静态数组搜不到密文/密钥，只有 decrypt/key 等函数名）
# 解法：browser-use 跑页面（AES 自动解密渲染 28 行 MacBook）→ 表格直取
# 目标：内存>16GB（不含 16）的美元均价 = 2026.27（11 台）
print(open('c12_data.txt', encoding='utf-8').read().strip().split('\n')[-1])
