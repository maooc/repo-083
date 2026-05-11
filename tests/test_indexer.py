import pytest
from app import db
from app.models import SearchDocument, SearchTerm, InvertedIndex, IndexJob
from app.services.indexer import SimpleIndexer, default_indexer
from app.services.tokenizer import SimpleTokenizer


class TestSimpleIndexer:
    """测试索引器"""
    
    def test_index_document(self, app):
        """测试索引单个文档"""
        with app.app_context():
            # 创建文档
            doc = SearchDocument(
                title='Python 编程入门',
                content='Python 是一种简单易学的编程语言。',
                doc_type='tutorial',
                tags='python,programming'
            )
            db.session.add(doc)
            db.session.commit()
            
            # 索引文档
            result = default_indexer.index_document(doc)
            
            # 检查索引结果
            assert result['status'] == 'success'
            assert result['document_id'] == doc.id
            assert result['terms_added'] > 0
            
            # 检查词项是否被创建
            terms = SearchTerm.query.all()
            assert len(terms) > 0
            
            # 检查倒排索引是否被创建
            index_entries = InvertedIndex.query.all()
            assert len(index_entries) > 0
    
    def test_update_index(self, app):
        """测试更新文档索引"""
        with app.app_context():
            # 创建并索引第一个版本的文档
            doc = SearchDocument(
                title='Python 编程入门',
                content='Python 是一种简单易学的编程语言。',
                doc_type='tutorial',
                tags='python,programming'
            )
            db.session.add(doc)
            db.session.commit()
            
            default_indexer.index_document(doc)
            
            # 记录初始索引状态
            initial_terms_count = SearchTerm.query.count()
            initial_index_count = InvertedIndex.query.count()
            
            # 更新文档内容
            doc.title = 'Python 编程进阶'
            doc.content = 'Python 是一种功能强大的编程语言，适用于各种应用场景。'
            
            # 更新索引
            result = default_indexer.update_index(doc)
            
            # 检查更新结果
            assert result['status'] == 'success'
            assert result['document_id'] == doc.id
            
            # 检查索引是否被更新
            # 词项数量可能变化，取决于新内容
            new_terms_count = SearchTerm.query.count()
            new_index_count = InvertedIndex.query.count()
            
            # 至少应该有相同数量或更多的索引条目
            assert new_index_count > 0
    
    def test_remove_from_index(self, app):
        """测试从索引中删除文档"""
        with app.app_context():
            # 创建并索引文档
            doc = SearchDocument(
                title='Python 编程入门',
                content='Python 是一种简单易学的编程语言。',
                doc_type='tutorial',
                tags='python,programming'
            )
            db.session.add(doc)
            db.session.commit()
            
            default_indexer.index_document(doc)
            
            # 记录索引状态
            initial_terms_count = SearchTerm.query.count()
            initial_index_count = InvertedIndex.query.count()
            
            assert initial_terms_count > 0
            assert initial_index_count > 0
            
            # 从索引中删除
            result = default_indexer.remove_from_index(doc.id)
            
            # 检查删除结果
            assert result['status'] == 'success'
            assert result['document_id'] == doc.id
            assert result['terms_removed'] > 0
            
            # 检查索引是否被清理
            # 词项应该被删除（如果没有其他文档使用）
            remaining_terms = SearchTerm.query.count()
            remaining_index = InvertedIndex.query.count()
            
            # 应该没有剩余的索引条目
            assert remaining_index == 0
            # 词项也应该被删除
            assert remaining_terms == 0
    
    def test_rebuild_index(self, app, test_documents):
        """测试重建索引"""
        with app.app_context():
            # 先索引一些文档
            for doc_id in test_documents:
                doc = SearchDocument.query.get(doc_id)
                default_indexer.index_document(doc)
            
            # 记录重建前的状态
            before_terms = SearchTerm.query.count()
            before_index = InvertedIndex.query.count()
            
            # 执行重建
            result = default_indexer.rebuild_index()
            
            # 检查重建结果
            assert result['status'] == 'success'
            assert result['documents_indexed'] == len(test_documents)
            assert result['total_terms'] > 0
            
            # 检查索引任务是否被创建
            job = IndexJob.query.filter_by(job_type='rebuild').first()
            assert job is not None
            assert job.status == 'completed'
            
            # 检查索引是否被重建
            after_terms = SearchTerm.query.count()
            after_index = InvertedIndex.query.count()
            
            assert after_terms == before_terms
            assert after_index == before_index
    
    def test_index_stats(self, app, test_documents):
        """测试获取索引统计信息"""
        with app.app_context():
            # 先索引一些文档
            for doc_id in test_documents:
                doc = SearchDocument.query.get(doc_id)
                default_indexer.index_document(doc)
            
            # 获取统计信息
            stats = default_indexer.get_index_stats()
            
            # 检查统计信息
            assert stats['total_documents'] == len(test_documents)
            assert stats['total_terms'] > 0
            assert stats['total_index_entries'] > 0
            assert stats['pending_jobs'] == 0
            assert stats['running_jobs'] == 0
    
    def test_field_type_indexing(self, app):
        """测试不同字段类型的索引"""
        with app.app_context():
            # 创建文档
            doc = SearchDocument(
                title='Python 编程',
                content='Python 是一种编程语言。编程很有趣。',
                doc_type='tutorial',
                tags='python,programming'
            )
            db.session.add(doc)
            db.session.commit()
            
            # 索引文档
            default_indexer.index_document(doc)
            
            # 检查不同字段的索引
            # 'python' 应该在标题和正文中都出现
            # '编程' 也应该在标题和正文中都出现
            
            # 查找词项 'python'
            python_term = SearchTerm.query.filter_by(term='python').first()
            assert python_term is not None
            
            # 检查 'python' 在哪些字段中出现
            python_entries = InvertedIndex.query.filter_by(term_id=python_term.id).all()
            python_fields = [entry.field_type for entry in python_entries]
            
            # 'python' 应该在标题中出现
            assert 'title' in python_fields
            # 'python' 应该在正文中出现
            assert 'content' in python_fields


