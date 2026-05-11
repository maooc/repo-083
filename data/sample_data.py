"""
示例数据脚本
用于向搜索索引服务添加示例文档
"""

import requests
import json

BASE_URL = 'http://localhost:5000/api'

SAMPLE_DOCUMENTS = [
    {
        "title": "Python 编程入门",
        "content": "Python 是一种简单易学的编程语言，广泛用于数据科学、Web 开发、人工智能等领域。"
                   "学习 Python 编程是现代开发者的必备技能。Python 的语法简洁明了，"
                   "适合初学者入门，同时也足够强大，可以构建复杂的应用程序。",
        "doc_type": "tutorial",
        "tags": ["python", "programming", "tutorial", "beginner"]
    },
    {
        "title": "数据科学实践指南",
        "content": "数据科学是一门跨学科的领域，结合了统计学、数据分析、机器学习和领域知识。"
                   "Python 是数据科学领域最流行的编程语言之一，拥有丰富的库和工具，"
                   "如 NumPy、Pandas、Matplotlib、Scikit-learn 等。",
        "doc_type": "guide",
        "tags": ["data-science", "machine-learning", "python", "statistics"]
    },
    {
        "title": "Web 开发最佳实践",
        "content": "Web 开发涉及前端和后端技术。前端技术包括 HTML、CSS、JavaScript 以及各种框架，"
                   "如 React、Vue.js、Angular 等。后端技术则包括服务器端编程、数据库管理、"
                   "API 设计等。现代 Web 开发通常使用 JavaScript、Python、Ruby、Go 等编程语言。",
        "doc_type": "tutorial",
        "tags": ["web-development", "javascript", "python", "frontend", "backend"]
    },
    {
        "title": "机器学习基础",
        "content": "机器学习是人工智能的一个分支，让计算机能够从数据中学习而不需要显式编程。"
                   "常见的机器学习算法包括决策树、随机森林、支持向量机、神经网络等。"
                   "监督学习、无监督学习和强化学习是机器学习的主要类型。",
        "doc_type": "guide",
        "tags": ["machine-learning", "ai", "artificial-intelligence", "algorithms"]
    },
    {
        "title": "深入理解 Flask 框架",
        "content": "Flask 是一个轻量级的 Python Web 框架，被称为 '微框架'，因为它不包含数据库抽象层、"
                   "表单验证等组件。然而，Flask 通过扩展支持这些功能，如 Flask-SQLAlchemy、"
                   "Flask-WTF 等。Flask 的设计理念是简单、灵活，让开发者能够完全控制应用程序。",
        "doc_type": "tutorial",
        "tags": ["flask", "python", "web-framework", "backend"]
    },
    {
        "title": "数据库设计原理",
        "content": "数据库设计是软件开发中的重要环节。好的数据库设计能够提高数据一致性、减少冗余、"
                   "提高查询性能。关系型数据库的设计通常遵循范式理论，包括第一范式、第二范式、第三范式等。"
                   "非关系型数据库（NoSQL）则采用不同的数据模型，如文档型、键值对、列族、图等。",
        "doc_type": "guide",
        "tags": ["database", "sql", "nosql", "design", "backend"]
    },
    {
        "title": "算法与数据结构",
        "content": "算法和数据结构是计算机科学的基础。常见的数据结构包括数组、链表、栈、队列、"
                   "哈希表、树、图等。常见的算法包括排序、搜索、动态规划、贪心算法等。"
                   "理解算法和数据结构对于编写高效、可维护的代码至关重要。",
        "doc_type": "tutorial",
        "tags": ["algorithms", "data-structures", "computer-science", "programming"]
    },
    {
        "title": "RESTful API 设计",
        "content": "REST（Representational State Transfer）是一种软件架构风格，"
                   "用于设计网络应用程序的 API。RESTful API 使用 HTTP 方法（GET、POST、PUT、DELETE 等）"
                   "来表示资源的操作。好的 API 设计应该是直观、一致、可扩展的。",
        "doc_type": "guide",
        "tags": ["api", "rest", "restful", "web", "backend"]
    }
]


def add_sample_documents():
    """
    向搜索索引服务添加示例文档
    """
    print("开始添加示例文档...")
    
    for i, doc in enumerate(SAMPLE_DOCUMENTS):
        print(f"\n添加文档 {i+1}/{len(SAMPLE_DOCUMENTS)}: {doc['title']}")
        
        try:
            response = requests.post(
                f'{BASE_URL}/documents',
                headers={'Content-Type': 'application/json'},
                data=json.dumps(doc)
            )
            
            if response.status_code in [200, 201]:
                result = response.json()
                print(f"  ✓ 成功添加，文档 ID: {result.get('document_id')}")
                print(f"  ✓ 索引词项数: {result.get('index_result', {}).get('terms_added', 0)}")
            else:
                print(f"  ✗ 添加失败，状态码: {response.status_code}")
                print(f"  错误信息: {response.text}")
                
        except requests.exceptions.RequestException as e:
            print(f"  ✗ 请求失败: {e}")
            print(f"    请确保服务已启动: python run.py")
            return False
    
    print("\n" + "="*50)
    print("示例文档添加完成！")
    print("="*50)
    
    # 显示统计信息
    try:
        response = requests.get(f'{BASE_URL}/stats')
        if response.status_code == 200:
            stats = response.json()
            print(f"\n索引统计信息:")
            print(f"  总文档数: {stats.get('total_documents', 0)}")
            print(f"  总词项数: {stats.get('total_terms', 0)}")
            print(f"  总索引条目: {stats.get('total_index_entries', 0)}")
    except requests.exceptions.RequestException:
        pass
    
    return True


def test_search():
    """
    测试搜索功能
    """
    print("\n" + "="*50)
    print("测试搜索功能")
    print("="*50)
    
    test_queries = [
        'python',
        '机器学习',
        'Web 开发',
        '数据库',
        '算法'
    ]
    
    for query in test_queries:
        print(f"\n搜索关键词: '{query}'")
        
        try:
            response = requests.get(f'{BASE_URL}/search?q={query}')
            
            if response.status_code == 200:
                result = response.json()
                total = result.get('total', 0)
                print(f"  找到 {total} 个结果")
                
                for i, doc in enumerate(result.get('results', [])[:3]):
                    print(f"    {i+1}. {doc['title']} (分数: {doc['score']:.2f})")
                    print(f"       匹配字段: {', '.join(doc.get('matching_fields', []))}")
            else:
                print(f"  搜索失败，状态码: {response.status_code}")
                
        except requests.exceptions.RequestException as e:
            print(f"  请求失败: {e}")


if __name__ == '__main__':
    success = add_sample_documents()
    
    if success:
        test_search()
