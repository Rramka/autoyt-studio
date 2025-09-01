import json, re, time
import logging
from urllib.parse import urlparse
import httpx
import trafilatura
from bs4 import BeautifulSoup

from ..models import Task, Project
from ..research_models import ResearchOutput
from ..extensions import db
from ..sse import publish
from ..search_providers import search_urls
from ..utils import log_research_activity, log_search_provider_activity, log_url_fetch_activity, ResearchError
from ..config import Config

logger = logging.getLogger(__name__)

MAX_SOURCES = Config.MAX_SOURCES
TIMEOUT_S = Config.SEARCH_TIMEOUT
HARD_DEADLINE_S = Config.HARD_DEADLINE_S

PAYWALL_HINTS = [
    "subscribe to read","subscribe now","subscription","sign in to continue",
    "for subscribers","purchase a subscription","already a subscriber",
    "enable javascript and cookies","paywall","content is available to subscribers"
]
TRUST_HIGH_DOMAINS = (".gov",".edu","nasa.gov","esa.int","who.int","un.org","nih.gov","noaa.gov")

def reliability_for(url: str) -> str:
    host = (urlparse(url).hostname or "").lower()
    if host.endswith(TRUST_HIGH_DOMAINS) or host.split(".")[-1] in {"gov","edu","int"}: 
        return "high"
    return "med" if host.split(".")[-1] in {"com","org","net"} else "low"

def looks_paywalled(text: str) -> bool:
    return any(h in (text or "").lower() for h in PAYWALL_HINTS)

def clean_text(txt: str) -> str:
    return re.sub(r"\s+", " ", txt or "").strip()

def fetch_url(url: str) -> str:
    logger.debug(f"Fetching URL: {url}")
    
    try:
        with httpx.Client(timeout=TIMEOUT_S, headers={"User-Agent":"Mozilla/5.0 AutoYT/1.0"}) as client:
            r = client.get(url, follow_redirects=True)
            r.raise_for_status()
            
            if "html" not in r.headers.get("content-type","").lower():
                logger.debug(f"Non-HTML content type: {r.headers.get('content-type')}")
                log_url_fetch_activity(url, False, error="Non-HTML content")
                return ""
                
            html = r.text
            content_length = len(html)
            
            # Try trafilatura first
            extracted = trafilatura.extract(html, include_comments=False, include_tables=False, favor_recall=True)
            if extracted and not looks_paywalled(extracted):
                logger.debug(f"Successfully extracted content with trafilatura ({len(extracted)} chars)")
                log_url_fetch_activity(url, True, content_length)
                return clean_text(extracted)
                
            # Fallback to BeautifulSoup
            logger.debug("Trafilatura failed, trying BeautifulSoup fallback")
            soup = BeautifulSoup(html, "lxml")
            for s in soup(["script","style","noscript","header","footer","aside","nav"]): 
                s.decompose()
            text = soup.get_text(" ")
            
            if text and not looks_paywalled(text):
                logger.debug(f"Successfully extracted content with BeautifulSoup ({len(text)} chars)")
                log_url_fetch_activity(url, True, content_length)
                return clean_text(text)
            else:
                logger.warning(f"Content appears to be paywalled or empty: {url}")
                log_url_fetch_activity(url, False, error="Paywalled or empty content")
                
    except httpx.TimeoutException:
        logger.warning(f"Timeout fetching URL: {url}")
        log_url_fetch_activity(url, False, error="Timeout")
    except httpx.HTTPStatusError as e:
        logger.warning(f"HTTP error {e.response.status_code} fetching URL: {url}")
        log_url_fetch_activity(url, False, error=f"HTTP {e.response.status_code}")
    except Exception as e:
        logger.warning(f"Error fetching URL {url}: {e}")
        log_url_fetch_activity(url, False, error=str(e))
        
    return ""

def split_sentences(text: str):
    parts = re.split(r'(?<=[.!?])\s+(?=[A-Z0-9])', text or "")
    return [p.strip() for p in parts if 40 <= len(p) <= 300]

def score_sentence(sent: str, terms):
    s = sent.lower()
    tf = sum(s.count(t) for t in terms)
    numerals = 1 if re.search(r"\d", sent) else 0
    proper = min(3, len(re.findall(r"\b[A-Z][a-z]{2,}\b", sent)))
    return tf*2 + numerals + 0.5*proper

