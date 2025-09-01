import json
import logging
import queue
from typing import Dict, Any
from flask import Blueprint, Response, stream_with_context, current_app

logger = logging.getLogger(__name__)
sse_bp = Blueprint("sse", __name__)

_subscribers = set()

def publish(event: str, data: Dict[str, Any]):
    """Publish an event to all connected SSE subscribers"""
    if not _subscribers:
        logger.debug(f"No SSE subscribers for event: {event}")
        return
        
    # Dispatch to all live subscribers; drop stale ones
    dead = []
    payload = f"event: {event}\ndata: {json.dumps(data)}\n\n".encode("utf-8")
    
    logger.debug(f"Publishing event '{event}' to {len(_subscribers)} subscribers")
    
    for q in list(_subscribers):
        try:
            q.put_nowait(payload)
        except Exception as e:
            logger.debug(f"Removing dead SSE subscriber: {e}")
            dead.append(q)
            
    for q in dead:
        _subscribers.discard(q)
        
    if dead:
        logger.info(f"Removed {len(dead)} dead SSE subscribers")

@sse_bp.get("/events")
def events():
    """SSE endpoint for real-time updates"""
    logger.info("New SSE connection established")
    
    q: "queue.Queue[bytes]" = queue.Queue(maxsize=10)
    _subscribers.add(q)

    @stream_with_context
    def gen():
        # initial ping so EventSource becomes 'open'
        yield b": ping\n\n"
        logger.debug("SSE stream started")
        
        try:
            while True:
                chunk = q.get()
                yield chunk
        except Exception as e:
            logger.warning(f"SSE stream error: {e}")
        finally:
            _subscribers.discard(q)
            logger.info("SSE connection closed")

    return Response(gen(), mimetype="text/event-stream", headers={
        "Cache-Control": "no-cache",
        "X-Accel-Buffering": "no"
    })
