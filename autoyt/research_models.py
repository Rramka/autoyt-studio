from datetime import datetime, timezone
from .extensions import db

class ResearchOutput(db.Model):
    __tablename__ = "research_outputs"
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    project_id = db.Column(db.String(36), db.ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False)
    task_id = db.Column(db.String(36), db.ForeignKey("tasks.id", ondelete="CASCADE"), index=True, nullable=True)
    sources_json = db.Column(db.Text, nullable=False)  # JSON list
    facts_json = db.Column(db.Text, nullable=False)    # JSON list
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
