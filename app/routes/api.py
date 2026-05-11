from flask import Blueprint, request, jsonify, current_app
from datetime import datetime

from app import db
from app.models import SearchDocument, SearchTerm, InvertedIndex, IndexJob
from app.services.indexer import default_indexer
from app.services.searcher import default_searcher

api_bp = Blueprint('api', __name__)


@api_bp.route('/health', methods=['GET'])
def health_check():
    """
    健康检查接口
    """
    return jsonify({
        'status': 'healthy',
        'timestamp': datetime.utcnow().isoformat()
    })


@api_bp.route('/documents', methods=['POST'])
def create_document():
    """
    创建或更新文档接口
    
    请求体格式：
    {
        "title": "文档标题",
        "content": "文档正文",
        "doc_type": "文档类型（可选）",
        "tags": ["标签1", "标签2"]（可选）
    }
    """
    data = request.get_json()
    
    if not data or 'title' not in data or 'content' not in data:
        return jsonify({
            'error': 'Title and content are required'
        }), 400
    
    try:
        # 检查是否已存在同名文档（可选，这里使用ID更新）
        # 这里简化处理，每次都是创建新文档
        # 实际应用中可能需要根据业务逻辑判断
        
        document = SearchDocument(
            title=data['title'],
            content=data['content'],
            doc_type=data.get('doc_type'),
            tags=','.join(data['tags']) if data.get('tags') else None
        )
        
        db.session.add(document)
        db.session.flush()  # 获取ID
        
        # 索引文档
        index_result = default_indexer.index_document(document)
        
        if index_result['status'] != 'success':
            db.session.rollback()
            return jsonify({
                'error': f'Failed to index document: {index_result.get("error", "Unknown error")}'
            }), 500
        
        db.session.commit()
        
        return jsonify({
            'message': 'Document created and indexed successfully',
            'document_id': document.id,
            'index_result': index_result
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'error': str(e)
        }), 500


@api_bp.route('/documents/batch', methods=['POST'])
def batch_import_documents():
    """
    批量导入文档接口
    
    支持一次提交多篇文档，返回逐条处理结果、成功数量、失败数量和触发的索引统计摘要。
    
    实现要点：
    1. 批量大小限制检查
    2. 部分失败处理（一个文档失败不影响其他）
    3. 事务边界控制（每个文档独立事务）
    4. 空标签去重（自动过滤空标签并去重）
    5. 结果可观测性（逐条结果、统计信息）
    6. 任务记录（创建 IndexJob 追踪批量导入）
    
    请求体格式：
    {
        "documents": [
            {
                "title": "文档标题1",
                "content": "文档正文1",
                "doc_type": "类型1（可选）",
                "tags": ["标签1", "标签2", "", "重复标签"]（可选，支持空标签过滤和去重）
            },
            ...
        ]
    }
    """
    from datetime import datetime
    
    data = request.get_json()
    
    # 验证请求体
    if not data or 'documents' not in data:
        return jsonify({
            'error': 'Documents array is required'
        }), 400
    
    documents = data['documents']
    
    # 检查批量大小限制
    max_batch_size = current_app.config.get('MAX_BATCH_SIZE', 100)
    min_batch_size = current_app.config.get('MIN_BATCH_SIZE', 1)
    
    if len(documents) < min_batch_size:
        return jsonify({
            'error': f'Minimum batch size is {min_batch_size}, received {len(documents)}'
        }), 400
    
    if len(documents) > max_batch_size:
        return jsonify({
            'error': f'Maximum batch size is {max_batch_size}, received {len(documents)}'
        }), 400
    
    # 创建批量导入任务记录
    job = IndexJob(
        job_type='batch_import',
        status='running',
        started_at=datetime.utcnow(),
        total_count=len(documents),
        success_count=0,
        failed_count=0
    )
    
    try:
        db.session.add(job)
        db.session.commit()
        job_id = job.id
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'error': f'Failed to create batch job: {str(e)}'
        }), 500
    
    # 委托给 indexer 层的批量导入能力
    # 核心逻辑由 default_indexer.import_documents_batch 处理：
    # - 验证必填字段
    # - 空标签去重
    # - 每个文档独立事务（创建+保存+索引）
    # - 部分失败处理
    batch_result = default_indexer.import_documents_batch(documents)
    
    # 提取结果
    success_count = batch_result['success_count']
    failed_count = batch_result['failed_count']
    final_results = batch_result['results']
    index_stats = batch_result.get('index_stats', {})
    
    # 收集失败文档信息
    failed_documents_info = [
        {
            'index': r['index'],
            'title': r.get('title', 'N/A'),
            'error': r.get('error', 'Unknown error')
        }
        for r in final_results
        if r['status'] == 'failed'
    ]
    
    # 更新任务记录
    try:
        job = IndexJob.query.get(job_id)
        if job:
            job.success_count = success_count
            job.failed_count = failed_count
            job.completed_at = datetime.utcnow()
            
            # 确定最终状态
            if success_count == 0 and failed_count > 0:
                job.status = 'failed'
            elif failed_count == 0:
                job.status = 'completed'
            else:
                job.status = 'partial'  # 部分成功
            
            job.set_failed_documents(failed_documents_info)
            job.message = f'Batch import completed: {success_count} success, {failed_count} failed'
            
            db.session.commit()
    except Exception as e:
        # 任务记录更新失败不影响主要结果
        pass
    
    # 构建响应
    response = {
        'job_id': job_id,
        'total_count': len(documents),
        'success_count': success_count,
        'failed_count': failed_count,
        'results': final_results,
        'index_stats': index_stats,
        'completed_at': datetime.utcnow().isoformat()
    }
    
    # 根据结果设置 HTTP 状态码
    if success_count == 0 and failed_count > 0:
        return jsonify(response), 500
    elif failed_count > 0:
        return jsonify(response), 207  # 207 Multi-Status
    else:
        return jsonify(response), 201


