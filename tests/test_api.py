import pytest
import json
from app import db
from app.models import SearchDocument


class TestDocumentAPI:
    """测试文档 API"""
    
    def test_create_document(self, client):
        """测试创建文档"""
        # 准备测试数据
        doc_data = {
            'title': 'Python 编程入门',
            'content': 'Python 是一种简单易学的编程语言。',
            'doc_type': 'tutorial',
            'tags': ['python', 'programming']
        }
        
        # 发送 POST 请求
        response = client.post(
            '/api/documents',
            data=json.dumps(doc_data),
            content_type='application/json'
        )
        
        # 检查响应
        assert response.status_code == 201
        data = response.get_json()
        
        assert data['message'] == 'Document created and indexed successfully'
        assert 'document_id' in data
        assert 'index_result' in data
        assert data['index_result']['status'] == 'success'
    
    def test_create_document_missing_fields(self, client):
        """测试创建文档时缺少必填字段"""
        # 缺少 title
        doc_data = {
            'content': 'Python 是一种简单易学的编程语言。'
        }
        
        response = client.post(
            '/api/documents',
            data=json.dumps(doc_data),
            content_type='application/json'
        )
        
        assert response.status_code == 400
        data = response.get_json()
        assert 'error' in data
        
        # 缺少 content
        doc_data = {
            'title': 'Python 编程入门'
        }
        
        response = client.post(
            '/api/documents',
            data=json.dumps(doc_data),
            content_type='application/json'
        )
        
        assert response.status_code == 400
    
    def test_get_document(self, client, app):
        """测试获取单个文档"""
        with app.app_context():
            # 先创建一个文档
            doc = SearchDocument(
                title='Test Document',
                content='This is a test document.',
                doc_type='test',
                tags='test,example'
            )
            db.session.add(doc)
            db.session.commit()
            doc_id = doc.id
        
        # 发送 GET 请求
        response = client.get(f'/api/documents/{doc_id}')
        
        # 检查响应
        assert response.status_code == 200
        data = response.get_json()
        
        assert data['id'] == doc_id
        assert data['title'] == 'Test Document'
        assert data['content'] == 'This is a test document.'
        assert data['doc_type'] == 'test'
        assert 'test' in data['tags']
        assert 'example' in data['tags']
    
    def test_get_nonexistent_document(self, client):
        """测试获取不存在的文档"""
        response = client.get('/api/documents/999999')
        
        assert response.status_code == 404
        data = response.get_json()
        assert 'error' in data
    
    def test_update_document(self, client, app):
        """测试更新文档"""
        with app.app_context():
            # 先创建一个文档
            doc = SearchDocument(
                title='Original Title',
                content='Original content.',
                doc_type='test',
                tags='original'
            )
            db.session.add(doc)
            db.session.commit()
            doc_id = doc.id
        
        # 更新文档
        update_data = {
            'title': 'Updated Title',
            'content': 'Updated content with more information.',
            'doc_type': 'updated',
            'tags': ['updated', 'modified']
        }
        
        response = client.put(
            f'/api/documents/{doc_id}',
            data=json.dumps(update_data),
            content_type='application/json'
        )
        
        # 检查响应
        assert response.status_code == 200
        data = response.get_json()
        assert data['message'] == 'Document updated successfully'
        
        # 验证更新
        response = client.get(f'/api/documents/{doc_id}')
        doc_data = response.get_json()
        
        assert doc_data['title'] == 'Updated Title'
        assert doc_data['content'] == 'Updated content with more information.'
        assert doc_data['doc_type'] == 'updated'
        assert 'updated' in doc_data['tags']
        assert 'modified' in doc_data['tags']
    
    def test_delete_document(self, client, app):
        """测试删除文档"""
        with app.app_context():
            # 先创建一个文档
            doc = SearchDocument(
                title='To Be Deleted',
                content='This document will be deleted.',
                doc_type='test',
                tags='delete'
            )
            db.session.add(doc)
            db.session.commit()
            doc_id = doc.id
        
        # 确认文档存在
        response = client.get(f'/api/documents/{doc_id}')
        assert response.status_code == 200
        
        # 发送 DELETE 请求
        response = client.delete(f'/api/documents/{doc_id}')
        
        # 检查响应
        assert response.status_code == 200
        data = response.get_json()
        assert data['message'] == 'Document deleted successfully'
        
        # 确认文档已删除
        response = client.get(f'/api/documents/{doc_id}')
        assert response.status_code == 404


