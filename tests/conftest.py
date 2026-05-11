import pytest
from app import create_app, db
from app.models import SearchDocument, SearchTerm, InvertedIndex, IndexJob


@pytest.fixture
def app():
    """创建测试应用"""
    app = create_app('testing')
    
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    """创建测试客户端"""
    return app.test_client()


@pytest.fixture
def runner(app):
    """创建测试 CLI 运行器"""
    return app.test_cli_runner()


@pytest.fixture
def test_documents(app):
    """创建测试文档"""
    with app.app_context():
        docs = [
            SearchDocument(
                title='Python 编程入门',
                content='Python 是一种简单易学的编程语言，广泛用于数据科学、Web 开发等领域。学习 Python 编程是现代开发者的必备技能。',
                doc_type='tutorial',
                tags='python,programming,tutorial'
            ),
            SearchDocument(
                title='数据科学实践指南',
                content='数据科学是一门跨学科的领域，结合了统计学、数据分析和机器学习。Python 是数据科学领域最流行的编程语言之一。',
                doc_type='guide',
                tags='data-science,machine-learning,python'
            ),
            SearchDocument(
                title='Web 开发最佳实践',
                content='Web 开发涉及前端和后端技术。现代 Web 开发通常使用 JavaScript、Python、Ruby 等编程语言。',
                doc_type='tutorial',
                tags='web-development,javascript,python'
            ),
            SearchDocument(
                title='机器学习基础',
                content='机器学习是人工智能的一个分支，让计算机能够从数据中学习。常见的机器学习算法包括决策树、神经网络等。',
                doc_type='guide',
                tags='machine-learning,ai'
            )
        ]
        
        for doc in docs:
            db.session.add(doc)
        
        db.session.commit()
        
        # 返回文档ID列表
        return [doc.id for doc in docs]