@api_bp.route('/documents/<int:document_id>', methods=['GET'])
def get_document(document_id):
    """
    获取单个文档详情
    """
    try:
        document = SearchDocument.query.get(document_id)
        
        if not document:
            return jsonify({
                'error': 'Document not found'
            }), 404
        
        return jsonify(document.to_dict())
        
    except Exception as e:
        return jsonify({
            'error': str(e)
        }), 500


@api_bp.route('/documents/<int:document_id>', methods=['PUT'])
def update_document(document_id):
    """
    更新文档接口
    
    请求体格式：
    {
        "title": "新标题",
        "content": "新正文",
        "doc_type": "新类型",
        "tags": ["新标签1", "新标签2"]
    }
    """
    data = request.get_json()
    
    if not data:
        return jsonify({
            'error': 'No data provided'
        }), 400
    
    try:
        document = SearchDocument.query.get(document_id)
        
        if not document:
            return jsonify({
                'error': 'Document not found'
            }), 404
        
        # 更新文档字段
        if 'title' in data:
            document.title = data['title']
        if 'content' in data:
            document.content = data['content']
        if 'doc_type' in data:
            document.doc_type = data['doc_type']
        if 'tags' in data:
            document.tags = ','.join(data['tags']) if data['tags'] else None
        
        # 更新索引
        update_result = default_indexer.update_index(document)
        
        if update_result['status'] != 'success':
            db.session.rollback()
            return jsonify({
                'error': f'Failed to update index: {update_result.get("error", "Unknown error")}'
            }), 500
        
        db.session.commit()
        
        return jsonify({
            'message': 'Document updated successfully',
            'document_id': document.id,
            'update_result': update_result
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'error': str(e)
        }), 500


