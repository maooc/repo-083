import json
from datetime import datetime
from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional, Tuple
from sqlalchemy.orm import Session

from app import db
from app.models import SearchDocument, SearchTerm, InvertedIndex, IndexJob
from app.services.tokenizer import Tokenizer, default_tokenizer


class Indexer(ABC):
    """
    索引器基类，定义通用接口
    
    为未来扩展预留空间：
    - 批量索引优化
    - 异步索引队列
    - 索引分片
    - 索引压缩
    - 权限索引
    """
    
    def __init__(self, tokenizer: Tokenizer = None):
        """
        初始化索引器
        
        Args:
            tokenizer: 分词器实例
        """
        self.tokenizer = tokenizer if tokenizer else default_tokenizer
    
    @abstractmethod
    def index_document(self, document: SearchDocument) -> Dict[str, Any]:
        """
        索引单个文档
        
        Args:
            document: 要索引的文档
            
        Returns:
            包含索引结果的字典
        """
        pass
    
    @abstractmethod
    def update_index(self, document: SearchDocument) -> Dict[str, Any]:
        """
        更新文档索引
        
        Args:
            document: 要更新的文档
            
        Returns:
            包含更新结果的字典
        """
        pass
    
    @abstractmethod
    def remove_from_index(self, document_id: int) -> Dict[str, Any]:
        """
        从索引中删除文档
        
        Args:
            document_id: 要删除的文档ID
            
        Returns:
            包含删除结果的字典
        """
        pass
    
    @abstractmethod
    def rebuild_index(self) -> Dict[str, Any]:
        """
        重建整个索引
        
        Returns:
            包含重建结果的字典
        """
        pass
    
    @abstractmethod
    def index_documents_batch(self, documents: List[SearchDocument]) -> Dict[str, Any]:
        """
        批量索引已存在的文档
        
        支持部分失败、事务边界控制和详细的结果统计
        
        Args:
            documents: 要索引的已存在文档列表
            
        Returns:
            包含批量索引结果的字典，包括：
            - success_count: 成功数量
            - failed_count: 失败数量
            - total_count: 总数量
            - results: 逐条处理结果
            - index_stats: 触发的索引统计摘要
        """
        pass
    
    @abstractmethod
    def import_documents_batch(self, documents_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        从原始数据批量导入文档
        
        处理完整的流程：验证 → 空标签去重 → 创建 SearchDocument → 保存到数据库 → 索引
        
        实现要点：
        1. 部分失败：每个文档独立处理，一个失败不影响其他
        2. 事务边界：每个文档的创建、保存、索引在独立事务中
        3. 空标签去重：自动过滤空字符串标签并去重
        4. 结果可观测性：记录每个文档的详细处理结果
        5. 统计摘要：返回触发的索引统计信息
        
        Args:
            documents_data: 原始文档数据列表，每个元素包含：
                - title: 文档标题（必填）
                - content: 文档正文（必填）
                - doc_type: 文档类型（可选）
                - tags: 标签列表（可选，支持空标签过滤和去重）
            
        Returns:
            包含批量导入结果的字典，包括：
            - success_count: 成功数量
            - failed_count: 失败数量
            - total_count: 总数量
            - results: 逐条处理结果
            - index_stats: 触发的索引统计摘要
        """
        pass


class SimpleIndexer(Indexer):
    """
    简单索引器实现
    
    实现核心的倒排索引构建、更新和删除功能
    """
    
    def __init__(self, tokenizer: Tokenizer = None, session: Session = None):
        """
        初始化简单索引器
        
        Args:
            tokenizer: 分词器实例
            session: 数据库会话（可选，用于测试）
        """
        super().__init__(tokenizer)
        self.session = session if session else db.session
    
    def index_document(self, document: SearchDocument) -> Dict[str, Any]:
        """
        索引单个文档
        
        流程：
        1. 对标题和正文分别分词
        2. 计算词项频率
        3. 创建或更新 SearchTerm 记录
        4. 创建 InvertedIndex 记录
        5. 更新词项统计信息
        
        Args:
            document: 要索引的文档
            
        Returns:
            包含索引结果的字典
        """
        result = {
            'document_id': document.id,
            'title_tokens': 0,
            'content_tokens': 0,
            'terms_added': 0,
            'status': 'success'
        }
        
        try:
            # 处理标题
            title_tokens = self.tokenizer.tokenize(document.title)
            result['title_tokens'] = len(title_tokens)
            
            # 处理正文
            content_tokens = self.tokenizer.tokenize(document.content)
            result['content_tokens'] = len(content_tokens)
            
            # 按字段类型和词项统计词频
            title_term_freq = self._calculate_term_frequencies(title_tokens)
            content_term_freq = self._calculate_term_frequencies(content_tokens)
            
            # 处理标题字段的索引
            for term, positions in title_term_freq.items():
                self._add_to_index(term, document.id, 'title', len(positions), positions)
                result['terms_added'] += 1
            
            # 处理正文字段的索引
            for term, positions in content_term_freq.items():
                self._add_to_index(term, document.id, 'content', len(positions), positions)
                result['terms_added'] += 1
            
            # 提交事务
            self.session.commit()
            
        except Exception as e:
            self.session.rollback()
            result['status'] = 'failed'
            result['error'] = str(e)
        
        return result
    
    def update_index(self, document: SearchDocument) -> Dict[str, Any]:
        """
        更新文档索引
        
        流程：
        1. 删除旧的索引条目
        2. 重新索引文档
        
        Args:
            document: 要更新的文档
            
        Returns:
            包含更新结果的字典
        """
        # 先删除旧索引
        remove_result = self.remove_from_index(document.id)
        
        if remove_result['status'] != 'success':
            return {
                'document_id': document.id,
                'status': 'failed',
                'error': f'Failed to remove old index: {remove_result.get("error", "Unknown error")}'
            }
        
        # 重新索引
        return self.index_document(document)
    
    def remove_from_index(self, document_id: int) -> Dict[str, Any]:
        """
        从索引中删除文档
        
        流程：
        1. 查找所有相关的倒排索引条目
        2. 更新相关词项的统计信息
        3. 删除倒排索引条目
        4. 如果词项不再有任何文档，删除词项
        
        Args:
            document_id: 要删除的文档ID
            
        Returns:
            包含删除结果的字典
        """
        result = {
            'document_id': document_id,
            'terms_removed': 0,
            'status': 'success'
        }
        
        try:
            # 查找所有相关的倒排索引条目
            index_entries = InvertedIndex.query.filter_by(document_id=document_id).all()
            
            # 按词项分组统计
            term_stats = {}
            for entry in index_entries:
                if entry.term_id not in term_stats:
                    term_stats[entry.term_id] = {
                        'document_count': 1,  # 每个词项在每个文档中只算一次
                        'total_occurrences': 0
                    }
                term_stats[entry.term_id]['total_occurrences'] += entry.occurrences
            
            # 更新词项统计信息
            for term_id, stats in term_stats.items():
                term = SearchTerm.query.get(term_id)
                if term:
                    term.document_count -= stats['document_count']
                    term.total_occurrences -= stats['total_occurrences']
                    
                    # 如果词项不再有任何文档，删除词项
                    if term.document_count <= 0:
                        self.session.delete(term)
            
            # 删除倒排索引条目
            for entry in index_entries:
                self.session.delete(entry)
                result['terms_removed'] += 1
            
            # 提交事务
            self.session.commit()
            
        except Exception as e:
            self.session.rollback()
            result['status'] = 'failed'
            result['error'] = str(e)
        
        return result
    
    def rebuild_index(self) -> Dict[str, Any]:
        """
        重建整个索引
        
        流程：
        1. 创建索引重建任务
        2. 清空现有索引
        3. 遍历所有文档并重新索引
        4. 更新任务状态
        
        Returns:
            包含重建结果的字典
        """
        result = {
            'status': 'success',
            'documents_indexed': 0,
            'total_terms': 0,
            'start_time': datetime.utcnow().isoformat(),
            'end_time': None
        }
        
        # 创建索引重建任务
        job = IndexJob(
            job_type='rebuild',
            status='running',
            started_at=datetime.utcnow()
        )
        self.session.add(job)
        self.session.commit()
        
        try:
            # 清空现有索引
            InvertedIndex.query.delete()
            SearchTerm.query.delete()
            self.session.commit()
            
            # 获取所有文档
            documents = SearchDocument.query.all()
            
            # 重新索引每个文档
            for doc in documents:
                index_result = self.index_document(doc)
                if index_result['status'] == 'success':
                    result['documents_indexed'] += 1
            
            # 统计总词项数
            result['total_terms'] = SearchTerm.query.count()
            
            # 更新任务状态
            job.status = 'completed'
            job.completed_at = datetime.utcnow()
            job.message = f'Successfully rebuilt index: {result["documents_indexed"]} documents, {result["total_terms"]} terms'
            
        except Exception as e:
            self.session.rollback()
            result['status'] = 'failed'
            result['error'] = str(e)
            
            # 更新任务状态
            job.status = 'failed'
            job.message = f'Failed to rebuild index: {str(e)}'
        
        # 提交任务状态更新
        self.session.commit()
        
        result['end_time'] = datetime.utcnow().isoformat()
        return result
    
    def _calculate_term_frequencies(self, tokens: List[Tuple[str, int]]) -> Dict[str, List[int]]:
        """
        计算词项频率和位置
        
        Args:
            tokens: 分词结果，格式为 [(词项, 位置), ...]
            
        Returns:
            词项到位置列表的映射
        """
        term_positions = {}
        for token, position in tokens:
            if token not in term_positions:
                term_positions[token] = []
            term_positions[token].append(position)
        return term_positions
    
    def _add_to_index(self, term: str, document_id: int, field_type: str, 
                       occurrences: int, positions: List[int]) -> None:
        """
        添加词项到倒排索引
        
        Args:
            term: 词项
            document_id: 文档ID
            field_type: 字段类型 ('title' 或 'content')
            occurrences: 出现次数
            positions: 位置列表
        """
        # 查找或创建词项
        search_term = SearchTerm.query.filter_by(term=term).first()
        
        if not search_term:
            search_term = SearchTerm(
                term=term,
                document_count=0,
                total_occurrences=0
            )
            self.session.add(search_term)
            self.session.flush()  # 获取ID
        
        # 检查是否已存在该词项、文档、字段的组合
        existing_index = InvertedIndex.query.filter_by(
            term_id=search_term.id,
            document_id=document_id,
            field_type=field_type
        ).first()
        
        if existing_index:
            # 更新现有索引条目
            # 先更新词项统计
            search_term.total_occurrences -= existing_index.occurrences
            
            # 更新索引条目
            existing_index.occurrences = occurrences
            existing_index.positions = json.dumps(positions)
        else:
            # 检查该词项是否已经在该文档的其他字段中出现过
            # 只有当这是该词项在该文档中第一次出现时，才增加 document_count
            existing_doc_entries = InvertedIndex.query.filter_by(
                term_id=search_term.id,
                document_id=document_id
            ).count()
            
            # 创建新的索引条目
            new_index = InvertedIndex(
                term_id=search_term.id,
                document_id=document_id,
                field_type=field_type,
                occurrences=occurrences,
                positions=json.dumps(positions)
            )
            self.session.add(new_index)
            
            # 如果之前没有其他条目，则这是该词项在该文档中第一次出现
            if existing_doc_entries == 0:
                search_term.document_count += 1
        
        # 更新总出现次数
        search_term.total_occurrences += occurrences
    
    def index_documents_batch(self, documents: List[SearchDocument]) -> Dict[str, Any]:
        """
        批量索引文档
        
        实现要点：
        1. 部分失败：每个文档独立处理，一个失败不影响其他
        2. 事务边界：每个文档在独立事务中处理
        3. 结果可观测性：记录每个文档的详细处理结果
        4. 统计摘要：返回触发的索引统计信息
        
        Args:
            documents: 要索引的文档列表
            
        Returns:
            包含批量索引结果的字典
        """
        from datetime import datetime
        
        result = {
            'total_count': len(documents),
            'success_count': 0,
            'failed_count': 0,
            'start_time': datetime.utcnow().isoformat(),
            'end_time': None,
            'results': [],
            'index_stats': None
        }
        
        for idx, document in enumerate(documents):
            doc_result = {
                'index': idx,
                'document_id': document.id,
                'title': document.title[:50] + '...' if len(document.title) > 50 else document.title,
                'status': 'pending'
            }
            
            try:
                # 每个文档在独立的事务中处理
                index_result = self.index_document(document)
                
                if index_result['status'] == 'success':
                    doc_result['status'] = 'success'
                    doc_result['index_result'] = index_result
                    result['success_count'] += 1
                else:
                    doc_result['status'] = 'failed'
                    doc_result['error'] = index_result.get('error', 'Unknown error')
                    result['failed_count'] += 1
                    
            except Exception as e:
                # 捕获异常，确保单个文档失败不影响整个批量
                self.session.rollback()
                doc_result['status'] = 'failed'
                doc_result['error'] = str(e)
                result['failed_count'] += 1
            
            result['results'].append(doc_result)
        
        # 获取索引统计摘要
        try:
            result['index_stats'] = self.get_index_stats()
        except Exception as e:
            result['index_stats'] = {'error': f'Failed to get index stats: {str(e)}'}
        
        result['end_time'] = datetime.utcnow().isoformat()
        
        return result
    
    def import_documents_batch(self, documents_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        从原始数据批量导入文档
        
        处理完整的流程：验证 → 空标签去重 → 创建 SearchDocument → 保存到数据库 → 索引
        
        每个文档在独立事务中处理，确保部分失败时成功的文档保留。
        """
        from datetime import datetime
        
        result = {
            'total_count': len(documents_data),
            'success_count': 0,
            'failed_count': 0,
            'start_time': datetime.utcnow().isoformat(),
            'end_time': None,
            'results': [],
            'index_stats': None
        }
        
        for idx, doc_data in enumerate(documents_data):
            doc_result = {
                'index': idx,
                'title': None,
                'status': 'pending'
            }
            
            try:
                # 1. 验证必填字段
                if not doc_data or 'title' not in doc_data or 'content' not in doc_data:
                    doc_result['status'] = 'failed'
                    doc_result['error'] = 'Title and content are required'
                    doc_result['title'] = doc_data.get('title', 'N/A')[:50] if doc_data else 'N/A'
                    result['failed_count'] += 1
                    result['results'].append(doc_result)
                    continue
                
                # 提取标题用于结果显示
                title = doc_data['title']
                doc_result['title'] = title[:50] + '...' if len(title) > 50 else title
                
                # 2. 处理空标签去重
                processed_tags = self._process_tags(doc_data.get('tags'))
                
                # 3. 创建 SearchDocument 对象
                document = SearchDocument(
                    title=title,
                    content=doc_data['content'],
                    doc_type=doc_data.get('doc_type'),
                    tags=processed_tags
                )
                
                # 4. 保存文档到数据库（独立事务）
                try:
                    self.session.add(document)
                    self.session.flush()  # 获取 ID
                    
                    # 5. 索引文档
                    index_result = self.index_document(document)
                    
                    if index_result['status'] == 'success':
                        self.session.commit()
                        doc_result['status'] = 'success'
                        doc_result['document_id'] = document.id
                        doc_result['index_result'] = index_result
                        result['success_count'] += 1
                    else:
                        self.session.rollback()
                        doc_result['status'] = 'failed'
                        doc_result['error'] = index_result.get('error', 'Indexing failed')
                        result['failed_count'] += 1
                        
                except Exception as e:
                    self.session.rollback()
                    doc_result['status'] = 'failed'
                    doc_result['error'] = str(e)
                    result['failed_count'] += 1
                    
            except Exception as e:
                # 捕获任何意外异常
                doc_result['status'] = 'failed'
                doc_result['error'] = str(e)
                if not doc_result.get('title'):
                    doc_result['title'] = doc_data.get('title', 'N/A')[:50] if doc_data else 'N/A'
                result['failed_count'] += 1
            
            result['results'].append(doc_result)
        
        # 获取索引统计摘要
        try:
            result['index_stats'] = self.get_index_stats()
        except Exception as e:
            result['index_stats'] = {'error': f'Failed to get index stats: {str(e)}'}
        
        result['end_time'] = datetime.utcnow().isoformat()
        
        return result
    
    def _process_tags(self, tags_input) -> Optional[str]:
        """
        处理标签输入：过滤空标签、去重、转换为逗号分隔字符串
        
        Args:
            tags_input: 可以是列表或 None/空值
            
        Returns:
            处理后的标签字符串（逗号分隔），如果没有有效标签则返回 None
        """
        if not tags_input:
            return None
        
        if not isinstance(tags_input, list):
            # 如果不是列表，尝试转换或返回 None
            return None
        
        # 过滤空标签、去除空白、去重
        processed_tags = set()
        for tag in tags_input:
            if isinstance(tag, str):
                stripped_tag = tag.strip()
                if stripped_tag:  # 只保留非空标签
                    processed_tags.add(stripped_tag.lower())  # 统一小写
        
        if not processed_tags:
            return None
        
        # 转换为逗号分隔字符串
        return ','.join(sorted(processed_tags))
    
    def get_index_stats(self) -> Dict[str, Any]:
        """
        获取索引统计信息
        
        Returns:
            包含索引统计信息的字典
        """
        total_documents = SearchDocument.query.count()
        total_terms = SearchTerm.query.count()
        total_index_entries = InvertedIndex.query.count()
        
        doc_type_stats = self._get_doc_type_stats()
        tag_stats = self._get_tag_stats()
        index_summary = self._get_index_summary(total_documents, total_terms)
        
        return {
            'total_documents': total_documents,
            'total_terms': total_terms,
            'total_index_entries': total_index_entries,
            'pending_jobs': IndexJob.query.filter_by(status='pending').count(),
            'running_jobs': IndexJob.query.filter_by(status='running').count(),
            'by_doc_type': doc_type_stats,
            'by_tags': tag_stats,
            'index_summary': index_summary
        }
    
    def _get_doc_type_stats(self) -> Dict[str, int]:
        """
        按 doc_type 统计文档数量
        
        Returns:
            字典，键为 doc_type，值为文档数量
        """
        from sqlalchemy import func
        
        results = db.session.query(
            SearchDocument.doc_type,
            func.count(SearchDocument.id).label('count')
        ).group_by(SearchDocument.doc_type).all()
        
        stats = {}
        for doc_type, count in results:
            key = doc_type if doc_type else 'unknown'
            stats[key] = count
        
        return stats
    
    def _get_tag_stats(self, top_n: int = 20) -> List[Dict[str, Any]]:
        """
        统计标签的热门分布
        
        处理逻辑：
        1. 解析逗号分隔的标签字符串
        2. 忽略空标签
        3. 统一转换为小写（大小写一致性）
        4. 去除文档内的重复标签
        5. 统计所有文档中的标签出现频次
        
        Args:
            top_n: 返回前 N 个热门标签，默认 20
            
        Returns:
            列表，每个元素包含标签名、出现次数和占比
        """
        from collections import defaultdict
        
        tag_counts = defaultdict(int)
        total_documents_with_tags = 0
        
        all_documents = SearchDocument.query.all()
        
        for doc in all_documents:
            if not doc.tags:
                continue
            
            tags_str = doc.tags.strip()
            if not tags_str:
                continue
            
            raw_tags = [t.strip() for t in tags_str.split(',')]
            
            unique_tags = set()
            for tag in raw_tags:
                if tag:
                    normalized_tag = tag.lower()
                    unique_tags.add(normalized_tag)
            
            if unique_tags:
                total_documents_with_tags += 1
                for tag in unique_tags:
                    tag_counts[tag] += 1
        
        sorted_tags = sorted(tag_counts.items(), key=lambda x: x[1], reverse=True)
        
        result = []
        for tag, count in sorted_tags[:top_n]:
            percentage = (count / total_documents_with_tags * 100) if total_documents_with_tags > 0 else 0
            result.append({
                'tag': tag,
                'count': count,
                'percentage': round(percentage, 2)
            })
        
        return result
    
    def _get_index_summary(self, total_documents: int, total_terms: int) -> Dict[str, Any]:
        """
        生成索引词项数量和文档数量之间的摘要信息
        
        Args:
            total_documents: 总文档数
            total_terms: 总词项数
            
        Returns:
            包含摘要信息的字典
        """
        from sqlalchemy import func
        
        avg_terms_per_doc = 0.0
        avg_docs_per_term = 0.0
        
        if total_documents > 0 and total_terms > 0:
            avg_terms_per_doc = total_index_entries = InvertedIndex.query.count()
            avg_terms_per_doc = total_index_entries / total_documents if total_documents > 0 else 0
        
        if total_terms > 0:
            total_doc_occurrences = db.session.query(
                func.sum(SearchTerm.document_count)
            ).scalar() or 0
            avg_docs_per_term = total_doc_occurrences / total_terms if total_terms > 0 else 0
        
        terms_by_document_count = []
        if total_terms > 0:
            terms_by_document_count = db.session.query(
                SearchTerm.document_count,
                func.count(SearchTerm.id).label('term_count')
            ).group_by(SearchTerm.document_count).order_by(SearchTerm.document_count).all()
        
        return {
            'avg_terms_per_document': round(avg_terms_per_doc, 2),
            'avg_documents_per_term': round(avg_docs_per_term, 2),
            'total_documents': total_documents,
            'total_terms': total_terms,
            'terms_distribution': [
                {'document_count': dc, 'term_count': tc}
                for dc, tc in terms_by_document_count
            ]
        }


# 提供默认的索引器实例
default_indexer = SimpleIndexer()
