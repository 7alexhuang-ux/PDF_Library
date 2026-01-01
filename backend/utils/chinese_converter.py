"""
PDF Library Knowledge Base System
Chinese Character Conversion Utilities
"""

try:
    from opencc import OpenCC
    _s2t_converter = OpenCC('s2t')  # 簡體轉繁體
    _t2s_converter = OpenCC('t2s')  # 繁體轉簡體
    HAS_OPENCC = True
except ImportError:
    HAS_OPENCC = False
    _s2t_converter = None
    _t2s_converter = None
    print("警告: OpenCC 未安裝，繁簡轉換功能不可用")


def convert_to_traditional(text: str) -> str:
    """將文字轉換為繁體中文"""
    if HAS_OPENCC and _s2t_converter and text:
        return _s2t_converter.convert(text)
    return text


def convert_to_simplified(text: str) -> str:
    """將文字轉換為簡體中文"""
    if HAS_OPENCC and _t2s_converter and text:
        return _t2s_converter.convert(text)
    return text