@api_bp.route('/documents/<int:document_id>', methods=['DELETE'])
def delete_document(document_id):
    """
    删除文档接口
    
    同时从索引中清理相关数据
    """
    try:
        document = SearchDocument.query.get(document_id)
        
        if not document:
            return jsonify({
                'error': 'Document not found'
            }), 404
        
        # 从索引中删除
        remove_result = default_indexer.remove_from_index(document_id)
        
        if remove_result['status'] != 'success':
            db.session.rollback()
            return jsonify({
                'error': f'Failed to remove from index: {remove_result.get("error", "Unknown error")}'
            }), 500
        
        # 删除文档
        db.session.delete(document)
        db.session.commit()
        
        return jsonify({
            'message': 'Document deleted successfully',
            'document_id': document_id,
            'remove_result': remove_result
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'error': str(e)
        }), 500


@api_bp.route('/search', methods=['GET'])
def search():
    """
    关键词搜索接口
    
    查询参数：
    - q: 搜索关键词（必填）
    - doc_type: 按文档类型过滤（可选）
    - tags: 按标签过滤，多个标签用逗号分隔（可选）
    - limit: 返回结果数量限制，默认100（可选）
    - offset: 分页偏移量，默认0（可选）
    """
    query = request.args.get('q', '')
    doc_type = request.args.get('doc_type')
    tags_param = request.args.get('tags')
    limit = request.args.get('limit', 100, type=int)
    offset = request.args.get('offset', 0, type=int)
    
    if not query:
        return jsonify({
            'error': 'Search query is required'
        }), 400
    
    try:
        # 解析标签
        tags = [tag.strip() for tag in tags_param.split(',')] if tags_param else None
        
        # 执行搜索
        search_result = default_searcher.search(
            query=query,
            doc_type=doc_type,
            tags=tags,
            limit=limit,
            offset=offset
        )
        
        return jsonify(search_result)
        
    except Exception as e:
        return jsonify({
            'error': str(e)
        }), 500


@api_bp.route('/index/rebuild', methods=['POST'])
def rebuild_index():
    """
    重建索引接口
    
    清空现有索引并重新索引所有文档
    """
    try:
        # 检查是否有正在运行的重建任务
        running_jobs = IndexJob.query.filter_by(
            job_type='rebuild',
            status='running'
        ).count()
        
        if running_jobs > 0:
            return jsonify({
                'error': 'An index rebuild job is already running'
            }), 400
        
        # 执行重建
        rebuild_result = default_indexer.rebuild_index()
        
        return jsonify(rebuild_result)
        
    except Exception as e:
        return jsonify({
            'error': str(e)
        }), 500


@api_bp.route('/stats', methods=['GET'])
def get_stats():
    """
    获取索引统计信息
    """
    try:
        index_stats = default_indexer.get_index_stats()
        search_stats = default_searcher.search_stats()
        
        # 合并统计信息
        stats = {
            **index_stats,
            **search_stats,
            'recent_jobs': []
        }
        
        # 获取最近的索引任务
        recent_jobs = IndexJob.query.order_by(
            IndexJob.created_at.desc()
        ).limit(10).all()
        
        stats['recent_jobs'] = [job.to_dict() for job in recent_jobs]
        
        return jsonify(stats)
        
    except Exception as e:
        return jsonify({
            'error': str(e)
        }), 500


@api_bp.route('/documents', methods=['GET'])
def list_documents():
    """
    列出所有文档（用于管理和调试）
    
    查询参数：
    - limit: 返回结果数量限制，默认100（可选）
    - offset: 分页偏移量，默认0（可选）
    """
    limit = request.args.get('limit', 100, type=int)
    offset = request.args.get('offset', 0, type=int)
    
    try:
        # 按创建时间倒序排列
        documents = SearchDocument.query.order_by(
            SearchDocument.created_at.desc()
        ).offset(offset).limit(limit).all()
        
        total = SearchDocument.query.count()
        
        return jsonify({
            'total': total,
            'limit': limit,
            'offset': offset,
            'documents': [doc.to_dict() for doc in documents]
        })
        
    except Exception as e:
        return jsonify({
            'error': str(e)
        }), 500