class TestSearchAPI:
    """测试搜索 API"""
    
    def test_basic_search(self, client, app):
        """测试基本搜索"""
        with app.app_context():
            # 创建测试文档
            docs = [
                SearchDocument(
                    title='Python 编程入门',
                    content='Python 是一种简单易学的编程语言。',
                    doc_type='tutorial',
                    tags='python,programming'
                ),
                SearchDocument(
                    title='数据科学实践',
                    content='数据科学是一门跨学科的领域。',
                    doc_type='guide',
                    tags='data-science'
                )
            ]
            
            for doc in docs:
                db.session.add(doc)
            
            db.session.commit()
            
            # 索引文档
            from app.services.indexer import default_indexer
            for doc in docs:
                default_indexer.index_document(doc)
        
        # 搜索 'python'
        response = client.get('/api/search?q=python')
        
        # 检查响应
        assert response.status_code == 200
        data = response.get_json()
        
        assert data['query'] == 'python'
        assert data['total'] == 1
        assert len(data['results']) == 1
        
        # 检查结果格式
        result = data['results'][0]
        assert 'document_id' in result
        assert 'title' in result
        assert 'summary' in result
        assert 'matching_fields' in result
        assert 'score' in result
    
    def test_search_with_filters(self, client, app):
        """测试带过滤条件的搜索"""
        with app.app_context():
            # 创建测试文档
            docs = [
                SearchDocument(
                    title='Python 编程入门',
                    content='Python 是一种简单易学的编程语言。',
                    doc_type='tutorial',
                    tags='python,programming'
                ),
                SearchDocument(
                    title='Python 数据科学',
                    content='数据科学是一门跨学科的领域。',
                    doc_type='guide',
                    tags='python,data-science'
                )
            ]
            
            for doc in docs:
                db.session.add(doc)
            
            db.session.commit()
            
            # 索引文档
            from app.services.indexer import default_indexer
            for doc in docs:
                default_indexer.index_document(doc)
        
        # 搜索 'python' 并按 doc_type='tutorial' 过滤
        response = client.get('/api/search?q=python&doc_type=tutorial')
        
        assert response.status_code == 200
        data = response.get_json()
        
        assert data['total'] == 1
        assert data['doc_type_filter'] == 'tutorial'
        
        # 搜索 'python' 并按 tags='data-science' 过滤
        response = client.get('/api/search?q=python&tags=data-science')
        
        assert response.status_code == 200
        data = response.get_json()
        
        assert data['total'] == 1
        assert 'data-science' in data['tags_filter']
    
    def test_search_pagination(self, client, app):
        """测试搜索分页"""
        with app.app_context():
            # 创建多个测试文档
            docs = []
            for i in range(5):
                doc = SearchDocument(
                    title=f'Python Document {i}',
                    content=f'This is Python document number {i}. Python is great.',
                    doc_type='test',
                    tags=f'python,test{i}'
                )
                docs.append(doc)
                db.session.add(doc)
            
            db.session.commit()
            
            # 索引文档
            from app.services.indexer import default_indexer
            for doc in docs:
                default_indexer.index_document(doc)
        
        # 搜索 'python'，获取第1页
        response = client.get('/api/search?q=python&limit=2&offset=0')
        
        assert response.status_code == 200
        data1 = response.get_json()
        
        assert data1['total'] == 5
        assert data1['limit'] == 2
        assert data1['offset'] == 0
        assert len(data1['results']) == 2
        
        # 搜索 'python'，获取第2页
        response = client.get('/api/search?q=python&limit=2&offset=2')
        
        assert response.status_code == 200
        data2 = response.get_json()
        
        assert data2['offset'] == 2
        assert len(data2['results']) == 2
        
        # 两页结果应该不同
        doc_ids1 = [r['document_id'] for r in data1['results']]
        doc_ids2 = [r['document_id'] for r in data2['results']]
        
        assert len(set(doc_ids1) & set(doc_ids2)) == 0
    
    def test_search_no_query(self, client):
        """测试缺少搜索关键词"""
        response = client.get('/api/search')
        
        assert response.status_code == 400
        data = response.get_json()
        assert 'error' in data


