import json
import logging
from flask import Blueprint, jsonify, current_app
from ..research_models import ResearchOutput
from ..utils import handle_errors, log_request_info

logger = logging.getLogger(__name__)
bp = Blueprint("research", __name__, url_prefix="/projects")

@bp.get("/<project_id>/research")
@handle_errors
def get_research(project_id):
    log_request_info()
    logger.info(f"Retrieving research for project: {project_id}")
    
    try:
        r = ResearchOutput.query.filter_by(project_id=project_id).order_by(ResearchOutput.created_at.desc()).first()
        
        if not r:
            logger.info(f"No research found for project: {project_id}")
            return jsonify({"status": "EMPTY"}), 404
            
        logger.info(f"Retrieved research output {r.id} for project {project_id}")
        
        return jsonify({
            "project_id": project_id,
            "sources": json.loads(r.sources_json),
            "facts": json.loads(r.facts_json),
            "created_at": r.created_at.isoformat()
        })
        
    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse research JSON for project {project_id}: {e}")
        return jsonify({"error": "Invalid research data format"}), 500
    except Exception as e:
        logger.error(f"Failed to retrieve research for project {project_id}: {e}", exc_info=True)
        raise
