import logging
import traceback
from contextlib import contextmanager
from functools import wraps
from flask import current_app, request, jsonify
from sqlalchemy.exc import SQLAlchemyError
from .extensions import db

logger = logging.getLogger(__name__)

@contextmanager
def db_session():
    """Context manager for database sessions with automatic rollback on error"""
    try:
        yield db.session
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        logger.error(f"Database session error: {e}")
        raise

def handle_errors(f):
    """Decorator to handle errors in route handlers"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        try:
            return f(*args, **kwargs)
        except SQLAlchemyError as e:
            logger.error(f"Database error in {f.__name__}: {e}")
            return jsonify({"error": "Database error occurred"}), 500
        except ValueError as e:
            logger.warning(f"Validation error in {f.__name__}: {e}")
            return jsonify({"error": str(e)}), 400
        except Exception as e:
            logger.error(f"Unexpected error in {f.__name__}: {e}", exc_info=True)
            return jsonify({"error": "Internal server error"}), 500
    return decorated_function

def log_request_info():
    """Log request information for debugging"""
    if current_app.logger.isEnabledFor(logging.DEBUG):
        current_app.logger.debug(
            f"Request: {request.method} {request.path} "
            f"from {request.remote_addr} "
            f"User-Agent: {request.headers.get('User-Agent', 'Unknown')}"
        )

def log_task_progress(task_id: str, project_id: str, kind: str, status: str, message: str = ""):
    """Log task progress with structured information"""
    logger.info(
        f"Task progress - ID: {task_id}, Project: {project_id}, "
        f"Kind: {kind}, Status: {status}, Message: {message}"
    )

def log_research_activity(project_id: str, task_id: str, activity: str, details: str = ""):
    """Log research-specific activities"""
    logger.info(
        f"Research activity - Project: {project_id}, Task: {task_id}, "
        f"Activity: {activity}, Details: {details}"
    )

def log_search_provider_activity(provider: str, query: str, results_count: int, error: str = None):
    """Log search provider activities"""
    if error:
        logger.warning(f"Search provider {provider} error for query '{query}': {error}")
    else:
        logger.info(f"Search provider {provider} returned {results_count} results for query '{query}'")

def log_url_fetch_activity(url: str, success: bool, content_length: int = 0, error: str = None):
    """Log URL fetching activities"""
    if success:
        logger.debug(f"Successfully fetched URL {url} ({content_length} bytes)")
    else:
        logger.warning(f"Failed to fetch URL {url}: {error}")

class AutoYTError(Exception):
    """Base exception class for AutoYT application"""
    def __init__(self, message: str, error_code: str = None, details: dict = None):
        super().__init__(message)
        self.message = message
        self.error_code = error_code
        self.details = details or {}

class TaskError(AutoYTError):
    """Exception raised when task processing fails"""
    pass

class ResearchError(AutoYTError):
    """Exception raised when research operations fail"""
    pass

class SearchError(AutoYTError):
    """Exception raised when search operations fail"""
    pass

def format_error_response(error: Exception, include_traceback: bool = False) -> dict:
    """Format error response for API endpoints"""
    response = {
        "error": str(error),
        "error_type": type(error).__name__
    }
    
    if hasattr(error, 'error_code'):
        response["error_code"] = error.error_code
    
    if hasattr(error, 'details'):
        response["details"] = error.details
    
    if include_traceback and current_app.debug:
        response["traceback"] = traceback.format_exc()
    
    return response