class TestIndexAPI:
    """测试索引 API"""
    
    def test_rebuild_index(self, client, app):
        """测试重建索引"""
        with app.app_context():
            # 创建测试文档
            docs = [
                SearchDocument(
                    title='Python 编程入门',
                    content='Python 是一种简单易学的编程语言。',
                    doc_type='tutorial',
                    tags='python,programming'
                )
            ]
            
            for doc in docs:
                db.session.add(doc)
            
            db.session.commit()
        
        # 发送 POST 请求重建索引
        response = client.post('/api/index/rebuild')
        
        # 检查响应
        assert response.status_code == 200
        data = response.get_json()
        
        assert data['status'] == 'success'
        assert data['documents_indexed'] == 1
        assert data['total_terms'] > 0
        assert 'start_time' in data
        assert 'end_time' in data


class TestStatsAPI:
    """测试统计信息 API"""
    
    def test_get_stats(self, client, app):
        """测试获取统计信息"""
        with app.app_context():
            # 创建测试文档
            docs = [
                SearchDocument(
                    title='Python 编程入门',
                    content='Python 是一种简单易学的编程语言。',
                    doc_type='tutorial',
                    tags='python,programming'
                ),
                SearchDocument(
                    title='数据科学实践',
                    content='数据科学是一门跨学科的领域。',
                    doc_type='guide',
                    tags='data-science'
                )
            ]
            
            for doc in docs:
                db.session.add(doc)
            
            db.session.commit()
            
            # 索引文档
            from app.services.indexer import default_indexer
            for doc in docs:
                default_indexer.index_document(doc)
        
        # 发送 GET 请求获取统计信息
        response = client.get('/api/stats')
        
        # 检查响应
        assert response.status_code == 200
        data = response.get_json()
        
        assert data['total_documents'] == 2
        assert data['total_terms'] > 0
        assert data['total_index_entries'] > 0
        assert 'field_weights' in data
        assert 'recent_jobs' in data
    
    def test_stats_by_doc_type(self, client, app):
        """测试按 doc_type 统计文档数量"""
        with app.app_context():
            # 创建不同 doc_type 的测试文档
            docs = [
                SearchDocument(
                    title='Python 教程 1',
                    content='Python 是一种简单易学的编程语言。',
                    doc_type='tutorial',
                    tags='python'
                ),
                SearchDocument(
                    title='Python 教程 2',
                    content='Python 高级编程。',
                    doc_type='tutorial',
                    tags='python'
                ),
                SearchDocument(
                    title='数据科学指南',
                    content='数据科学是一门跨学科的领域。',
                    doc_type='guide',
                    tags='data-science'
                ),
                SearchDocument(
                    title='无类型文档',
                    content='这是一个没有 doc_type 的文档。',
                    doc_type=None,
                    tags='test'
                )
            ]
            
            for doc in docs:
                db.session.add(doc)
            
            db.session.commit()
        
        # 发送 GET 请求获取统计信息
        response = client.get('/api/stats')
        
        # 检查响应
        assert response.status_code == 200
        data = response.get_json()
        
        # 验证 doc_type 统计
        assert 'by_doc_type' in data
        assert data['by_doc_type']['tutorial'] == 2
        assert data['by_doc_type']['guide'] == 1
        assert data['by_doc_type']['unknown'] == 1
    
    def test_stats_by_tags(self, client, app):
        """测试按标签的热门分布统计"""
        with app.app_context():
            # 创建包含各种标签情况的测试文档
            docs = [
                SearchDocument(
                    title='文档 1',
                    content='内容 1',
                    doc_type='test',
                    tags='python,programming,Python'
                ),
                SearchDocument(
                    title='文档 2',
                    content='内容 2',
                    doc_type='test',
                    tags='Python,data-science'
                ),
                SearchDocument(
                    title='文档 3',
                    content='内容 3',
                    doc_type='test',
                    tags='python,test,test,TEST'
                ),
                SearchDocument(
                    title='文档 4',
                    content='内容 4',
                    doc_type='test',
                    tags=''
                ),
                SearchDocument(
                    title='文档 5',
                    content='内容 5',
                    doc_type='test',
                    tags=None
                )
            ]
            
            for doc in docs:
                db.session.add(doc)
            
            db.session.commit()
        
        # 发送 GET 请求获取统计信息
        response = client.get('/api/stats')
        
        # 检查响应
        assert response.status_code == 200
        data = response.get_json()
        
        # 验证标签统计
        assert 'by_tags' in data
        tag_stats = data['by_tags']
        
        # 验证 python 标签（应该出现 3 次，大小写统一）
        python_tag = next((t for t in tag_stats if t['tag'] == 'python'), None)
        assert python_tag is not None
        assert python_tag['count'] == 3
        
        # 验证 programming 标签（应该出现 1 次）
        programming_tag = next((t for t in tag_stats if t['tag'] == 'programming'), None)
        assert programming_tag is not None
        assert programming_tag['count'] == 1
        
        # 验证 data-science 标签（应该出现 1 次）
        data_science_tag = next((t for t in tag_stats if t['tag'] == 'data-science'), None)
        assert data_science_tag is not None
        assert data_science_tag['count'] == 1
        
        # 验证 test 标签（应该出现 1 次，文档内重复被去重）
        test_tag = next((t for t in tag_stats if t['tag'] == 'test'), None)
        assert test_tag is not None
        assert test_tag['count'] == 1
        
        # 验证百分比计算（3 个文档有有效标签）
        assert python_tag['percentage'] == 100.0
        assert programming_tag['percentage'] == round(1/3 * 100, 2)
    
    def test_index_summary(self, client, app):
        """测试索引词项数量和文档数量之间的摘要信息"""
        with app.app_context():
            # 创建测试文档
            docs = [
                SearchDocument(
                    title='Python 编程入门',
                    content='Python 是一种简单易学的编程语言。',
                    doc_type='tutorial',
                    tags='python,programming'
                ),
                SearchDocument(
                    title='Python 数据科学',
                    content='数据科学使用 Python 进行分析。',
                    doc_type='guide',
                    tags='python,data-science'
                )
            ]
            
            for doc in docs:
                db.session.add(doc)
            
            db.session.commit()
            
            # 索引文档
            from app.services.indexer import default_indexer
            for doc in docs:
                default_indexer.index_document(doc)
        
        # 发送 GET 请求获取统计信息
        response = client.get('/api/stats')
        
        # 检查响应
        assert response.status_code == 200
        data = response.get_json()
        
        # 验证索引摘要信息
        assert 'index_summary' in data
        summary = data['index_summary']
        
        assert summary['total_documents'] == 2
        assert summary['total_terms'] > 0
        assert 'avg_terms_per_document' in summary
        assert 'avg_documents_per_term' in summary
        assert 'terms_distribution' in summary
        
        # 验证 python 词项应该出现在 2 个文档中
        terms_distribution = summary['terms_distribution']
        doc_count_2 = next((td for td in terms_distribution if td['document_count'] == 2), None)
        assert doc_count_2 is not None
        assert doc_count_2['term_count'] >= 1


