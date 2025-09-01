import json
import logging
from typing import List, Dict
from .extensions import db
from .models import Task, Project
from .sse import publish
from .utils import log_task_progress

logger = logging.getLogger(__name__)

# MVP task graph (from backlog P-03..P-13)
TASK_SPECS: List[Dict] = [
    {"kind": "RESEARCH",    "depends_on": []},
    {"kind": "SCRIPT",      "depends_on": ["RESEARCH"]},
    {"kind": "FACTCHECK",   "depends_on": ["SCRIPT"]},
    {"kind": "STYLE_EDIT",  "depends_on": ["SCRIPT"]},
    {"kind": "STORYBOARD",  "depends_on": ["SCRIPT"]},
    {"kind": "SEO",         "depends_on": ["SCRIPT"]},
]

def plan_for_project(project: Project, max_retries: int = 3) -> List[Task]:
    """Idempotently create the MVP task graph, set status:
       - no deps  -> QUEUED
       - has deps -> BLOCKED
    """
    logger.info(f"Planning tasks for project {project.id} ({project.topic})")
    
    try:
        existing = {t.kind for t in Task.query.filter_by(project_id=project.id).all()}
        logger.info(f"Found {len(existing)} existing tasks: {list(existing)}")
        
        created: List[Task] = []

        for spec in TASK_SPECS:
            if spec["kind"] in existing:
                logger.debug(f"Task {spec['kind']} already exists, skipping")
                continue
                
            deps = spec.get("depends_on", [])
            status = "QUEUED" if not deps else "BLOCKED"
            
            logger.info(f"Creating task {spec['kind']} with status {status} (deps: {deps})")
            
            t = Task(
                project_id=project.id,
                kind=spec["kind"],
                status=status,
                priority=100,
                tries=0,
                max_retries=max_retries,
                depends_on=json.dumps(deps),
            )
            db.session.add(t)
            created.append(t)

        if created:
            db.session.commit()
            logger.info(f"Created {len(created)} new tasks for project {project.id}")
            
            # Notify UI that tasks were created; front-end can refetch
            publish("tasks_planned", {"project_id": project.id, "created": [t.kind for t in created]})
            
            # Also announce which ones were queued
            queued = [t.kind for t in created if t.status == "QUEUED"]
            if queued:
                logger.info(f"Queued tasks: {queued}")
                publish("tasks_queued", {"project_id": project.id, "queued": queued})
        else:
            logger.info("No new tasks created (all already exist)")
            
        return created
        
    except Exception as e:
        logger.error(f"Failed to plan tasks for project {project.id}: {e}", exc_info=True)
        db.session.rollback()
        raise

def on_task_done(project_id: str, finished_kind: str):
    """When a task finishes, unblocks dependents. If a dependent
       has all deps satisfied, set it to QUEUED and emit event.
    """
    logger.info(f"Task {finished_kind} completed for project {project_id}, checking dependents")
    
    try:
        import json as _json
        dependents = Task.query.filter_by(project_id=project_id, status="BLOCKED").all()
        logger.info(f"Found {len(dependents)} blocked dependents to check")
        
        made_queue = []
        # Compute which kinds are DONE now
        done_kinds = {t.kind for t in Task.query.filter_by(project_id=project_id, status="DONE").all()}
        done_kinds.add(finished_kind)
        
        logger.info(f"Completed task kinds: {list(done_kinds)}")

        for t in dependents:
            deps = set(_json.loads(t.depends_on or "[]"))
            logger.debug(f"Task {t.kind} depends on: {list(deps)}")
            
            if deps.issubset(done_kinds):
                logger.info(f"Unblocking task {t.kind} (all dependencies satisfied)")
                t.status = "QUEUED"
                made_queue.append(t.kind)
                log_task_progress(t.id, t.project_id, t.kind, "QUEUED", "Dependencies satisfied")

        if made_queue:
            db.session.commit()
            logger.info(f"Unblocked and queued tasks: {made_queue}")
            publish("tasks_queued", {"project_id": project_id, "queued": made_queue})
        else:
            logger.info("No tasks were unblocked")
            
    except Exception as e:
        logger.error(f"Failed to process task completion for project {project_id}: {e}", exc_info=True)
        db.session.rollback()
        raise
