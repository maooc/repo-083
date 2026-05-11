import pytest
from app import db
from app.models import SearchDocument, SearchTerm, InvertedIndex
from app.services.searcher import SimpleSearcher, default_searcher
from app.services.indexer import default_indexer


class TestSimpleSearcher:
    """测试检索器"""
    
    def test_basic_search(self, app, test_documents):
        """测试基本搜索功能"""
        with app.app_context():
            # 先索引文档
            for doc_id in test_documents:
                doc = SearchDocument.query.get(doc_id)
                default_indexer.index_document(doc)
            
            # 搜索 'python'
            result = default_searcher.search(query='python')
            
            # 检查搜索结果
            assert result['query'] == 'python'
            assert result['total'] > 0
            assert len(result['results']) > 0
            
            # 检查结果格式
            for doc_result in result['results']:
                assert 'document_id' in doc_result
                assert 'title' in doc_result
                assert 'summary' in doc_result
                assert 'matching_fields' in doc_result
                assert 'score' in doc_result
                assert 'doc_type' in doc_result
                assert 'tags' in doc_result
    
    def test_search_ranking(self, app):
        """测试搜索排序功能"""
        with app.app_context():
            # 创建测试文档
            # 文档1：标题包含 'python'，正文也包含多次
            doc1 = SearchDocument(
                title='Python 编程入门',
                content='Python 是一种简单易学的编程语言。Python 广泛用于数据科学。',
                doc_type='tutorial',
                tags='python,programming'
            )
            
            # 文档2：标题包含 'python'，正文包含一次
            doc2 = SearchDocument(
                title='Python 数据科学',
                content='数据科学是一个有趣的领域。',
                doc_type='guide',
                tags='python,data-science'
            )
            
            # 文档3：只在正文包含 'python'
            doc3 = SearchDocument(
                title='编程指南',
                content='学习编程可以使用 Python 或 Java。',
                doc_type='tutorial',
                tags='programming'
            )
            
            db.session.add_all([doc1, doc2, doc3])
            db.session.commit()
            
            # 索引文档
            for doc in [doc1, doc2, doc3]:
                default_indexer.index_document(doc)
            
            # 搜索 'python'
            result = default_searcher.search(query='python')
            
            # 应该返回3个文档
            assert result['total'] == 3
            
            # 检查排序：文档1应该得分最高（标题+多次正文）
            # 文档2次之（标题+一次正文）
            # 文档3最低（只正文）
            scores = [r['score'] for r in result['results']]
            
            # 分数应该按降序排列
            assert scores[0] > scores[1] > scores[2]
            
            # 文档1应该排在第一位
            assert result['results'][0]['document_id'] == doc1.id
    
    def test_search_by_doc_type(self, app, test_documents):
        """测试按文档类型过滤"""
        with app.app_context():
            # 先索引文档
            for doc_id in test_documents:
                doc = SearchDocument.query.get(doc_id)
                default_indexer.index_document(doc)
            
            # 搜索 'python' 并按 doc_type='tutorial' 过滤
            result = default_searcher.search(query='python', doc_type='tutorial')
            
            # 检查结果
            assert result['total'] > 0
            assert result['doc_type_filter'] == 'tutorial'
            
            # 所有结果都应该是 tutorial 类型
            for doc_result in result['results']:
                assert doc_result['doc_type'] == 'tutorial'
    
    def test_search_by_tags(self, app, test_documents):
        """测试按标签过滤"""
        with app.app_context():
            # 先索引文档
            for doc_id in test_documents:
                doc = SearchDocument.query.get(doc_id)
                default_indexer.index_document(doc)
            
            # 搜索 'python' 并按 tags='machine-learning' 过滤
            result = default_searcher.search(query='python', tags=['machine-learning'])
            
            # 检查结果
            assert result['total'] > 0
            assert result['tags_filter'] == ['machine-learning']
            
            # 所有结果都应该包含 'machine-learning' 标签
            for doc_result in result['results']:
                assert 'machine-learning' in doc_result['tags']
    
    def test_search_pagination(self, app, test_documents):
        """测试搜索分页"""
        with app.app_context():
            # 先索引文档
            for doc_id in test_documents:
                doc = SearchDocument.query.get(doc_id)
                default_indexer.index_document(doc)
            
            # 搜索 'python'，获取第1页
            result1 = default_searcher.search(query='python', limit=2, offset=0)
            
            # 搜索 'python'，获取第2页
            result2 = default_searcher.search(query='python', limit=2, offset=2)
            
            # 检查分页
            assert result1['limit'] == 2
            assert result1['offset'] == 0
            
            assert result2['limit'] == 2
            assert result2['offset'] == 2
            
            # 两页的结果应该不同
            doc_ids1 = [r['document_id'] for r in result1['results']]
            doc_ids2 = [r['document_id'] for r in result2['results']]
            
            # 不应该有重叠的文档ID
            assert len(set(doc_ids1) & set(doc_ids2)) == 0
    
    def test_search_result_summary(self, app):
        """测试搜索结果摘要"""
        with app.app_context():
            # 创建文档
            doc = SearchDocument(
                title='Python 编程入门',
                content='这是一个关于 Python 编程的详细指南。Python 是一种简单易学的编程语言，'
                        '广泛用于数据科学、Web 开发等多个领域。学习 Python 编程是现代开发者的必备技能。',
                doc_type='tutorial',
                tags='python,programming'
            )
            db.session.add(doc)
            db.session.commit()
            
            # 索引文档
            default_indexer.index_document(doc)
            
            # 搜索 'python'
            result = default_searcher.search(query='python')
            
            # 检查摘要
            assert len(result['results']) == 1
            summary = result['results'][0]['summary']
            
            # 摘要应该包含 'python'
            assert 'python' in summary.lower()
            
            # 摘要长度应该有限制
            assert len(summary) <= 300  # 包含省略号
    
    def test_matching_fields(self, app):
        """测试匹配字段识别"""
        with app.app_context():
            # 创建文档
            doc = SearchDocument(
                title='Python 编程入门',
                content='数据科学是一个有趣的领域。',
                doc_type='tutorial',
                tags='python,programming'
            )
            db.session.add(doc)
            db.session.commit()
            
            # 索引文档
            default_indexer.index_document(doc)
            
            # 搜索 'python' - 只在标题中出现
            result = default_searcher.search(query='python')
            
            assert len(result['results']) == 1
            assert 'title' in result['results'][0]['matching_fields']
            assert 'content' not in result['results'][0]['matching_fields']
            
            # 搜索 '数据' - 只在正文中出现
            result = default_searcher.search(query='数据')
            
            assert len(result['results']) == 1
            assert 'content' in result['results'][0]['matching_fields']
            assert 'title' not in result['results'][0]['matching_fields']
    
    def test_get_document(self, app, test_documents):
        """测试获取单个文档"""
        with app.app_context():
            # 获取第一个文档
            doc_id = test_documents[0]
            
            # 通过检索器获取文档
            doc_dict = default_searcher.get_document(doc_id)
            
            # 检查文档信息
            assert doc_dict is not None
            assert doc_dict['id'] == doc_id
            assert 'title' in doc_dict
            assert 'content' in doc_dict
            assert 'tags' in doc_dict
    
    def test_search_stats(self, app, test_documents):
        """测试获取搜索统计信息"""
        with app.app_context():
            # 先索引文档
            for doc_id in test_documents:
                doc = SearchDocument.query.get(doc_id)
                default_indexer.index_document(doc)
            
            # 获取统计信息
            stats = default_searcher.search_stats()
            
            # 检查统计信息
            assert stats['total_documents'] == len(test_documents)
            assert stats['total_terms'] > 0
            assert stats['total_index_entries'] > 0
            assert 'field_weights' in stats