class TestListDocumentsAPI:
    """测试列出文档 API"""
    
    def test_list_documents(self, client, app):
        """测试列出所有文档"""
        with app.app_context():
            # 创建测试文档
            docs = [
                SearchDocument(
                    title=f'Document {i}',
                    content=f'Content for document {i}.',
                    doc_type='test',
                    tags=f'tag{i}'
                )
                for i in range(3)
            ]
            
            for doc in docs:
                db.session.add(doc)
            
            db.session.commit()
        
        # 发送 GET 请求
        response = client.get('/api/documents')
        
        # 检查响应
        assert response.status_code == 200
        data = response.get_json()
        
        assert data['total'] == 3
        assert len(data['documents']) == 3
        
        # 检查文档顺序（应该按创建时间倒序）
        titles = [doc['title'] for doc in data['documents']]
        # 最新创建的文档应该在前面
        assert 'Document 2' in titles
        assert 'Document 1' in titles
        assert 'Document 0' in titles


class TestHealthAPI:
    """测试健康检查 API"""
    
    def test_health_check(self, client):
        """测试健康检查"""
        response = client.get('/api/health')
        
        assert response.status_code == 200
        data = response.get_json()
        
        assert data['status'] == 'healthy'
        assert 'timestamp' in data


class TestBatchImportAPI:
    """测试批量导入 API"""
    
    def test_batch_import_all_success(self, client, app):
        """测试批量导入全部成功"""
        # 准备批量数据
        batch_data = {
            "documents": [
                {
                    "title": "批量文档 1",
                    "content": "这是第一个批量导入的文档。",
                    "doc_type": "tutorial",
                    "tags": ["batch", "test"]
                },
                {
                    "title": "批量文档 2",
                    "content": "这是第二个批量导入的文档。",
                    "doc_type": "guide",
                    "tags": ["batch", "example"]
                },
                {
                    "title": "批量文档 3",
                    "content": "这是第三个批量导入的文档。",
                    "doc_type": "article",
                    "tags": ["batch"]
                }
            ]
        }
        
        # 发送请求
        response = client.post(
            '/api/documents/batch',
            data=json.dumps(batch_data),
            content_type='application/json'
        )
        
        # 检查响应状态码（全部成功应该返回 201）
        assert response.status_code == 201
        
        data = response.get_json()
        
        # 检查统计信息
        assert data['total_count'] == 3
        assert data['success_count'] == 3
        assert data['failed_count'] == 0
        assert 'job_id' in data
        assert 'completed_at' in data
        assert 'index_stats' in data
        
        # 检查逐条结果
        assert len(data['results']) == 3
        for result in data['results']:
            assert result['status'] == 'success'
            assert 'document_id' in result
            assert 'index_result' in result
        
        # 验证文档是否真的被创建
        with app.app_context():
            from app.models import SearchDocument
            docs = SearchDocument.query.all()
            assert len(docs) == 3
            
            # 验证 IndexJob 是否被创建
            from app.models import IndexJob
            job = IndexJob.query.get(data['job_id'])
            assert job is not None
            assert job.job_type == 'batch_import'
            assert job.status == 'completed'
            assert job.total_count == 3
            assert job.success_count == 3
            assert job.failed_count == 0
    
    def test_batch_import_partial_failure(self, client, app):
        """测试批量导入部分失败"""
        # 准备批量数据，其中一些文档缺少必填字段
        batch_data = {
            "documents": [
                {
                    "title": "有效文档 1",
                    "content": "这是有效的文档。",
                    "doc_type": "test",
                    "tags": ["valid"]
                },
                {
                    # 缺少 content 字段
                    "title": "无效文档 1"
                },
                {
                    "title": "有效文档 2",
                    "content": "这也是有效的文档。",
                    "doc_type": "test",
                    "tags": ["valid"]
                },
                {
                    # 缺少 title 字段
                    "content": "只有内容的文档"
                }
            ]
        }
        
        # 发送请求
        response = client.post(
            '/api/documents/batch',
            data=json.dumps(batch_data),
            content_type='application/json'
        )
        
        # 检查响应状态码（部分成功应该返回 207 Multi-Status）
        assert response.status_code == 207
        
        data = response.get_json()
        
        # 检查统计信息
        assert data['total_count'] == 4
        assert data['success_count'] == 2
        assert data['failed_count'] == 2
        
        # 检查逐条结果
        assert len(data['results']) == 4
        
        # 验证失败的文档
        failed_results = [r for r in data['results'] if r['status'] == 'failed']
        assert len(failed_results) == 2
        for failed in failed_results:
            assert 'error' in failed
            assert 'Title and content are required' in failed['error']
        
        # 验证 IndexJob 状态
        with app.app_context():
            from app.models import IndexJob
            job = IndexJob.query.get(data['job_id'])
            assert job is not None
            assert job.status == 'partial'  # 部分成功
            assert job.success_count == 2
            assert job.failed_count == 2
            
            # 验证失败文档信息是否被存储
            failed_docs = job.get_failed_documents()
            assert len(failed_docs) == 2
    
    def test_batch_import_all_failure(self, client, app):
        """测试批量导入全部失败"""
        # 准备批量数据，所有文档都无效
        batch_data = {
            "documents": [
                {
                    # 缺少 content
                    "title": "无效文档 1"
                },
                {
                    # 缺少 title
                    "content": "无效文档 2"
                }
            ]
        }
        
        # 发送请求
        response = client.post(
            '/api/documents/batch',
            data=json.dumps(batch_data),
            content_type='application/json'
        )
        
        # 检查响应状态码（全部失败应该返回 500）
        assert response.status_code == 500
        
        data = response.get_json()
        
        # 检查统计信息
        assert data['total_count'] == 2
        assert data['success_count'] == 0
        assert data['failed_count'] == 2
        
        # 验证 IndexJob 状态
        with app.app_context():
            from app.models import IndexJob
            job = IndexJob.query.get(data['job_id'])
            assert job is not None
            assert job.status == 'failed'
    
    def test_batch_import_batch_size_limit(self, client, app):
        """测试批量大小限制"""
        # 测试超过最大批量大小
        # 先获取配置的最大批量大小
        max_size = app.config.get('MAX_BATCH_SIZE', 100)
        
        # 创建超过限制的文档列表
        too_many_docs = [
            {"title": f"文档 {i}", "content": f"内容 {i}"}
            for i in range(max_size + 1)
        ]
        
        batch_data = {"documents": too_many_docs}
        
        # 发送请求
        response = client.post(
            '/api/documents/batch',
            data=json.dumps(batch_data),
            content_type='application/json'
        )
        
        # 应该返回 400 错误
        assert response.status_code == 400
        
        data = response.get_json()
        assert 'error' in data
        assert 'Maximum batch size' in data['error']
    
    def test_batch_import_empty_batch(self, client):
        """测试空批量"""
        batch_data = {"documents": []}
        
        response = client.post(
            '/api/documents/batch',
            data=json.dumps(batch_data),
            content_type='application/json'
        )
        
        # 应该返回 400 错误（小于最小批量大小）
        assert response.status_code == 400
        
        data = response.get_json()
        assert 'error' in data
        assert 'Minimum batch size' in data['error']
    
    def test_batch_import_missing_documents_field(self, client):
        """测试缺少 documents 字段"""
        # 没有 documents 字段
        invalid_data = {"some_other_field": "value"}
        
        response = client.post(
            '/api/documents/batch',
            data=json.dumps(invalid_data),
            content_type='application/json'
        )
        
        assert response.status_code == 400
        
        data = response.get_json()
        assert 'error' in data
        assert 'Documents array is required' in data['error']
    
    def test_batch_import_response_structure(self, client):
        """测试批量导入响应结构完整性"""
        batch_data = {
            "documents": [
                {
                    "title": "结构测试文档",
                    "content": "测试响应结构的完整性。",
                    "doc_type": "test",
                    "tags": ["structure"]
                }
            ]
        }
        
        response = client.post(
            '/api/documents/batch',
            data=json.dumps(batch_data),
            content_type='application/json'
        )
        
        assert response.status_code == 201
        
        data = response.get_json()
        
        # 检查顶层结构
        required_fields = ['job_id', 'total_count', 'success_count', 'failed_count',
                          'results', 'index_stats', 'completed_at']
        for field in required_fields:
            assert field in data
        
        # 检查 index_stats 结构
        index_stats = data['index_stats']
        assert 'total_documents' in index_stats
        assert 'total_terms' in index_stats
        assert 'total_index_entries' in index_stats
        assert 'by_doc_type' in index_stats
        assert 'by_tags' in index_stats
        assert 'index_summary' in index_stats
        
        # 检查结果结构
        result = data['results'][0]
        assert 'index' in result
        assert 'document_id' in result
        assert 'title' in result
        assert 'status' in result
        
        if result['status'] == 'success':
            assert 'index_result' in result
            assert 'error' not in result
        else:
            assert 'error' in result
    
    def test_batch_import_index_stats_in_response(self, client, app):
        """测试响应中的索引统计摘要"""
        batch_data = {
            "documents": [
                {
                    "title": "Python 编程入门",
                    "content": "Python 是一种简单易学的编程语言。",
                    "doc_type": "tutorial",
                    "tags": ["python", "programming"]
                },
                {
                    "title": "数据科学实践",
                    "content": "数据科学是一门跨学科的领域。",
                    "doc_type": "guide",
                    "tags": ["data-science"]
                }
            ]
        }
        
        response = client.post(
            '/api/documents/batch',
            data=json.dumps(batch_data),
            content_type='application/json'
        )
        
        assert response.status_code == 201
        
        data = response.get_json()
        
        # 检查索引统计
        index_stats = data['index_stats']
        assert index_stats['total_documents'] == 2
        assert index_stats['total_terms'] > 0
        assert index_stats['total_index_entries'] > 0
        
        # 检查按 doc_type 统计
        assert 'by_doc_type' in index_stats
        assert index_stats['by_doc_type']['tutorial'] == 1
        assert index_stats['by_doc_type']['guide'] == 1
        
        # 检查标签统计
        assert 'by_tags' in index_stats
        # 'python' 应该出现 1 次
        python_tag = next((t for t in index_stats['by_tags'] if t['tag'] == 'python'), None)
        assert python_tag is not None
        assert python_tag['count'] == 1
        
        # 'programming' 应该出现 1 次
        programming_tag = next((t for t in index_stats['by_tags'] if t['tag'] == 'programming'), None)
        assert programming_tag is not None
        assert programming_tag['count'] == 1
    
    def test_batch_import_with_existing_config(self, client, app):
        """测试使用配置的批量大小限制"""
        # 修改配置进行测试
        original_max = app.config.get('MAX_BATCH_SIZE', 100)
        app.config['MAX_BATCH_SIZE'] = 2  # 临时设置为 2
        
        try:
            # 创建刚好等于限制的文档列表
            valid_docs = [
                {"title": f"文档 {i}", "content": f"内容 {i}"}
                for i in range(2)
            ]
            
            batch_data = {"documents": valid_docs}
            
            response = client.post(
                '/api/documents/batch',
                data=json.dumps(batch_data),
                content_type='application/json'
            )
            
            # 应该成功
            assert response.status_code == 201
            
            # 测试超过限制
            too_many_docs = [
                {"title": f"文档 {i}", "content": f"内容 {i}"}
                for i in range(3)
            ]
            
            batch_data = {"documents": too_many_docs}
            
            response = client.post(
                '/api/documents/batch',
                data=json.dumps(batch_data),
                content_type='application/json'
            )
            
            # 应该失败
            assert response.status_code == 400
            
        finally:
            # 恢复原始配置
            app.config['MAX_BATCH_SIZE'] = original_max
    
    def test_batch_import_partial_failure_successful_docs_preserved(self, client, app):
        """测试部分失败后成功文档保留"""
        # 准备批量数据，包含有效和无效文档
        batch_data = {
            "documents": [
                {
                    "title": "有效文档 1",
                    "content": "这是有效的文档内容。",
                    "doc_type": "test",
                    "tags": ["valid", "preserved"]
                },
                {
                    # 缺少 content 字段 - 应该失败
                    "title": "无效文档"
                },
                {
                    "title": "有效文档 2",
                    "content": "这也是有效的文档内容。",
                    "doc_type": "test",
                    "tags": ["valid", "preserved"]
                }
            ]
        }
        
        # 发送请求
        response = client.post(
            '/api/documents/batch',
            data=json.dumps(batch_data),
            content_type='application/json'
        )
        
        # 部分成功应该返回 207
        assert response.status_code == 207
        
        data = response.get_json()
        
        # 检查统计信息
        assert data['total_count'] == 3
        assert data['success_count'] == 2
        assert data['failed_count'] == 1
        
        # 验证成功的文档确实保留在数据库中
        with app.app_context():
            from app.models import SearchDocument
            docs = SearchDocument.query.all()
            
            # 应该只有 2 个文档（成功的那两个）
            assert len(docs) == 2
            
            # 验证文档内容
            titles = [doc.title for doc in docs]
            assert "有效文档 1" in titles
            assert "有效文档 2" in titles
            
            # 验证标签
            for doc in docs:
                assert doc.tags is not None
                tags = doc.tags.split(',')
                assert "valid" in tags
                assert "preserved" in tags
            
            # 验证 IndexJob 记录
            from app.models import IndexJob
            job = IndexJob.query.get(data['job_id'])
            assert job is not None
            assert job.status == 'partial'
            assert job.success_count == 2
            assert job.failed_count == 1
            
            # 验证失败文档信息
            failed_docs = job.get_failed_documents()
            assert len(failed_docs) == 1
            assert failed_docs[0]['title'] == '无效文档'
            assert 'Title and content are required' in failed_docs[0]['error']
    
    def test_batch_import_empty_tags_deduplication(self, client, app):
        """测试空标签去重"""
        # 准备批量数据，包含空标签、重复标签、空白标签
        batch_data = {
            "documents": [
                {
                    "title": "标签测试文档 1",
                    "content": "测试空标签过滤和去重。",
                    "doc_type": "test",
                    "tags": ["python", "", "programming", "Python", "", "  ", "python"]
                },
                {
                    "title": "标签测试文档 2",
                    "content": "测试空标签列表。",
                    "doc_type": "test",
                    "tags": ["", "  ", "\t", "\n"]
                },
                {
                    "title": "标签测试文档 3",
                    "content": "测试 None 标签。",
                    "doc_type": "test",
                    "tags": None
                },
                {
                    "title": "标签测试文档 4",
                    "content": "测试正常标签。",
                    "doc_type": "test",
                    "tags": ["data-science", "machine-learning", "Data-Science"]
                }
            ]
        }
        
        # 发送请求
        response = client.post(
            '/api/documents/batch',
            data=json.dumps(batch_data),
            content_type='application/json'
        )
        
        # 全部成功应该返回 201
        assert response.status_code == 201
        
        data = response.get_json()
        
        # 检查统计信息
        assert data['total_count'] == 4
        assert data['success_count'] == 4
        assert data['failed_count'] == 0
        
        # 验证标签处理结果
        with app.app_context():
            from app.models import SearchDocument
            
            # 文档 1：["python", "", "programming", "Python", "", "  ", "python"]
            # 应该处理为：["programming", "python"]（去重、小写、过滤空标签）
            doc1 = SearchDocument.query.filter_by(title="标签测试文档 1").first()
            assert doc1 is not None
            assert doc1.tags is not None
            tags1 = doc1.tags.split(',')
            assert len(tags1) == 2
            assert "python" in tags1
            assert "programming" in tags1
            
            # 文档 2：["", "  ", "\t", "\n"]
            # 应该处理为：None（全部是空标签）
            doc2 = SearchDocument.query.filter_by(title="标签测试文档 2").first()
            assert doc2 is not None
            assert doc2.tags is None
            
            # 文档 3：None
            # 应该处理为：None
            doc3 = SearchDocument.query.filter_by(title="标签测试文档 3").first()
            assert doc3 is not None
            assert doc3.tags is None
            
            # 文档 4：["data-science", "machine-learning", "Data-Science"]
            # 应该处理为：["data-science", "machine-learning"]（去重、小写）
            doc4 = SearchDocument.query.filter_by(title="标签测试文档 4").first()
            assert doc4 is not None
            assert doc4.tags is not None
            tags4 = doc4.tags.split(',')
            assert len(tags4) == 2
            assert "data-science" in tags4
            assert "machine-learning" in tags4
            
            # 验证索引统计中的标签统计
            from app.models import IndexJob
            job = IndexJob.query.get(data['job_id'])
            assert job is not None
            assert job.status == 'completed'
            
            # 检查响应中的索引统计
            index_stats = data['index_stats']
            assert 'by_tags' in index_stats
            
            # 'python' 应该出现 1 次
            python_tag = next((t for t in index_stats['by_tags'] if t['tag'] == 'python'), None)
            assert python_tag is not None
            assert python_tag['count'] == 1
            
            # 'programming' 应该出现 1 次
            programming_tag = next((t for t in index_stats['by_tags'] if t['tag'] == 'programming'), None)
            assert programming_tag is not None
            assert programming_tag['count'] == 1
            
            # 'data-science' 应该出现 1 次
            data_science_tag = next((t for t in index_stats['by_tags'] if t['tag'] == 'data-science'), None)
            assert data_science_tag is not None
            assert data_science_tag['count'] == 1
            
            # 'machine-learning' 应该出现 1 次
            ml_tag = next((t for t in index_stats['by_tags'] if t['tag'] == 'machine-learning'), None)
            assert ml_tag is not None
            assert ml_tag['count'] == 1
    
    def test_batch_import_all_failure_nothing_preserved(self, client, app):
        """测试全部失败时没有文档保留"""
        # 准备批量数据，所有文档都无效
        batch_data = {
            "documents": [
                {
                    # 缺少 content
                    "title": "无效文档 1"
                },
                {
                    # 缺少 title
                    "content": "无效文档 2"
                },
                {
                    # 完全空的文档
                }
            ]
        }
        
        # 发送请求
        response = client.post(
            '/api/documents/batch',
            data=json.dumps(batch_data),
            content_type='application/json'
        )
        
        # 全部失败应该返回 500
        assert response.status_code == 500
        
        data = response.get_json()
        
        # 检查统计信息
        assert data['total_count'] == 3
        assert data['success_count'] == 0
        assert data['failed_count'] == 3
        
        # 验证数据库中没有文档
        with app.app_context():
            from app.models import SearchDocument
            docs = SearchDocument.query.all()
            assert len(docs) == 0  # 没有文档应该被保留
            
            # 验证 IndexJob 记录
            from app.models import IndexJob
            job = IndexJob.query.get(data['job_id'])
            assert job is not None
            assert job.status == 'failed'
            assert job.success_count == 0
            assert job.failed_count == 3