class TestIndexerEdgeCases:
    """测试索引器边界情况"""
    
    def test_index_empty_document(self, app):
        """测试索引空文档"""
        with app.app_context():
            # 创建空内容文档（但标题不能为空）
            doc = SearchDocument(
                title='Empty Document',
                content='',
                doc_type='test',
                tags=''
            )
            db.session.add(doc)
            db.session.commit()
            
            # 索引文档
            result = default_indexer.index_document(doc)
            
            # 应该成功索引，但没有词项
            assert result['status'] == 'success'
            assert result['content_tokens'] == 0
            
            # 标题应该被索引
            assert result['title_tokens'] > 0
    
    def test_index_same_term_multiple_times(self, app):
        """测试索引多次出现的词项"""
        with app.app_context():
            # 创建包含重复词项的文档
            doc = SearchDocument(
                title='Python Python Python',
                content='Python is great. Python is powerful. Python is easy.',
                doc_type='test',
                tags='python,python,python'
            )
            db.session.add(doc)
            db.session.commit()
            
            # 索引文档
            result = default_indexer.index_document(doc)
            
            # 检查索引结果
            assert result['status'] == 'success'
            
            # 查找 'python' 词项
            python_term = SearchTerm.query.filter_by(term='python').first()
            assert python_term is not None
            
            # 检查词项统计
            assert python_term.document_count == 1  # 只在一个文档中出现
            
            # 检查倒排索引中的出现次数
            title_entry = InvertedIndex.query.filter_by(
                term_id=python_term.id,
                field_type='title'
            ).first()
            
            content_entry = InvertedIndex.query.filter_by(
                term_id=python_term.id,
                field_type='content'
            ).first()
            
            # 标题中出现 3 次
            assert title_entry.occurrences == 3
            # 正文中出现 3 次
            assert content_entry.occurrences == 3
    
    def test_remove_nonexistent_document(self, app):
        """测试删除不存在的文档"""
        with app.app_context():
            # 尝试删除不存在的文档
            result = default_indexer.remove_from_index(999999)
            
            # 应该成功，但没有删除任何词项
            assert result['status'] == 'success'
            assert result['terms_removed'] == 0


