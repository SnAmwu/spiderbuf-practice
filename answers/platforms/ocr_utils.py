# coding=utf-8
# 通用验证码 OCR：PaddleOCR 自训模型（drive-best-20261211）
# 准确率：中文99.2% 算术96.8% 纯字母96.8% 纯数字94% alnum_upper76.2% mixed_case19.4%
# 使用：from ocr_utils import captcha_ocr; captcha_ocr(img_path_or_bytes)
# 关键坑：Windows 必须 enable_mkldnn=False（onednn 不支持该 op 会 NotImplementedError）
# 选型：mixed_case 换 ddddocr 更好（此模型该类仅 19%）

import os
os.environ.setdefault('FLAGS_use_mkldnn', 'false')

MODEL_DIR = r'E:\YMBCC\ocr_model\workspace\captcha-train\ppocr\drive-best-20261211\inference'
_ocr = None

def _get():
    global _ocr
    if _ocr is None:
        from paddleocr import PaddleOCR
        _ocr = PaddleOCR(rec_model_dir=MODEL_DIR,
                         use_textline_orientation=False,
                         use_doc_orientation_classify=False,
                         use_doc_unwarping=False,
                         lang='en', device='cpu', enable_mkldnn=False)
    return _ocr

def captcha_ocr(img, join=True):
    """img: 图片路径 bytes/路径；bytes 需先存临时文件（paddleocr 3.x 支持 ndarray/路径）"""
    import numpy as np
    from PIL import Image
    import io
    ocr = _get()
    if isinstance(img, (bytes, bytearray)):
        arr = np.array(Image.open(io.BytesIO(img)).convert('RGB'))
        result = ocr.predict(arr)
    else:
        result = ocr.predict(img)
    texts = (result[0] or {}).get('rec_texts', []) if result else []
    return ''.join(texts) if join else texts
