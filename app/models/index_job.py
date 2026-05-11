import json
from datetime import datetime
from app import db

class IndexJob(db.Model):
    __tablename__ = 'index_jobs'
    
    id = db.Column(db.Integer, primary_key=True)
    job_type = db.Column(db.String(50), nullable=False)  # 'rebuild', 'update', 'delete', 'batch_import'
    status = db.Column(db.String(20), nullable=False, default='pending')  # 'pending', 'running', 'completed', 'failed', 'partial'
    document_id = db.Column(db.Integer, db.ForeignKey('search_documents.id'), nullable=True)
    message = db.Column(db.Text, nullable=True)
    
    # 批量导入专用字段
    total_count = db.Column(db.Integer, nullable=True)
    success_count = db.Column(db.Integer, nullable=True)
    failed_count = db.Column(db.Integer, nullable=True)
    failed_documents = db.Column(db.Text, nullable=True)  # JSON 格式存储失败文档信息
    
    started_at = db.Column(db.DateTime, nullable=True)
    completed_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    document = db.relationship('SearchDocument', backref=db.backref('index_jobs', lazy='dynamic'))
    
    def set_failed_documents(self, failed_list):
        """
        设置失败文档列表（序列化为 JSON）
        
        Args:
            failed_list: 失败文档列表，每个元素包含 index, title, error 等字段
        """
        if failed_list:
            self.failed_documents = json.dumps(failed_list, ensure_ascii=False)
        else:
            self.failed_documents = None
    
    def get_failed_documents(self):
        """
        获取失败文档列表（从 JSON 反序列化）
        
        Returns:
            失败文档列表，如果没有则返回空列表
        """
        if self.failed_documents:
            try:
                return json.loads(self.failed_documents)
            except (json.JSONDecodeError, TypeError):
                return []
        return []
    
    def to_dict(self):
        return {
            'id': self.id,
            'job_type': self.job_type,
            'status': self.status,
            'document_id': self.document_id,
            'message': self.message,
            'total_count': self.total_count,
            'success_count': self.success_count,
            'failed_count': self.failed_count,
            'failed_documents': self.get_failed_documents(),
            'started_at': self.started_at.isoformat() if self.started_at else None,
            'completed_at': self.completed_at.isoformat() if self.completed_at else None,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }
    
    def __repr__(self):
        if self.job_type == 'batch_import':
            return f'<IndexJob {self.id}: {self.job_type} - {self.status} ({self.success_count}/{self.total_count} success)>'
        return f'<IndexJob {self.id}: {self.job_type} - {self.status}>'