class TestSearcherEdgeCases:
    """测试检索器边界情况"""
    
    def test_empty_query(self, app):
        """测试空查询"""
        with app.app_context():
            # 搜索空字符串
            result = default_searcher.search(query='')
            
            # 应该返回空结果
            assert result['total'] == 0
            assert len(result['results']) == 0
            
            # 搜索只包含空格的查询
            result = default_searcher.search(query='   ')
            
            assert result['total'] == 0
            assert len(result['results']) == 0
    
    def test_nonexistent_term(self, app, test_documents):
        """测试搜索不存在的词项"""
        with app.app_context():
            # 先索引文档
            for doc_id in test_documents:
                doc = SearchDocument.query.get(doc_id)
                default_indexer.index_document(doc)
            
            # 搜索不存在的词项
            result = default_searcher.search(query='xyzabc123nonexistent')
            
            # 应该返回空结果
            assert result['total'] == 0
            assert len(result['results']) == 0
    
    def test_combined_filters(self, app, test_documents):
        """测试组合过滤条件"""
        with app.app_context():
            # 先索引文档
            for doc_id in test_documents:
                doc = SearchDocument.query.get(doc_id)
                default_indexer.index_document(doc)
            
            # 同时按文档类型和标签过滤
            result = default_searcher.search(
                query='python',
                doc_type='guide',
                tags=['machine-learning']
            )
            
            # 检查结果
            assert result['total'] > 0
            
            # 所有结果都应该满足两个过滤条件
            for doc_result in result['results']:
                assert doc_result['doc_type'] == 'guide'
                assert 'machine-learning' in doc_result['tags']
    
    def test_score_document(self, app):
        """测试文档评分"""
        with app.app_context():
            # 创建文档
            doc = SearchDocument(
                title='Python Python Python',
                content='Python is great. Python is powerful.',
                doc_type='test',
                tags='python'
            )
            db.session.add(doc)
            db.session.commit()
            
            # 索引文档
            default_indexer.index_document(doc)
            
            # 测试评分
            score = default_searcher.score_document(doc.id, ['python'])
            
            # 应该有正分
            assert score > 0
            
            # 测试不存在的词项
            score_zero = default_searcher.score_document(doc.id, ['nonexistent'])
            assert score_zero == 0
            
            # 测试空查询词项
            score_empty = default_searcher.score_document(doc.id, [])
            assert score_empty == 0