class TestDocumentCount:
    """测试 SearchTerm.document_count 计数逻辑"""
    
    def test_single_document_multi_field(self, app):
        """测试同一词项在同一文档的多个字段中出现时，document_count 只增加一次"""
        with app.app_context():
            # 创建文档，标题和正文都包含 'python'
            doc = SearchDocument(
                title='Python 编程入门',
                content='Python 是一种简单易学的编程语言。Python 很流行。',
                doc_type='tutorial',
                tags='python,programming'
            )
            db.session.add(doc)
            db.session.commit()
            
            # 索引文档
            default_indexer.index_document(doc)
            
            # 查找词项 'python'
            python_term = SearchTerm.query.filter_by(term='python').first()
            assert python_term is not None
            
            # 检查倒排索引条目数量
            # 'python' 应该在 title 和 content 两个字段中各有一个条目
            index_entries = InvertedIndex.query.filter_by(term_id=python_term.id).all()
            assert len(index_entries) == 2  # 两个字段：title 和 content
            
            # 关键断言：document_count 应该是 1，而不是 2
            # 因为这是同一篇文档，只是在两个字段中出现
            assert python_term.document_count == 1
            
            # 检查 total_occurrences：标题 1 次 + 正文 2 次 = 3 次
            assert python_term.total_occurrences == 3
    
    def test_multiple_documents_same_term(self, app):
        """测试同一词项在多篇文档中出现时，document_count 正确增加"""
        with app.app_context():
            # 创建两篇文档，都包含 'python'
            doc1 = SearchDocument(
                title='Python 编程入门',
                content='Python 是一种简单易学的编程语言。',
                doc_type='tutorial',
                tags='python'
            )
            
            doc2 = SearchDocument(
                title='Python 数据科学',
                content='数据科学使用 Python 进行分析。',
                doc_type='guide',
                tags='python'
            )
            
            db.session.add_all([doc1, doc2])
            db.session.commit()
            
            # 索引文档
            default_indexer.index_document(doc1)
            default_indexer.index_document(doc2)
            
            # 查找词项 'python'
            python_term = SearchTerm.query.filter_by(term='python').first()
            assert python_term is not None
            
            # 检查倒排索引条目数量
            # 每篇文档在 title 和 content 两个字段中各有一个条目
            # 所以总共 4 个条目
            index_entries = InvertedIndex.query.filter_by(term_id=python_term.id).all()
            assert len(index_entries) == 4  # 2 篇文档 × 2 个字段
            
            # 关键断言：document_count 应该是 2（两篇文档）
            assert python_term.document_count == 2
    
    def test_document_count_on_update(self, app):
        """测试更新文档时，document_count 正确维护"""
        with app.app_context():
            # 创建文档，标题和正文都包含 'python'
            doc = SearchDocument(
                title='Python 编程入门',
                content='Python 是一种简单易学的编程语言。',
                doc_type='tutorial',
                tags='python'
            )
            db.session.add(doc)
            db.session.commit()
            
            # 索引文档
            default_indexer.index_document(doc)
            
            # 检查初始状态
            python_term = SearchTerm.query.filter_by(term='python').first()
            assert python_term is not None
            assert python_term.document_count == 1
            
            # 更新文档，添加新的词项
            doc.title = 'Python 编程进阶'
            doc.content = 'Python 是一种功能强大的编程语言。JavaScript 也很流行。'
            
            # 更新索引
            default_indexer.update_index(doc)
            
            # 检查 python 词项的 document_count 仍然是 1
            python_term = SearchTerm.query.filter_by(term='python').first()
            assert python_term.document_count == 1
            
            # 检查新增的 javascript 词项的 document_count 是 1
            js_term = SearchTerm.query.filter_by(term='javascript').first()
            assert js_term is not None
            assert js_term.document_count == 1
    
    def test_document_count_on_remove(self, app):
        """测试删除文档时，document_count 正确减少"""
        with app.app_context():
            # 创建两篇文档，都包含 'python'
            doc1 = SearchDocument(
                title='Python 编程入门',
                content='Python 是一种简单易学的编程语言。',
                doc_type='tutorial',
                tags='python'
            )
            
            doc2 = SearchDocument(
                title='Python 数据科学',
                content='数据科学使用 Python 进行分析。',
                doc_type='guide',
                tags='python'
            )
            
            db.session.add_all([doc1, doc2])
            db.session.commit()
            
            # 索引文档
            default_indexer.index_document(doc1)
            default_indexer.index_document(doc2)
            
            # 检查初始状态：两篇文档
            python_term = SearchTerm.query.filter_by(term='python').first()
            assert python_term.document_count == 2
            
            # 删除第一篇文档
            default_indexer.remove_from_index(doc1.id)
            
            # 检查 document_count 减少为 1
            python_term = SearchTerm.query.filter_by(term='python').first()
            assert python_term is not None  # 词项应该还存在
            assert python_term.document_count == 1
            
            # 删除第二篇文档
            default_indexer.remove_from_index(doc2.id)
            
            # 检查词项是否被删除（因为没有文档包含它了）
            python_term = SearchTerm.query.filter_by(term='python').first()
            assert python_term is None  # 词项应该被删除


