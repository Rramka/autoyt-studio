#!/usr/bin/env python3
import time, os, sys, traceback
import logging
from contextlib import contextmanager

from autoyt import create_app
from autoyt.extensions import db
from autoyt.models import Task, Project
from autoyt.agents import researcher
from autoyt.utils import log_task_progress, TaskError
from autoyt.config import Config

# Setup logging for worker
logging.basicConfig(
    level=getattr(logging, os.environ.get("LOG_LEVEL", "INFO").upper()),
    format='%(asctime)s %(levelname)s [%(name)s:%(lineno)d] %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger(__name__)

POLL_SEC = Config.WORKER_POLL_SEC

@contextmanager
def appctx():
    app = create_app()
    with app.app_context():
        yield

def claim_next_task():
    """Claim the next available task for processing"""
    try:
        task = Task.query.filter_by(status="QUEUED").order_by(Task.priority.asc(), Task.created_at.asc()).first()
        if task:
            logger.info(f"Claimed task {task.id} ({task.kind}) for project {task.project_id}")
        return task
    except Exception as e:
        logger.error(f"Error claiming next task: {e}", exc_info=True)
        return None

def run_task(t: Task):
    """Execute a task with proper error handling and logging"""
    logger.info(f"Starting task {t.id} ({t.kind}) for project {t.project_id}")
    
    try:
        p = Project.query.get(t.project_id)
        if not p:
            logger.error(f"Project {t.project_id} not found for task {t.id}")
            t.status = "FAILED"
            t.error = "Project not found."
            db.session.commit()
            return
            
        log_task_progress(t.id, t.project_id, t.kind, "RUNNING", "Task execution started")
        
        if t.kind == "RESEARCH":
            logger.info(f"Running research task for project: {p.topic}")
            researcher.run(t, p)
        else:
            logger.info(f"Skipping unimplemented task type: {t.kind}")
            t.status = "SKIPPED"
            db.session.commit()
            log_task_progress(t.id, t.project_id, t.kind, "SKIPPED", "Task type not implemented")
            
    except Exception as e:
        logger.error(f"Task {t.id} failed: {e}", exc_info=True)
        
        # Update task status
        t.status = "FAILED"
        t.tries = (t.tries or 0) + 1
        t.error = f"{type(e).__name__}: {str(e)}"
        
        try:
            db.session.commit()
            log_task_progress(t.id, t.project_id, t.kind, "FAILED", f"Error: {str(e)}")
        except Exception as commit_error:
            logger.error(f"Failed to commit task failure: {commit_error}", exc_info=True)
            db.session.rollback()

def main():
    """Main worker loop with comprehensive error handling"""
    logger.info("AutoYT Worker starting up...")
    logger.info(f"Configuration: POLL_SEC={POLL_SEC}, MAX_SOURCES={Config.MAX_SOURCES}")
    
    with appctx():
        logger.info("Worker initialized successfully")
        
        while True:
            try:
                t = claim_next_task()
                if t:
                    try:
                        run_task(t)
                    except Exception as e:
                        logger.error(f"Unhandled error in task execution: {e}", exc_info=True)
                        # Task error handling is done in run_task()
                else:
                    # No tasks available, sleep
                    time.sleep(POLL_SEC)
                    
            except KeyboardInterrupt:
                logger.info("Worker interrupted by user")
                break
            except Exception as e:
                logger.error(f"Critical worker error: {e}", exc_info=True)
                # Continue running despite errors
                time.sleep(POLL_SEC)
                
    logger.info("Worker shutting down")

if __name__ == "__main__":
    main()
