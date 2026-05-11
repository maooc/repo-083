import json
import math
from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional, Tuple
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import and_

from app import db
from app.models import SearchDocument, SearchTerm, InvertedIndex, IndexJob
from app.services.tokenizer import Tokenizer, default_tokenizer


class Searcher(ABC):
    """
    检索器基类，定义通用接口
    
    为未来扩展预留空间：
    - 搜索高亮
    - 同义词扩展搜索
    - 权限过滤
    - 短语搜索
    - 模糊搜索
    - 自定义排序
    - 分页支持
    """
    
    def __init__(self, tokenizer: Tokenizer = None):
        """
        初始化检索器
        
        Args:
            tokenizer: 分词器实例
        """
        self.tokenizer = tokenizer if tokenizer else default_tokenizer
    
    @abstractmethod
    def search(self, query: str, doc_type: Optional[str] = None, 
               tags: Optional[List[str]] = None, limit: int = 100, 
               offset: int = 0) -> Dict[str, Any]:
        """
        执行搜索
        
        Args:
            query: 搜索关键词
            doc_type: 按文档类型过滤
            tags: 按标签过滤
            limit: 返回结果数量限制
            offset: 分页偏移量
            
        Returns:
            包含搜索结果的字典
        """
        pass
    
    @abstractmethod
    def score_document(self, document_id: int, query_tokens: List[str]) -> float:
        """
        计算文档相关性分数
        
        Args:
            document_id: 文档ID
            query_tokens: 查询词项列表
            
        Returns:
            相关性分数
        """
        pass