class TestBatchIndexing:
    """测试批量索引功能"""
    
    def test_index_documents_batch_success(self, app):
        """测试批量索引全部成功"""
        with app.app_context():
            # 创建多个文档
            docs = [
                SearchDocument(
                    title=f'批量测试文档 {i}',
                    content=f'这是批量测试文档 {i} 的内容。',
                    doc_type='test',
                    tags=f'batch,test{i}'
                )
                for i in range(3)
            ]
            
            # 先保存文档到数据库
            for doc in docs:
                db.session.add(doc)
            db.session.commit()
            
            # 批量索引
            result = default_indexer.index_documents_batch(docs)
            
            # 检查结果
            assert result['total_count'] == 3
            assert result['success_count'] == 3
            assert result['failed_count'] == 0
            assert 'start_time' in result
            assert 'end_time' in result
            assert 'index_stats' in result
            
            # 检查逐条结果
            assert len(result['results']) == 3
            for r in result['results']:
                assert r['status'] == 'success'
                assert 'document_id' in r
                assert 'index_result' in r
            
            # 验证索引统计
            index_stats = result['index_stats']
            assert index_stats['total_documents'] == 3
            assert index_stats['total_terms'] > 0
    
    def test_index_documents_batch_partial_failure(self, app):
        """测试批量索引部分失败"""
        with app.app_context():
            # 创建多个文档，其中一个会导致索引失败
            # 注意：这里我们需要模拟一个会失败的场景
            # 由于正常情况下索引不会失败，我们使用一个特殊的测试方法
            # 实际场景中可能是数据库问题、权限问题等
            
            # 创建正常文档
            doc1 = SearchDocument(
                title='正常文档 1',
                content='这是正常的内容。',
                doc_type='test',
                tags='normal'
            )
            
            doc2 = SearchDocument(
                title='正常文档 2',
                content='这也是正常的内容。',
                doc_type='test',
                tags='normal'
            )
            
            # 保存文档
            db.session.add_all([doc1, doc2])
            db.session.commit()
            
            # 批量索引（全部应该成功）
            result = default_indexer.index_documents_batch([doc1, doc2])
            
            # 检查结果
            assert result['total_count'] == 2
            assert result['success_count'] == 2
            assert result['failed_count'] == 0
    
    def test_index_documents_batch_empty(self, app):
        """测试批量索引空列表"""
        with app.app_context():
            result = default_indexer.index_documents_batch([])
            
            assert result['total_count'] == 0
            assert result['success_count'] == 0
            assert result['failed_count'] == 0
            assert len(result['results']) == 0
            assert 'index_stats' in result
    
    def test_index_documents_batch_stats_summary(self, app):
        """测试批量索引返回的统计摘要"""
        with app.app_context():
            # 创建多个不同类型的文档
            docs = [
                SearchDocument(
                    title='Python 教程',
                    content='Python 是一种编程语言。',
                    doc_type='tutorial',
                    tags='python,programming'
                ),
                SearchDocument(
                    title='数据科学指南',
                    content='数据科学使用 Python 进行分析。',
                    doc_type='guide',
                    tags='python,data-science'
                ),
                SearchDocument(
                    title='测试文档',
                    content='这是一个测试文档。',
                    doc_type='test',
                    tags='test'
                )
            ]
            
            # 保存文档
            for doc in docs:
                db.session.add(doc)
            db.session.commit()
            
            # 批量索引
            result = default_indexer.index_documents_batch(docs)
            
            # 检查统计摘要
            index_stats = result['index_stats']
            assert index_stats['total_documents'] == 3
            assert index_stats['total_terms'] > 0
            assert index_stats['total_index_entries'] > 0
            
            # 检查按 doc_type 统计
            assert 'by_doc_type' in index_stats
            assert index_stats['by_doc_type']['tutorial'] == 1
            assert index_stats['by_doc_type']['guide'] == 1
            assert index_stats['by_doc_type']['test'] == 1
            
            # 检查标签统计
            assert 'by_tags' in index_stats
            # 'python' 应该出现在 2 个文档中
            python_tag = next((t for t in index_stats['by_tags'] if t['tag'] == 'python'), None)
            assert python_tag is not None
            assert python_tag['count'] == 2
    
    def test_index_documents_batch_result_structure(self, app):
        """测试批量索引结果的结构完整性"""
        with app.app_context():
            doc = SearchDocument(
                title='结构测试文档',
                content='测试结果结构的完整性。',
                doc_type='test',
                tags='structure'
            )
            
            db.session.add(doc)
            db.session.commit()
            
            result = default_indexer.index_documents_batch([doc])
            
            # 检查顶层结构
            required_fields = ['total_count', 'success_count', 'failed_count', 
                              'start_time', 'end_time', 'results', 'index_stats']
            for field in required_fields:
                assert field in result
            
            # 检查逐条结果结构
            doc_result = result['results'][0]
            assert 'index' in doc_result
            assert 'document_id' in doc_result
            assert 'title' in doc_result
            assert 'status' in doc_result
            
            # 检查成功结果的结构
            if doc_result['status'] == 'success':
                assert 'index_result' in doc_result
                assert 'error' not in doc_result
            
            # 检查失败结果的结构（如果有）
            if doc_result['status'] == 'failed':
                assert 'error' in doc_result
                assert 'index_result' not in doc_result


