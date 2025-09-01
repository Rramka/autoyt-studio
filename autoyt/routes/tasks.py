import json
import logging
from flask import Blueprint, jsonify, request, current_app
from ..extensions import db
from ..models import Task, Project
from ..planner import plan_for_project, on_task_done
from ..sse import publish
from ..utils import handle_errors, log_request_info, log_task_progress

logger = logging.getLogger(__name__)
bp = Blueprint("tasks", __name__, url_prefix="/")

@bp.get("tasks")
@handle_errors
def all_tasks():
    log_request_info()
    logger.info("Listing all tasks")
    
    items = Task.query.order_by(Task.created_at.desc()).all()
    logger.info(f"Retrieved {len(items)} tasks")
    
    return jsonify([t.to_dict() for t in items])

@bp.get("projects/<project_id>/tasks")
@handle_errors
def project_tasks(project_id):
    log_request_info()
    logger.info(f"Listing tasks for project: {project_id}")
    
    items = Task.query.filter_by(project_id=project_id).order_by(Task.created_at.asc()).all()
    logger.info(f"Retrieved {len(items)} tasks for project {project_id}")
    
    return jsonify([t.to_dict() for t in items])

@bp.post("projects/<project_id>/plan")
@handle_errors
def plan(project_id):
    log_request_info()
    logger.info(f"Planning tasks for project: {project_id}")
    
    proj = Project.query.get_or_404(project_id)
    logger.info(f"Found project: {proj.topic}")
    
    try:
        created = plan_for_project(proj)
        logger.info(f"Created {len(created)} new tasks for project {project_id}")
        
        return jsonify({"created": [t.to_dict() for t in created]}), 201
        
    except Exception as e:
        logger.error(f"Failed to plan tasks for project {project_id}: {e}", exc_info=True)
        raise

@bp.post("tasks/<task_id>/status")
@handle_errors
def set_status(task_id):
    log_request_info()
    
    data = request.get_json(silent=True) or {}
    new_status = (data.get("status") or "").upper().strip()
    
    valid_statuses = {"PENDING", "BLOCKED", "QUEUED", "RUNNING", "DONE", "FAILED", "SKIPPED"}
    if new_status not in valid_statuses:
        logger.warning(f"Invalid task status requested: {new_status}")
        return jsonify({"error": "invalid status"}), 400

    logger.info(f"Updating task {task_id} status to: {new_status}")
    
    try:
        t = Task.query.get_or_404(task_id)
        prev_status = t.status
        
        log_task_progress(t.id, t.project_id, t.kind, new_status, f"Status change from {prev_status}")
        
        t.status = new_status
        if new_status == "FAILED":
            t.tries = (t.tries or 0) + 1
            logger.warning(f"Task {task_id} marked as failed (attempt {t.tries})")
        
        db.session.commit()
        
        publish("task_status_changed", {
            "task_id": t.id, 
            "project_id": t.project_id, 
            "kind": t.kind, 
            "from": prev_status, 
            "to": new_status
        })

        if new_status == "DONE":
            logger.info(f"Task {task_id} completed, checking dependent tasks")
            on_task_done(t.project_id, t.kind)
            
        return jsonify(t.to_dict())
        
    except Exception as e:
        logger.error(f"Failed to update task {task_id} status: {e}", exc_info=True)
        db.session.rollback()
        raise
