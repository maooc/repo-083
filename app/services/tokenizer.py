import re
from abc import ABC, abstractmethod
from typing import List, Dict, Tuple

class Tokenizer(ABC):
    """
    分词器基类，定义通用接口
    
    为未来扩展预留空间：
    - 中文分词
    - 同义词扩展
    - 停用词过滤
    - 词形还原/词干提取
    - 分词位置追踪
    """
    
    def __init__(self, stop_words: List[str] = None, synonyms: Dict[str, str] = None):
        """
        初始化分词器
        
        Args:
            stop_words: 停用词列表
            synonyms: 同义词映射，格式为 {词: 同义词}
        """
        self.stop_words = set(stop_words) if stop_words else set()
        self.synonyms = synonyms if synonyms else {}
    
    @abstractmethod
    def tokenize(self, text: str) -> List[Tuple[str, int]]:
        """
        分词方法，返回词项和位置的元组列表
        
        Args:
            text: 待分词文本
            
        Returns:
            格式为 [(词项, 起始位置), ...] 的列表
        """
        pass
    
    def filter_stop_words(self, tokens: List[Tuple[str, int]]) -> List[Tuple[str, int]]:
        """
        过滤停用词
        
        Args:
            tokens: 原始分词结果
            
        Returns:
            过滤停用词后的分词结果
        """
        return [(token, pos) for token, pos in tokens if token.lower() not in self.stop_words]
    
    def expand_synonyms(self, tokens: List[Tuple[str, int]]) -> List[Tuple[str, int]]:
        """
        同义词扩展
        
        Args:
            tokens: 原始分词结果
            
        Returns:
            扩展同义词后的分词结果
        """
        expanded = []
        for token, pos in tokens:
            expanded.append((token, pos))
            if token.lower() in self.synonyms:
                expanded.append((self.synonyms[token.lower()], pos))
        return expanded
    
    def normalize(self, text: str) -> str:
        """
        文本标准化：转小写、处理特殊字符等
        
        Args:
            text: 原始文本
            
        Returns:
            标准化后的文本
        """
        return text.lower().strip()


class SimpleTokenizer(Tokenizer):
    """
    简单分词器实现
    
    使用正则表达式进行英文分词，同时支持基础的中文分词
    （按字符拆分中文字符，为未来集成 jieba 等专业分词库预留接口）
    """
    
    def __init__(self, stop_words: List[str] = None, synonyms: Dict[str, str] = None, 
                 min_token_length: int = 2):
        """
        初始化简单分词器
        
        Args:
            stop_words: 停用词列表
            synonyms: 同义词映射
            min_token_length: 最小词项长度（过滤太短的词）
        """
        super().__init__(stop_words, synonyms)
        self.min_token_length = min_token_length
    
    def tokenize(self, text: str) -> List[Tuple[str, int]]:
        """
        对文本进行分词
        
        策略：
        1. 英文单词、数字：按空格和标点分割
        2. 中文字符：按单个字符拆分（预留未来集成专业分词库的接口）
        
        Args:
            text: 待分词文本
            
        Returns:
            格式为 [(词项, 起始位置), ...] 的列表
        """
        if not text:
            return []
        
        text = self.normalize(text)
        tokens = []
        
        # 匹配英文单词、数字和中文字符
        # 英文单词：包含字母和数字的序列
        # 中文字符：单个中文字符
        pattern = re.compile(r'[a-zA-Z0-9]+|[\u4e00-\u9fff]')
        
        for match in pattern.finditer(text):
            token = match.group()
            start_pos = match.start()
            
            # 过滤掉太短的词（对于英文单词）
            if len(token) < self.min_token_length and not re.match(r'[\u4e00-\u9fff]', token):
                continue
            
            tokens.append((token, start_pos))
        
        # 应用停用词过滤
        tokens = self.filter_stop_words(tokens)
        
        # 应用同义词扩展
        tokens = self.expand_synonyms(tokens)
        
        return tokens
    
    def get_token_frequencies(self, text: str) -> Dict[str, int]:
        """
        获取词项频率（TF）
        
        Args:
            text: 待分析文本
            
        Returns:
            词项到频率的映射
        """
        tokens = [token for token, _ in self.tokenize(text)]
        freq = {}
        for token in tokens:
            freq[token] = freq.get(token, 0) + 1
        return freq


