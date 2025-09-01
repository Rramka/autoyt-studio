import uuid
from datetime import datetime, timezone
from .extensions import db

class Project(db.Model):
    __tablename__ = "projects"
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = db.Column(db.String(36), nullable=True)
    topic = db.Column(db.Text, nullable=False)
    target_duration_s = db.Column(db.Integer)
    language = db.Column(db.Text, default="en")
    style_json = db.Column(db.Text, default="{}")
    status = db.Column(db.String(32), nullable=False, default="QUEUED")
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    def to_dict(self):
        return {
            "id": self.id,
            "topic": self.topic,
            "target_duration_s": self.target_duration_s,
            "language": self.language,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

class Task(db.Model):
    __tablename__ = "tasks"
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id = db.Column(db.String(36), db.ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False)
    kind = db.Column(db.String(64), nullable=False)  # e.g., RESEARCH, SCRIPT, FACTCHECK, STYLE_EDIT, STORYBOARD, SEO
    status = db.Column(db.String(16), nullable=False, default="PENDING")  # PENDING,BLOCKED,QUEUED,RUNNING,DONE,FAILED,SKIPPED
    priority = db.Column(db.Integer, default=100)
    tries = db.Column(db.Integer, default=0)
    max_retries = db.Column(db.Integer, default=3)
    depends_on = db.Column(db.Text, default="[]")  # JSON list of kinds
    run_after = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    error = db.Column(db.Text, nullable=True)

    def to_dict(self):
        return {
            "id": self.id,
            "project_id": self.project_id,
            "kind": self.kind,
            "status": self.status,
            "priority": self.priority,
            "tries": self.tries,
            "max_retries": self.max_retries,
            "depends_on": self.depends_on,
            "run_after": self.run_after.isoformat() if self.run_after else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "error": self.error,
        }
