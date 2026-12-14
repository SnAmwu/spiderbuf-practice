# coding=utf-8
# 题17 字体加密破解模板（登录后套用）
# 流程：1.从 API 响应拿 woff/ttf URL 2.下载字体 3.cmap+签名法建映射 4.替换乱码
from fontTools.ttLib import TTFont
from fontTools.pens.recordingPen import RecordingPen
import requests, io, hashlib

def build_glyph_signatures(font, glyph_names=None):
    """对字体每个字形生成轮廓签名"""
    glyph_set = font.getGlyphSet()
    sigs = {}
    names = glyph_names or font.getGlyphOrder()
    for name in names:
        pen = RecordingPen()
        glyph_set[name].draw(pen)
        coords = []
        for op, args in pen.value:
            pts = args if isinstance(args, list) else [args]
            for pt in pts:
                if isinstance(pt, tuple):
                    coords.extend(pt)
        sigs[name] = hashlib.md5(str(coords).encode()).hexdigest() if coords else None
    return sigs

def crack_font_mapping(anti_font_path, standard_font_path=r'C:\Windows\Fonts\arial.ttf'):
    """破解反爬字体：返回 {反爬unicode: 真实字符} 映射"""
    anti = TTFont(anti_font_path)
    std = TTFont(standard_font_path)
    # 标准字体数字签名库 {签名: 数字}
    std_sigs = {}
    std_glyphs = {c: std.getBestCmap().get(c) for c in range(0x30, 0x3a)}  # 0-9
    std_sig_map = build_glyph_signatures(std, [g for g in std_glyphs.values() if g])
    for code, gname in std_glyphs.items():
        if gname and gname in std_sig_map:
            std_sigs[std_sig_map[gname]] = chr(code)
    # 反爬字体 cmap 对照
    anti_cmap = anti.getBestCmap()
    anti_sigs = build_glyph_signatures(anti)
    mapping = {}
    for uni, gname in anti_cmap.items():
        sig = anti_sigs.get(gname)
        if sig and sig in std_sigs:
            mapping[chr(uni)] = std_sigs[sig]
    return mapping

def decrypt_text(text, mapping):
    """按映射替换乱码"""
    return ''.join(mapping.get(c, c) for c in text)

# 使用（登录后）：
# mapping = crack_font_mapping('anti.woff')
# real = decrypt_text(html_text, mapping)
if __name__ == '__main__':
    # 自验证：用 Arial 对照 Arial（应完美映射）
    mapping = crack_font_mapping(r'C:\Windows\Fonts\arial.ttf')
    print('自验证映射数:', len(mapping))
    print('示例:', {k: v for k, v in list(mapping.items())[:10]})
