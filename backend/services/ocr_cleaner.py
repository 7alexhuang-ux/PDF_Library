"""
PDF Library Knowledge Base System
OCR Cleaner Service
"""
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import yaml


# 配置檔路徑
CONFIG_PATH = Path(__file__).parent.parent.parent / "config" / "ocr_cleaning_rules.yaml"


class OCRCleaner:
    """OCR 清理服務"""
    
    def __init__(self, config_path: Optional[str] = None):
        """
        初始化清理器
        
        Args:
            config_path: 配置檔路徑，None 則使用預設路徑
        """
        self.config_path = Path(config_path) if config_path else CONFIG_PATH
        self.config = self._load_config()
    
    def _load_config(self) -> Dict:
        """載入配置檔"""
        if not self.config_path.exists():
            print(f"警告: 配置檔不存在 {self.config_path}，使用預設設定")
            return self._get_default_config()
        
        with open(self.config_path, 'r', encoding='utf-8') as f:
            return yaml.safe_load(f)
    
    def _get_default_config(self) -> Dict:
        """取得預設配置"""
        return {
            "noise_removal": {"enabled": True, "rules": []},
            "repetition_fix": {"enabled": True, "rules": []},
            "ocr_corrections": {"enabled": True, "rules": []},
            "line_break_rules": {"enabled": True, "rules": []},
            "quality_scoring": {"max_score": 5, "factors": []},
            "custom_rules": {"enabled": True, "corrections": []}
        }
    
    def reload_config(self):
        """重新載入配置檔"""
        self.config = self._load_config()
    
    def clean_text(self, raw_text: str) -> str:
        """清理 OCR 文字"""
        if not raw_text:
            return ""
        
        text = raw_text
        
        # 0. 預處理：過濾掉垃圾行 (如果一行中 50% 以上是異常字元，直接刪掉)
        lines = text.split('\n')
        cleaned_lines = []
        for line in lines:
            line = line.strip()
            if not line: continue
            # 檢測非中文、非英文、非數字、非補齊標點的異常字元
            # 這裡簡化處理：如果包含太少中英文，則視為雜訊
            chinese_char_count = len(re.findall(r'[\u4e00-\u9fff]', line))
            alpha_num_count = len(re.findall(r'[a-zA-Z0-9]', line))
            if (chinese_char_count + alpha_num_count) / len(line) < 0.3 and len(line) > 5:
                continue
            cleaned_lines.append(line)
        text = '\n'.join(cleaned_lines)

        # 1. 雜訊移除
        if self.config.get("noise_removal", {}).get("enabled", True):
            text = self._apply_noise_removal(text)
        
        # ... (rest of the cleaning steps)
        if self.config.get("repetition_fix", {}).get("enabled", True):
            text = self._apply_repetition_fix(text)
        if self.config.get("ocr_corrections", {}).get("enabled", True):
            text = self._apply_ocr_corrections(text)
        if self.config.get("line_break_rules", {}).get("enabled", True):
            text = self._apply_line_break_rules(text)
        if self.config.get("custom_rules", {}).get("enabled", True):
            text = self._apply_custom_rules(text)
        
        text = self._final_cleanup(text)
        return text.strip()
    
    def _apply_noise_removal(self, text: str) -> str:
        """套用雜訊移除規則"""
        rules = self.config.get("noise_removal", {}).get("rules", [])
        
        for rule in rules:
            pattern = rule.get("pattern")
            if pattern:
                try:
                    text = re.sub(pattern, "", text)
                except re.error as e:
                    print(f"正則表達式錯誤 ({rule.get('name')}): {e}")
        
        return text
    
    def _apply_repetition_fix(self, text: str) -> str:
        """套用重複字元修正"""
        rules = self.config.get("repetition_fix", {}).get("rules", [])
        
        for rule in rules:
            pattern = rule.get("pattern")
            replacement = rule.get("replacement", "")
            if pattern:
                try:
                    text = re.sub(pattern, replacement, text)
                except re.error as e:
                    print(f"正則表達式錯誤 ({rule.get('name')}): {e}")
        
        return text
    
    def _apply_ocr_corrections(self, text: str) -> str:
        """套用 OCR 錯字修正"""
        rules = self.config.get("ocr_corrections", {}).get("rules", [])
        
        for rule in rules:
            wrong = rule.get("wrong")
            correct = rule.get("correct")
            if wrong and correct:
                text = text.replace(wrong, correct)
        
        return text
    
    def _apply_line_break_rules(self, text: str) -> str:
        """套用斷行處理規則"""
        rules = self.config.get("line_break_rules", {}).get("rules", [])
        
        for rule in rules:
            pattern = rule.get("pattern")
            replacement = rule.get("replacement")
            
            if pattern and replacement:
                try:
                    text = re.sub(pattern, replacement, text)
                except re.error as e:
                    print(f"正則表達式錯誤 ({rule.get('name')}): {e}")
            
            # 移除過短的行
            if rule.get("action") == "remove":
                min_chars = rule.get("min_chars", 3)
                lines = text.split('\n')
                lines = [l for l in lines if len(l.strip()) >= min_chars or len(l.strip()) == 0]
                text = '\n'.join(lines)
        
        return text
    
    def _apply_custom_rules(self, text: str) -> str:
        """套用自定義規則"""
        corrections = self.config.get("custom_rules", {}).get("corrections", [])
        
        for rule in corrections:
            wrong = rule.get("wrong")
            correct = rule.get("correct")
            if wrong and correct:
                text = text.replace(wrong, correct)
        
        return text
    
    def _final_cleanup(self, text: str) -> str:
        """最終清理"""
        # 正規化空白
        text = re.sub(r'[ \t]+', ' ', text)
        # 多個空行變兩個
        text = re.sub(r'\n{3,}', '\n\n', text)
        return text
    
    def calculate_quality_score(self, text: str) -> Tuple[float, Dict]:
        """計算 OCR 品質評分 (百分制 0-100)"""
        if not text:
            return 0.0, {"error": "空文字"}
        
        scoring = self.config.get("quality_scoring", {})
        factors = scoring.get("factors", [])
        
        # 基礎分 100
        score = 100.0
        details = {}
        
        # 1. 檢測非標中文/英數比例 (核心品質指標)
        chinese_chars = len(re.findall(r'[\u4e00-\u9fff]', text))
        alpha_num = len(re.findall(r'[a-zA-Z0-9]', text))
        standard_punct = len(re.findall(r'[，。！？（）「」『』：；、,.!?()\[\]"\'\-]', text))
        standard_count = chinese_chars + alpha_num + standard_punct
        
        readability_ratio = standard_count / len(text) if len(text) > 0 else 0
        details["readability_ratio"] = readability_ratio
        
        # 如果可讀性低於 60%，說明有很多亂碼或特殊字元
        if readability_ratio < 0.8:
            penalty = (0.8 - readability_ratio) * 100
            score -= penalty

        # 2. 檢測連續重複 (通常是 OCR 錯誤)
        repeats = len(re.findall(r'(.)\1{3,}', text))
        if repeats > 0:
            score -= min(20, repeats * 2)
            details["repeat_count"] = repeats

        # 3. 檢測過短行
        lines = text.split('\n')
        if len(lines) > 5:
            short_lines = sum(1 for l in lines if 0 < len(l.strip()) < 3)
            short_ratio = short_lines / len(lines)
            if short_ratio > 0.3:
                score -= (short_ratio - 0.3) * 50
                details["short_line_ratio"] = short_ratio

        score = max(0, min(100, score))
        return round(score, 1), details
    
    def get_corrections_list(self) -> List[Dict]:
        """取得所有錯字修正規則"""
        rules = self.config.get("ocr_corrections", {}).get("rules", [])
        custom = self.config.get("custom_rules", {}).get("corrections", [])
        return rules + custom
    
    def add_correction(self, wrong: str, correct: str, note: str = "") -> bool:
        """
        新增錯字修正規則到自定義區塊
        
        Args:
            wrong: 錯誤的字
            correct: 正確的字
            note: 備註
            
        Returns:
            是否成功
        """
        try:
            with open(self.config_path, 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f)
            
            if "custom_rules" not in config:
                config["custom_rules"] = {"enabled": True, "corrections": []}
            
            if "corrections" not in config["custom_rules"]:
                config["custom_rules"]["corrections"] = []
            
            config["custom_rules"]["corrections"].append({
                "wrong": wrong,
                "correct": correct,
                "note": note
            })
            
            with open(self.config_path, 'w', encoding='utf-8') as f:
                yaml.safe_dump(config, f, allow_unicode=True, default_flow_style=False)
            
            self.reload_config()
            return True
            
        except Exception as e:
            print(f"新增規則失敗: {e}")
            return False


# 單例模式
_cleaner = None

def get_cleaner() -> OCRCleaner:
    """取得清理器單例"""
    global _cleaner
    if _cleaner is None:
        _cleaner = OCRCleaner()
    return _cleaner


def clean_text(text: str) -> str:
    """便捷函數：清理文字"""
    return get_cleaner().clean_text(text)


def calculate_quality(text: str) -> Tuple[float, Dict]:
    """便捷函數：計算品質評分"""
    return get_cleaner().calculate_quality_score(text)