class SimpleSearcher(Searcher):
    """
    简单检索器实现
    
    实现核心的搜索功能，包括：
    - 关键词匹配
    - 相关性评分（基于词频和字段权重）
    - 过滤支持（文档类型、标签）
    - 结果摘要生成
    """
    
    FIELD_WEIGHTS = {
        'title': 3.0,
        'content': 1.0
    }
    
    def __init__(self, tokenizer: Tokenizer = None, session: Session = None):
        """
        初始化简单检索器
        
        Args:
            tokenizer: 分词器实例
            session: 数据库会话（可选，用于测试）
        """
        super().__init__(tokenizer)
        self.session = session if session else db.session
        self.total_documents = None
    
    def search(self, query: str, doc_type: Optional[str] = None, 
               tags: Optional[List[str]] = None, limit: int = 100, 
               offset: int = 0) -> Dict[str, Any]:
        """
        执行搜索
        
        流程：
        1. 对查询词进行分词
        2. 查找包含这些词项的文档
        3. 计算每个文档的相关性分数
        4. 应用过滤条件（文档类型、标签）
        5. 按分数排序
        6. 生成搜索结果（包括摘要、匹配字段等）
        7. 应用分页
        
        Args:
            query: 搜索关键词
            doc_type: 按文档类型过滤
            tags: 按标签过滤
            limit: 返回结果数量限制
            offset: 分页偏移量
            
        Returns:
            包含搜索结果的字典
        """
        result = {
            'query': query,
            'doc_type_filter': doc_type,
            'tags_filter': tags,
            'total': 0,
            'limit': limit,
            'offset': offset,
            'results': []
        }
        
        if not query or not query.strip():
            return result
        
        # 对查询词进行分词
        query_tokens = [token for token, _ in self.tokenizer.tokenize(query)]
        
        if not query_tokens:
            return result
        
        # 查找包含这些词项的文档
        matching_docs = self._find_matching_documents(query_tokens)
        
        if not matching_docs:
            return result
        
        # 计算每个文档的相关性分数
        doc_scores = {}
        for doc_id in matching_docs:
            score = self.score_document(doc_id, query_tokens)
            if score > 0:
                doc_scores[doc_id] = score
        
        # 按分数排序
        sorted_docs = sorted(doc_scores.items(), key=lambda x: x[1], reverse=True)
        
        # 应用过滤条件
        filtered_docs = self._apply_filters(sorted_docs, doc_type, tags)
        
        result['total'] = len(filtered_docs)
        
        # 应用分页
        paginated_docs = filtered_docs[offset:offset + limit]
        
        # 生成搜索结果
        for doc_id, score in paginated_docs:
            search_result = self._generate_search_result(doc_id, score, query_tokens)
            result['results'].append(search_result)
        
        return result
    
    def score_document(self, document_id: int, query_tokens: List[str]) -> float:
        """
        计算文档相关性分数
        
        评分策略：
        1. 词频（TF）：词项在文档中出现的次数
        2. 字段权重：标题权重高于正文
        3. 逆文档频率（IDF）：词项在整个索引中的稀有程度
        
        公式：score = sum( (tf * field_weight) * idf ) for each matching term
        
        Args:
            document_id: 文档ID
            query_tokens: 查询词项列表
            
        Returns:
            相关性分数
        """
        if not query_tokens:
            return 0.0
        
        # 初始化总分数
        total_score = 0.0
        
        # 获取总文档数（用于IDF计算）
        if self.total_documents is None:
            self.total_documents = SearchDocument.query.count()
        
        for query_token in query_tokens:
            # 查找词项
            term = SearchTerm.query.filter_by(term=query_token).first()
            
            if not term:
                continue
            
            # 计算IDF
            doc_count = term.document_count
            if doc_count == 0:
                continue
            
            idf = math.log(self.total_documents / doc_count) if self.total_documents > 0 else 0
            
            # 查找该词项在文档中的出现情况
            index_entries = InvertedIndex.query.filter_by(
                term_id=term.id,
                document_id=document_id
            ).all()
            
            for entry in index_entries:
                # 计算词频分数
                tf = entry.occurrences
                field_weight = self.FIELD_WEIGHTS.get(entry.field_type, 1.0)
                
                # 累加分数
                total_score += tf * field_weight * idf
        
        return total_score
    
    def _find_matching_documents(self, query_tokens: List[str]) -> List[int]:
        """
        查找包含任意查询词项的文档
        
        Args:
            query_tokens: 查询词项列表
            
        Returns:
            文档ID列表
        """
        if not query_tokens:
            return []
        
        # 查找所有相关词项
        terms = SearchTerm.query.filter(SearchTerm.term.in_(query_tokens)).all()
        
        if not terms:
            return []
        
        term_ids = [term.id for term in terms]
        
        # 查找包含这些词项的文档
        index_entries = InvertedIndex.query.filter(
            InvertedIndex.term_id.in_(term_ids)
        ).all()
        
        # 提取唯一的文档ID
        doc_ids = list(set([entry.document_id for entry in index_entries]))
        
        return doc_ids
    
    def _apply_filters(self, doc_scores: List[Tuple[int, float]], 
                       doc_type: Optional[str], 
                       tags: Optional[List[str]]) -> List[Tuple[int, float]]:
        """
        应用过滤条件
        
        Args:
            doc_scores: 文档分数列表，格式为 [(doc_id, score), ...]
            doc_type: 文档类型过滤
            tags: 标签过滤
            
        Returns:
            过滤后的文档分数列表
        """
        if not doc_type and not tags:
            return doc_scores
        
        filtered = []
        
        for doc_id, score in doc_scores:
            doc = SearchDocument.query.get(doc_id)
            
            if not doc:
                continue
            
            # 应用文档类型过滤
            if doc_type:
                if doc.doc_type != doc_type:
                    continue
            
            # 应用标签过滤
            if tags:
                doc_tags = set(doc.tags.split(',')) if doc.tags else set()
                query_tags = set(tags)
                
                # 检查文档是否包含所有查询标签
                if not query_tags.issubset(doc_tags):
                    continue
            
            filtered.append((doc_id, score))
        
        return filtered
    
    def _generate_search_result(self, document_id: int, score: float, 
                                 query_tokens: List[str]) -> Dict[str, Any]:
        """
        生成搜索结果项
        
        Args:
            document_id: 文档ID
            score: 相关性分数
            query_tokens: 查询词项列表
            
        Returns:
            包含搜索结果的字典
        """
        doc = SearchDocument.query.get(document_id)
        
        if not doc:
            return {}
        
        # 查找匹配字段
        matching_fields = self._find_matching_fields(document_id, query_tokens)
        
        # 生成摘要
        summary = self._generate_summary(doc.content, query_tokens)
        
        result = {
            'document_id': doc.id,
            'title': doc.title,
            'summary': summary,
            'doc_type': doc.doc_type,
            'tags': doc.tags.split(',') if doc.tags else [],
            'matching_fields': matching_fields,
            'score': score,
            'created_at': doc.created_at.isoformat() if doc.created_at else None,
            'updated_at': doc.updated_at.isoformat() if doc.updated_at else None
        }
        
        return result
    
    def _find_matching_fields(self, document_id: int, 
                               query_tokens: List[str]) -> List[str]:
        """
        查找文档中匹配的字段
        
        Args:
            document_id: 文档ID
            query_tokens: 查询词项列表
            
        Returns:
            匹配的字段列表
        """
        matching_fields = set()
        
        for query_token in query_tokens:
            term = SearchTerm.query.filter_by(term=query_token).first()
            
            if not term:
                continue
            
            index_entries = InvertedIndex.query.filter_by(
                term_id=term.id,
                document_id=document_id
            ).all()
            
            for entry in index_entries:
                matching_fields.add(entry.field_type)
        
        return list(matching_fields)
    
    def _generate_summary(self, content: str, query_tokens: List[str], 
                          max_length: int = 200) -> str:
        """
        生成搜索摘要
        
        策略：
        1. 查找查询词项在内容中的位置
        2. 提取包含这些词项的上下文
        3. 限制摘要长度
        
        Args:
            content: 文档内容
            query_tokens: 查询词项列表
            max_length: 摘要最大长度
            
        Returns:
            搜索摘要
        """
        if not content:
            return ""
        
        # 简单实现：查找第一个匹配的词项并提取上下文
        lower_content = content.lower()
        
        # 查找第一个匹配的词项
        match_pos = -1
        for token in query_tokens:
            pos = lower_content.find(token.lower())
            if pos != -1:
                match_pos = pos
                break
        
        if match_pos == -1:
            # 没有找到匹配，返回内容开头
            return content[:max_length] + ("..." if len(content) > max_length else "")
        
        # 提取上下文
        context_start = max(0, match_pos - 50)
        context_end = min(len(content), match_pos + 150)
        
        summary = content[context_start:context_end]
        
        # 添加省略号
        if context_start > 0:
            summary = "..." + summary
        if context_end < len(content):
            summary = summary + "..."
        
        return summary
    
    def get_document(self, document_id: int) -> Optional[Dict[str, Any]]:
        """
        获取单个文档详情
        
        Args:
            document_id: 文档ID
            
        Returns:
            文档详情字典
        """
        doc = SearchDocument.query.get(document_id)
        
        if not doc:
            return None
        
        return doc.to_dict()
    
    def search_stats(self) -> Dict[str, Any]:
        """
        获取搜索统计信息
        
        Returns:
            包含搜索统计信息的字典
        """
        return {
            'total_documents': SearchDocument.query.count(),
            'total_terms': SearchTerm.query.count(),
            'total_index_entries': InvertedIndex.query.count(),
            'field_weights': self.FIELD_WEIGHTS
        }


# 提供默认的检索器实例
default_searcher = SimpleSearcher()
