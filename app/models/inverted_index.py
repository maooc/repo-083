from datetime import datetime
from app import db

class InvertedIndex(db.Model):
    __tablename__ = 'inverted_index'
    
    id = db.Column(db.Integer, primary_key=True)
    term_id = db.Column(db.Integer, db.ForeignKey('search_terms.id'), nullable=False, index=True)
    document_id = db.Column(db.Integer, db.ForeignKey('search_documents.id'), nullable=False, index=True)
    field_type = db.Column(db.String(20), nullable=False)  # 'title' 或 'content'
    occurrences = db.Column(db.Integer, default=0)
    positions = db.Column(db.Text, nullable=True)  # JSON 格式存储位置信息
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    __table_args__ = (
        db.UniqueConstraint('term_id', 'document_id', 'field_type', name='_term_document_field_uc'),
    )
    
    term = db.relationship('SearchTerm', backref=db.backref('index_entries', lazy='dynamic', cascade='all, delete-orphan'))
    document = db.relationship('SearchDocument', backref=db.backref('index_entries', lazy='dynamic', cascade='all, delete-orphan'))
    
    def to_dict(self):
        return {
            'id': self.id,
            'term_id': self.term_id,
            'document_id': self.document_id,
            'field_type': self.field_type,
            'occurrences': self.occurrences,
            'positions': self.positions,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }
    
    def __repr__(self):
        return f'<InvertedIndex term_id={self.term_id}, doc_id={self.document_id}, field={self.field_type}>'