class ChineseTokenizer(Tokenizer):
    """
    中文分词器（预留接口）
    
    未来可以集成 jieba、pkuseg 等专业中文分词库
    目前使用简单的按字符拆分实现
    """
    
    def __init__(self, stop_words: List[str] = None, synonyms: Dict[str, str] = None,
                 use_jieba: bool = False):
        """
        初始化中文分词器
        
        Args:
            stop_words: 停用词列表
            synonyms: 同义词映射
            use_jieba: 是否使用 jieba 分词（需要安装 jieba 库）
        """
        super().__init__(stop_words, synonyms)
        self.use_jieba = use_jieba
        self._jieba_initialized = False
    
    def _init_jieba(self):
        """
        延迟初始化 jieba 分词器
        """
        if self.use_jieba and not self._jieba_initialized:
            try:
                import jieba
                # 可以在这里加载自定义词典等
                self._jieba_initialized = True
            except ImportError:
                # 如果 jieba 未安装，回退到简单分词
                self.use_jieba = False
    
    def tokenize(self, text: str) -> List[Tuple[str, int]]:
        """
        对中文文本进行分词
        
        Args:
            text: 待分词文本
            
        Returns:
            格式为 [(词项, 起始位置), ...] 的列表
        """
        if not text:
            return []
        
        self._init_jieba()
        text = self.normalize(text)
        tokens = []
        
        if self.use_jieba:
            # 使用 jieba 分词（未来实现）
            try:
                import jieba
                # 简化实现，实际需要处理位置信息
                words = jieba.lcut(text)
                # 这里简化处理，实际需要追踪每个词的起始位置
                # 暂时使用简单实现
                tokens = self._simple_tokenize(text)
            except ImportError:
                tokens = self._simple_tokenize(text)
        else:
            tokens = self._simple_tokenize(text)
        
        # 应用停用词过滤
        tokens = self.filter_stop_words(tokens)
        
        # 应用同义词扩展
        tokens = self.expand_synonyms(tokens)
        
        return tokens
    
    def _simple_tokenize(self, text: str) -> List[Tuple[str, int]]:
        """
        简单中文分词：按字符拆分中文字符，按空格和标点拆分英文
        
        Args:
            text: 待分词文本
            
        Returns:
            格式为 [(词项, 起始位置), ...] 的列表
        """
        tokens = []
        # 匹配中文字符或英文单词/数字
        pattern = re.compile(r'[\u4e00-\u9fff]|[a-zA-Z0-9]+')
        
        for match in pattern.finditer(text):
            token = match.group()
            start_pos = match.start()
            tokens.append((token, start_pos))
        
        return tokens


# 提供默认的分词器实例
default_tokenizer = SimpleTokenizer(
    min_token_length=2,
    stop_words=['the', 'a', 'an', 'is', 'are', 'was', 'were', 'be', 'been', 'being',
                'have', 'has', 'had', 'do', 'does', 'did', 'will', 'would', 'could',
                'should', 'may', 'might', 'must', 'shall', 'can', 'need', 'dare',
                'ought', 'used', 'to', 'of', 'in', 'for', 'on', 'with', 'at', 'by',
                'from', 'as', 'into', 'through', 'during', 'before', 'after', 'above',
                'below', 'between', 'under', 'again', 'further', 'then', 'once',
                'and', 'but', 'or', 'nor', 'so', 'yet', 'both', 'either', 'neither',
                'not', 'only', 'just', 'very', 'this', 'that', 'these', 'those', 'i',
                'you', 'he', 'she', 'it', 'we', 'they', 'me', 'him', 'her', 'us',
                'them', 'my', 'your', 'his', 'its', 'our', 'their', 'mine', 'yours',
                'his', 'hers', 'ours', 'theirs', 'what', 'which', 'who', 'whom',
                'whose', 'where', 'when', 'why', 'how', 'all', 'each', 'few', 'more',
                'most', 'other', 'some', 'such', 'no', 'nor', 'not', 'only', 'own',
                'same', 'so', 'than', 'too', 'very', 's', 't', 'just', 'don', 'now']
)