def extract_facts_for(text: str, topic: str, max_facts: int = 3):
    logger.debug(f"Extracting facts from text ({len(text)} chars) for topic: {topic}")
    
    sents = split_sentences(text)[:120]
    terms = [w.lower() for w in re.findall(r"[A-Za-z]{4,}", topic)][:6]
    
    logger.debug(f"Split into {len(sents)} sentences, using terms: {terms}")
    
    scored = sorted(((score_sentence(s, terms), s) for s in sents), reverse=True)
    uniq, seen = [], set()
    
    for _, s in scored:
        k = s[:60]
        if k in seen: 
            continue
        seen.add(k)
        uniq.append(s)
        if len(uniq) >= max_facts: 
            break
            
    logger.debug(f"Extracted {len(uniq)} facts")
    return uniq

def summarize(text: str, limit_chars=350):
    sents = split_sentences(text)
    if not sents: 
        return ""
    out = " ".join(sents[:3])
    return out if len(out) <= limit_chars else out[:limit_chars].rsplit(" ",1)[0]+"…"

def run(task: Task, project: Project):
    start = time.monotonic()
    topic = project.topic
    
    log_research_activity(project.id, task.id, "started", f"Topic: {topic}")
    
    publish("task_status_changed", {
        "task_id": task.id, 
        "project_id": project.id, 
        "kind": task.kind, 
        "from": task.status, 
        "to": "RUNNING"
    })
    
    task.status = "RUNNING"
    db.session.commit()

    try:
        logger.info(f"Starting research for project {project.id} (topic: {topic})")
        
        # Search for URLs
        log_research_activity(project.id, task.id, "searching", f"Query: {topic}")
        results = search_urls(topic, MAX_SOURCES)
        
        if not results:
            raise ResearchError("No search results found", "NO_RESULTS")
            
        logger.info(f"Found {len(results)} search results")
        
        sources, all_facts = [], []

        for i, r in enumerate(results):
            if time.monotonic() - start > HARD_DEADLINE_S:
                logger.warning(f"Research task hit hard deadline after processing {i} sources")
                break
                
            logger.debug(f"Processing source {i+1}/{len(results)}: {r['url']}")
            
            body = fetch_url(r["url"])
            if not body: 
                logger.debug(f"Skipping source {i+1} - no extractable content")
                continue
                
            smry = summarize(body)
            rel = reliability_for(r["url"])
            
            sources.append({
                "title": r["title"], 
                "url": r["url"], 
                "summary": smry, 
                "reliability": rel
            })
            
            logger.debug(f"Added source {i+1}: {r['title']} (reliability: {rel})")
            
            # Extract facts from this source
            facts = extract_facts_for(body, topic, max_facts=2)
            for f in facts:
                all_facts.append({"text": f, "source_index": len(sources)-1})
                
            if len(sources) >= MAX_SOURCES:
                logger.info(f"Reached maximum sources limit ({MAX_SOURCES})")
                break

        if not sources:
            raise ResearchError("No extractable content from top results", "NO_EXTRACTABLE_CONTENT")

        logger.info(f"Research completed successfully: {len(sources)} sources, {len(all_facts)} facts")
        
        # Save research output
        ro = ResearchOutput(
            project_id=project.id, 
            task_id=task.id,
            sources_json=json.dumps(sources), 
            facts_json=json.dumps(all_facts)
        )
        db.session.add(ro)
        
        task.status = "DONE"
        task.error = None
        db.session.commit()

        log_research_activity(project.id, task.id, "completed", f"{len(sources)} sources, {len(all_facts)} facts")
        
        publish("artifact_research_ready", {
            "project_id": project.id, 
            "task_id": task.id, 
            "artifact": "research"
        })
        publish("task_status_changed", {
            "task_id": task.id, 
            "project_id": project.id, 
            "kind": task.kind, 
            "from": "RUNNING", 
            "to": "DONE"
        })
        
    except Exception as e:
        logger.error(f"Research task failed for project {project.id}: {e}", exc_info=True)
        
        task.status = "FAILED"
        task.tries = (task.tries or 0) + 1
        task.error = f"{type(e).__name__}: {e}"
        db.session.commit()
        
        log_research_activity(project.id, task.id, "failed", str(e))
        
        publish("task_status_changed", {
            "task_id": task.id, 
            "project_id": project.id, 
            "kind": task.kind, 
            "from": "RUNNING",
            "to": "FAILED"
        })
