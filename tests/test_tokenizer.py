import pytest
from app.services.tokenizer import SimpleTokenizer, ChineseTokenizer, default_tokenizer


class TestSimpleTokenizer:
    """测试简单分词器"""
    
    def test_basic_tokenization(self):
        """测试基本分词功能"""
        tokenizer = SimpleTokenizer()
        
        # 测试英文分词
        text = "Hello world! This is a test."
        tokens = [token for token, _ in tokenizer.tokenize(text)]
        
        # 应该过滤掉停用词 'is', 'a'
        assert 'hello' in tokens
        assert 'world' in tokens
        assert 'test' in tokens
        assert 'is' not in tokens
    
    def test_min_token_length(self):
        """测试最小词项长度过滤"""
        tokenizer = SimpleTokenizer(min_token_length=3)
        
        text = "A test with short words like at."
        tokens = [token for token, _ in tokenizer.tokenize(text)]
        
        # 应该过滤掉长度小于3的词
        assert 'test' in tokens
        assert 'with' in tokens
        assert 'short' in tokens
        assert 'words' in tokens
        assert 'like' in tokens
        assert 'at' not in tokens  # 长度为2，被过滤
    
    def test_chinese_tokenization(self):
        """测试中文分词"""
        tokenizer = SimpleTokenizer()
        
        text = "Python 编程入门"
        tokens = [token for token, _ in tokenizer.tokenize(text)]
        
        # 英文单词 'python' 应该被正确分词
        assert 'python' in tokens
        
        # 中文字符应该按单个字符拆分
        assert '编' in tokens
        assert '程' in tokens
        assert '入' in tokens
        assert '门' in tokens
    
    def test_token_positions(self):
        """测试分词位置信息"""
        tokenizer = SimpleTokenizer()
        
        text = "Hello world"
        token_positions = tokenizer.tokenize(text)
        
        # 应该返回词项和位置的元组
        assert len(token_positions) == 2
        
        # 检查位置是否正确
        tokens = [token for token, pos in token_positions]
        positions = [pos for token, pos in token_positions]
        
        assert 'hello' in tokens
        assert 'world' in tokens
        assert 0 in positions  # 'hello' 在位置 0
        assert 6 in positions  # 'world' 在位置 6
    
    def test_stop_words_filter(self):
        """测试停用词过滤"""
        custom_stop_words = ['hello', 'world']
        tokenizer = SimpleTokenizer(stop_words=custom_stop_words)
        
        text = "Hello world test"
        tokens = [token for token, _ in tokenizer.tokenize(text)]
        
        # 自定义停用词应该被过滤
        assert 'test' in tokens
        assert 'hello' not in tokens
        assert 'world' not in tokens
    
    def test_synonyms_expansion(self):
        """测试同义词扩展"""
        synonyms = {
            'test': 'exam',
            'python': 'snake'
        }
        tokenizer = SimpleTokenizer(synonyms=synonyms)
        
        text = "This is a test for Python"
        tokens = [token for token, _ in tokenizer.tokenize(text)]
        
        # 同义词应该被扩展
        assert 'test' in tokens
        assert 'exam' in tokens  # 同义词
        assert 'python' in tokens
        assert 'snake' in tokens  # 同义词
    
    def test_get_token_frequencies(self):
        """测试词项频率计算"""
        tokenizer = SimpleTokenizer()
        
        text = "Python Python test test test"
        freq = tokenizer.get_token_frequencies(text)
        
        # 应该正确计算词频
        assert freq.get('python') == 2
        assert freq.get('test') == 3
    
    def test_empty_text(self):
        """测试空文本处理"""
        tokenizer = SimpleTokenizer()
        
        tokens = tokenizer.tokenize("")
        assert tokens == []
        
        tokens = tokenizer.tokenize(None)
        assert tokens == []


class TestChineseTokenizer:
    """测试中文分词器"""
    
    def test_basic_chinese_tokenization(self):
        """测试基本中文分词"""
        tokenizer = ChineseTokenizer()
        
        text = "这是一段中文测试文本"
        tokens = [token for token, _ in tokenizer.tokenize(text)]
        
        # 中文字符应该被正确分词
        assert '这' in tokens
        assert '是' in tokens
        assert '一' in tokens
        assert '段' in tokens
        assert '中' in tokens
        assert '文' in tokens
        assert '测' in tokens
        assert '试' in tokens
        assert '文' in tokens
        assert '本' in tokens
    
    def test_mixed_text_tokenization(self):
        """测试中英文混合文本分词"""
        tokenizer = ChineseTokenizer()
        
        text = "Python 编程 入门"
        tokens = [token for token, _ in tokenizer.tokenize(text)]
        
        # 英文单词应该被正确分词
        assert 'python' in tokens
        
        # 中文字符应该被正确分词
        assert '编' in tokens
        assert '程' in tokens
        assert '入' in tokens
        assert '门' in tokens


class TestDefaultTokenizer:
    """测试默认分词器"""
    
    def test_default_tokenizer_exists(self):
        """测试默认分词器实例存在"""
        assert default_tokenizer is not None
        assert isinstance(default_tokenizer, SimpleTokenizer)
    
    def test_default_stop_words(self):
        """测试默认停用词"""
        text = "The quick brown fox jumps over the lazy dog"
        tokens = [token for token, _ in default_tokenizer.tokenize(text)]
        
        # 停用词 'the', 'over' 应该被过滤
        assert 'quick' in tokens
        assert 'brown' in tokens
        assert 'fox' in tokens
        assert 'jumps' in tokens
        assert 'lazy' in tokens
        assert 'dog' in tokens
        assert 'the' not in tokens
        assert 'over' not in tokens
