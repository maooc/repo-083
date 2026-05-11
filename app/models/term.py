from datetime import datetime
from app import db

class SearchTerm(db.Model):
    __tablename__ = 'search_terms'
    
    id = db.Column(db.Integer, primary_key=True)
    term = db.Column(db.String(255), nullable=False, unique=True, index=True)
    document_count = db.Column(db.Integer, default=0)
    total_occurrences = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'term': self.term,
            'document_count': self.document_count,
            'total_occurrences': self.total_occurrences,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }
    
    def __repr__(self):
        return f'<SearchTerm {self.id}: {self.term}>'