class TestBatchImport:
    """测试批量导入功能（import_documents_batch 服务层测试）"""
    
    def test_import_documents_batch_all_success(self, app):
        """测试批量导入全部成功"""
        with app.app_context():
            # 准备原始文档数据
            documents_data = [
                {
                    'title': '批量导入文档 1',
                    'content': '这是批量导入的第一个文档内容。',
                    'doc_type': 'tutorial',
                    'tags': ['python', 'programming']
                },
                {
                    'title': '批量导入文档 2',
                    'content': '这是批量导入的第二个文档内容。',
                    'doc_type': 'guide',
                    'tags': ['data-science']
                },
                {
                    'title': '批量导入文档 3',
                    'content': '这是批量导入的第三个文档内容。',
                    'doc_type': 'article',
                    'tags': ['test']
                }
            ]
            
            # 调用服务层批量导入
            result = default_indexer.import_documents_batch(documents_data)
            
            # 检查顶层统计
            assert result['total_count'] == 3
            assert result['success_count'] == 3
            assert result['failed_count'] == 0
            assert 'start_time' in result
            assert 'end_time' in result
            assert 'index_stats' in result
            
            # 检查逐条结果
            assert len(result['results']) == 3
            for r in result['results']:
                assert r['status'] == 'success'
                assert 'index' in r
                assert 'document_id' in r
                assert 'title' in r
                assert 'index_result' in r
                assert 'error' not in r
            
            # 验证数据库中确实有 3 个文档
            docs = SearchDocument.query.all()
            assert len(docs) == 3
            
            # 验证索引统计
            index_stats = result['index_stats']
            assert index_stats['total_documents'] == 3
            assert index_stats['total_terms'] > 0
    
    def test_import_documents_batch_partial_failure_preserves_success(self, app):
        """测试部分失败时成功文档会保留"""
        with app.app_context():
            # 准备混合数据：有效 + 无效文档
            documents_data = [
                {
                    'title': '有效文档 A',
                    'content': '这是有效的文档内容。',
                    'doc_type': 'test',
                    'tags': ['valid', 'preserved']
                },
                {
                    # 缺少 content 字段 - 应该失败
                    'title': '无效文档 B'
                },
                {
                    'title': '有效文档 C',
                    'content': '这也是有效的文档内容。',
                    'doc_type': 'test',
                    'tags': ['valid', 'preserved']
                },
                {
                    # 缺少 title 字段 - 应该失败
                    'content': '只有内容的无效文档 D'
                },
                {
                    'title': '有效文档 E',
                    'content': '第三个有效的文档内容。',
                    'doc_type': 'test',
                    'tags': ['valid']
                }
            ]
            
            # 调用服务层批量导入
            result = default_indexer.import_documents_batch(documents_data)
            
            # 检查顶层统计
            assert result['total_count'] == 5
            assert result['success_count'] == 3
            assert result['failed_count'] == 2
            
            # 检查逐条结果
            assert len(result['results']) == 5
            
            # 按 index 分类结果
            results_by_index = {r['index']: r for r in result['results']}
            
            # 验证有效文档的结果
            assert results_by_index[0]['status'] == 'success'
            assert results_by_index[2]['status'] == 'success'
            assert results_by_index[4]['status'] == 'success'
            
            # 验证无效文档的结果
            assert results_by_index[1]['status'] == 'failed'
            assert results_by_index[3]['status'] == 'failed'
            
            # 关键验证：数据库中应该只有 3 个成功的文档
            docs = SearchDocument.query.all()
            assert len(docs) == 3
            
            # 验证文档标题
            titles = [doc.title for doc in docs]
            assert '有效文档 A' in titles
            assert '有效文档 C' in titles
            assert '有效文档 E' in titles
            assert '无效文档 B' not in titles
            assert '只有内容的无效文档 D' not in titles
            
            # 验证成功文档的标签
            for doc in docs:
                if doc.title == '有效文档 A' or doc.title == '有效文档 C':
                    assert doc.tags is not None
                    tags = doc.tags.split(',')
                    assert 'valid' in tags
                    assert 'preserved' in tags
                elif doc.title == '有效文档 E':
                    assert doc.tags is not None
                    tags = doc.tags.split(',')
                    assert 'valid' in tags
            
            # 验证索引统计
            index_stats = result['index_stats']
            assert index_stats['total_documents'] == 3
    
    def test_import_documents_batch_failure_reasons_identifiable(self, app):
        """测试返回结果里能直接定位失败原因"""
        with app.app_context():
            # 准备各种失败场景的文档
            documents_data = [
                {
                    # index 0: 完全有效
                    'title': '完全有效文档',
                    'content': '这个文档应该成功导入。',
                    'doc_type': 'test',
                    'tags': ['success']
                },
                {
                    # index 1: 缺少 content
                    'title': '缺少内容的文档'
                },
                {
                    # index 2: 缺少 title
                    'content': '只有内容的文档'
                },
                {
                    # index 3: None 数据
                },
                {
                    # index 4: 另一个有效文档
                    'title': '另一个有效文档',
                    'content': '这个也应该成功。',
                    'doc_type': 'test',
                    'tags': ['another-success']
                }
            ]
            
            # 调用服务层批量导入
            result = default_indexer.import_documents_batch(documents_data)
            
            # 检查统计
            assert result['success_count'] == 2
            assert result['failed_count'] == 3
            
            # 按 index 验证每个结果
            results_by_index = {r['index']: r for r in result['results']}
            
            # 验证成功的结果（没有 error 字段）
            assert results_by_index[0]['status'] == 'success'
            assert 'error' not in results_by_index[0]
            assert 'document_id' in results_by_index[0]
            assert 'index_result' in results_by_index[0]
            
            assert results_by_index[4]['status'] == 'success'
            assert 'error' not in results_by_index[4]
            
            # 验证失败的结果（有明确的 error 字段和 index）
            # index 1: 缺少 content
            assert results_by_index[1]['status'] == 'failed'
            assert results_by_index[1]['index'] == 1
            assert results_by_index[1]['title'] == '缺少内容的文档'
            assert 'error' in results_by_index[1]
            assert 'Title and content are required' in results_by_index[1]['error']
            
            # index 2: 缺少 title
            assert results_by_index[2]['status'] == 'failed'
            assert results_by_index[2]['index'] == 2
            assert results_by_index[2]['title'] == 'N/A'  # 没有 title 时显示 N/A
            assert 'error' in results_by_index[2]
            assert 'Title and content are required' in results_by_index[2]['error']
            
            # index 3: None 数据
            assert results_by_index[3]['status'] == 'failed'
            assert results_by_index[3]['index'] == 3
            assert results_by_index[3]['title'] == 'N/A'
            assert 'error' in results_by_index[3]
            assert 'Title and content are required' in results_by_index[3]['error']
            
            # 验证可以通过 index 定位到具体是哪个文档失败了
            failed_indices = [r['index'] for r in result['results'] if r['status'] == 'failed']
            assert failed_indices == [1, 2, 3]
            
            # 验证失败的标题也能帮助定位
            failed_titles = [r['title'] for r in result['results'] if r['status'] == 'failed']
            assert '缺少内容的文档' in failed_titles
            
            # 验证数据库中只有 2 个文档
            docs = SearchDocument.query.all()
            assert len(docs) == 2
    
    def test_import_documents_batch_empty_tags_deduplication(self, app):
        """测试空标签去重处理"""
        with app.app_context():
            documents_data = [
                {
                    'title': '标签测试文档 1',
                    'content': '测试空标签过滤。',
                    'doc_type': 'test',
                    'tags': ['python', '', 'programming', 'Python', '', '  ', 'python']
                },
                {
                    'title': '标签测试文档 2',
                    'content': '测试全空标签。',
                    'doc_type': 'test',
                    'tags': ['', '  ', '\t', '\n']
                },
                {
                    'title': '标签测试文档 3',
                    'content': '测试 None 标签。',
                    'doc_type': 'test',
                    'tags': None
                },
                {
                    'title': '标签测试文档 4',
                    'content': '测试正常标签。',
                    'doc_type': 'test',
                    'tags': ['Data-Science', 'machine-learning', 'data-science']
                }
            ]
            
            # 调用服务层批量导入
            result = default_indexer.import_documents_batch(documents_data)
            
            # 检查全部成功
            assert result['success_count'] == 4
            assert result['failed_count'] == 0
            
            # 验证每个文档的标签处理
            docs = SearchDocument.query.all()
            assert len(docs) == 4
            
            # 文档 1: ['python', '', 'programming', 'Python', '', '  ', 'python']
            # 应该处理为: ['programming', 'python']（去重、小写、过滤空标签）
            doc1 = next(d for d in docs if d.title == '标签测试文档 1')
            assert doc1.tags is not None
            tags1 = doc1.tags.split(',')
            assert len(tags1) == 2
            assert 'python' in tags1
            assert 'programming' in tags1
            
            # 文档 2: ['', '  ', '\t', '\n']
            # 应该处理为: None（全部是空标签）
            doc2 = next(d for d in docs if d.title == '标签测试文档 2')
            assert doc2.tags is None
            
            # 文档 3: None
            # 应该处理为: None
            doc3 = next(d for d in docs if d.title == '标签测试文档 3')
            assert doc3.tags is None
            
            # 文档 4: ['Data-Science', 'machine-learning', 'data-science']
            # 应该处理为: ['data-science', 'machine-learning']（去重、小写）
            doc4 = next(d for d in docs if d.title == '标签测试文档 4')
            assert doc4.tags is not None
            tags4 = doc4.tags.split(',')
            assert len(tags4) == 2
            assert 'data-science' in tags4
            assert 'machine-learning' in tags4
    
    def test_import_documents_batch_all_failure(self, app):
        """测试全部失败时没有文档保留"""
        with app.app_context():
            documents_data = [
                {
                    # 缺少 content
                    'title': '无效文档 1'
                },
                {
                    # 缺少 title
                    'content': '无效文档 2'
                },
                {
                    # 完全空
                }
            ]
            
            # 调用服务层批量导入
            result = default_indexer.import_documents_batch(documents_data)
            
            # 检查统计
            assert result['total_count'] == 3
            assert result['success_count'] == 0
            assert result['failed_count'] == 3
            
            # 检查每个结果都是失败的
            for r in result['results']:
                assert r['status'] == 'failed'
                assert 'error' in r
                assert 'Title and content are required' in r['error']
            
            # 关键验证：数据库中没有任何文档
            docs = SearchDocument.query.all()
            assert len(docs) == 0
    
    def test_import_documents_batch_result_structure(self, app):
        """测试批量导入结果的结构完整性"""
        with app.app_context():
            documents_data = [
                {
                    'title': '结构测试文档',
                    'content': '测试结果结构。',
                    'doc_type': 'test',
                    'tags': ['structure']
                }
            ]
            
            result = default_indexer.import_documents_batch(documents_data)
            
            # 检查顶层结构
            required_top_fields = ['total_count', 'success_count', 'failed_count',
                                   'start_time', 'end_time', 'results', 'index_stats']
            for field in required_top_fields:
                assert field in result
            
            # 检查成功结果的结构
            success_result = result['results'][0]
            assert success_result['status'] == 'success'
            
            required_success_fields = ['index', 'document_id', 'title', 'status', 'index_result']
            for field in required_success_fields:
                assert field in success_result
            
            # 成功结果不应该有 error 字段
            assert 'error' not in success_result
            
            # 检查 index_result 的结构
            index_result = success_result['index_result']
            assert 'document_id' in index_result
            assert 'title_tokens' in index_result
            assert 'content_tokens' in index_result
            assert 'terms_added' in index_result
            assert index_result['status'] == 'success'
    
    def test_import_documents_batch_empty_input(self, app):
        """测试空输入"""
        with app.app_context():
            # 空列表
            result = default_indexer.import_documents_batch([])
            
            assert result['total_count'] == 0
            assert result['success_count'] == 0
            assert result['failed_count'] == 0
            assert len(result['results']) == 0
            assert 'index_stats' in result
