import logging
from flask import Blueprint, request, jsonify, current_app
from ..extensions import db
from ..models import Project
from ..sse import publish
from ..planner import plan_for_project
from ..utils import handle_errors, log_request_info, format_error_response

logger = logging.getLogger(__name__)
bp = Blueprint("projects", __name__, url_prefix="/projects")

@bp.get("")
@handle_errors
def list_projects():
    log_request_info()
    logger.info("Listing all projects")
    
    items = Project.query.order_by(Project.created_at.desc()).all()
    logger.info(f"Retrieved {len(items)} projects")
    
    return jsonify([p.to_dict() for p in items])

@bp.post("")
@handle_errors
def create_project():
    log_request_info()
    
    data = request.get_json(silent=True) or {}
    topic = (data.get("topic") or "").strip()
    
    if not topic:
        logger.warning("Project creation failed: Missing topic")
        return jsonify({"error": "Missing 'topic'"}), 400

    # Validate target duration
    td = data.get("target_duration_s")
    if td is not None:
        try:
            td = int(td)
            if td < 60 or td > 1800:
                logger.warning(f"Project creation failed: Invalid target_duration_s {td}")
                return jsonify({"error": "target_duration_s must be 60..1800"}), 400
        except ValueError:
            logger.warning(f"Project creation failed: target_duration_s not an integer: {td}")
            return jsonify({"error": "target_duration_s must be int"}), 400

    logger.info(f"Creating project with topic: '{topic}'")
    
    try:
        proj = Project(
            topic=topic, 
            target_duration_s=td, 
            language=(data.get("language") or "en")
        )
        db.session.add(proj)
        db.session.commit()
        
        logger.info(f"Project created successfully: {proj.id}")
        
        publish("project_created", proj.to_dict())
        plan_for_project(proj)
        
        return jsonify(proj.to_dict()), 201
        
    except Exception as e:
        logger.error(f"Failed to create project: {e}", exc_info=True)
        db.session.rollback()
        raise

@bp.delete("/<project_id>")
@handle_errors
def delete_project(project_id):
    log_request_info()
    logger.info(f"Deleting project: {project_id}")
    
    from ..models import Task
    from ..research_models import ResearchOutput

    proj = Project.query.get_or_404(project_id)
    logger.info(f"Found project to delete: {proj.topic}")

    try:
        # Explicitly delete dependents (works on SQLite & Postgres)
        research_deleted = ResearchOutput.query.filter_by(project_id=project_id).delete()
        tasks_deleted = Task.query.filter_by(project_id=project_id).delete()
        
        db.session.delete(proj)
        db.session.commit()
        
        logger.info(f"Project deleted successfully. Removed {research_deleted} research outputs and {tasks_deleted} tasks")
        
        publish("project_deleted", {"project_id": project_id})
        return jsonify({"ok": True})
        
    except Exception as e:
        logger.error(f"Failed to delete project {project_id}: {e}", exc_info=True)
        db.session.rollback()
        raise
