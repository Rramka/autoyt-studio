import os, re
import logging
from urllib.parse import urlparse, parse_qs, unquote
import httpx
from bs4 import BeautifulSoup
from .utils import log_search_provider_activity, SearchError

logger = logging.getLogger(__name__)

TIMEOUT_S = 20
UA = {"User-Agent": "Mozilla/5.0 AutoYT/1.0"}

def _dedupe_by_domain(items, max_n):
    seen, out = set(), []
    for it in items:
        dom = (urlparse(it["url"]).hostname or "").lower()
        dom = dom[4:] if dom.startswith("www.") else dom
        if dom in seen: 
            continue
        seen.add(dom)
        out.append(it)
        if len(out) >= max_n:
            break
    return out

def wiki_search(query: str, max_n: int):
    """Use Wikipedia REST Title Search; fall back to opensearch if needed."""
    logger.debug(f"Wikipedia search for: {query}")
    items = []
    
    try:
        with httpx.Client(timeout=TIMEOUT_S, headers=UA) as client:
            r = client.get(
                "https://en.wikipedia.org/w/rest.php/v1/search/title",
                params={"q": query, "limit": max_n*2, "lang": "en"},
                follow_redirects=True
            )
            if r.status_code == 200 and r.headers.get("content-type","").startswith("application/json"):
                js = r.json()
                for p in (js.get("pages") or []):
                    title = p.get("title") or p.get("key")
                    if not title: 
                        continue
                    url = "https://en.wikipedia.org/wiki/" + title.replace(" ", "_")
                    items.append({"title": title, "url": url})
                    
        log_search_provider_activity("wikipedia", query, len(items))
        
    except Exception as e:
        logger.warning(f"Wikipedia REST API failed: {e}")
        log_search_provider_activity("wikipedia", query, 0, str(e))
        items = []
        
    if not items:
        # very lightweight fallback
        logger.debug("Trying Wikipedia OpenSearch fallback")
        try:
            with httpx.Client(timeout=TIMEOUT_S, headers=UA) as client:
                r = client.get("https://en.wikipedia.org/w/api.php", params={
                    "action":"opensearch","search":query,"limit":max_n*2,"namespace":0,"format":"json"
                }, follow_redirects=True)
                if r.status_code == 200:
                    data = r.json()
                    titles, urls = data[1], data[3]
                    for t,u in zip(titles, urls):
                        if t and u and u.startswith("http"):
                            items.append({"title": t, "url": u})
                            
            log_search_provider_activity("wikipedia_opensearch", query, len(items))
            
        except Exception as e:
            logger.warning(f"Wikipedia OpenSearch fallback failed: {e}")
            log_search_provider_activity("wikipedia_opensearch", query, 0, str(e))
            
    return _dedupe_by_domain(items, max_n)

def bing_html_search(query: str, max_n: int):
    """Parse Bing HTML results (no API key)."""
    logger.debug(f"Bing HTML search for: {query}")
    items = []
    
    try:
        with httpx.Client(timeout=TIMEOUT_S, headers=UA) as client:
            r = client.get("https://www.bing.com/search", params={"q": query, "setlang":"en-us"}, follow_redirects=True)
            if r.status_code >= 400:
                logger.warning(f"Bing search returned status {r.status_code}")
                log_search_provider_activity("bing", query, 0, f"HTTP {r.status_code}")
                return []
                
            soup = BeautifulSoup(r.text, "lxml")
            for a in soup.select("li.b_algo h2 a, h2 a"):
                href = a.get("href","")
                title = a.get_text(" ", strip=True)
                if title and href.startswith("http"):
                    items.append({"title": title, "url": href})
                if len(items) >= max_n*3:
                    break
                    
        log_search_provider_activity("bing", query, len(items))
        
    except Exception as e:
        logger.warning(f"Bing search failed: {e}")
        log_search_provider_activity("bing", query, 0, str(e))
        return []
        
    return _dedupe_by_domain(items, max_n)

def ddg_html_search(query: str, max_n: int):
    """DuckDuckGo HTML endpoints with redirect handling."""
    logger.debug(f"DuckDuckGo HTML search for: {query}")
    items = []
    endpoints = [
        "https://html.duckduckgo.com/html/",
        "https://duckduckgo.com/html/",
        "https://lite.duckduckgo.com/lite/"
    ]
    
    try:
        for ep in endpoints:
            logger.debug(f"Trying DuckDuckGo endpoint: {ep}")
            with httpx.Client(timeout=TIMEOUT_S, headers=UA) as client:
                r = client.get(ep, params={"q": query, "kl":"wt-wt", "kp":"-1"}, follow_redirects=True)
                if r.status_code >= 400:
                    logger.debug(f"DuckDuckGo endpoint {ep} returned status {r.status_code}")
                    continue
                    
                soup = BeautifulSoup(r.text, "lxml")
                links = soup.select("a.result__a, a[href^='/l/?'], a.result-link")
                tmp = []
                
                for a in links:
                    href = a.get("href","")
                    title = a.get_text(" ", strip=True)
                    if not title: 
                        continue
                    if href.startswith("/l/?"):
                        qs = parse_qs(urlparse(href).query)
                        href = unquote(qs.get("uddg",[href])[0])
                    if href.startswith("http"):
                        tmp.append({"title": title, "url": href})
                    if len(tmp) >= max_n*3:
                        break
                        
                if tmp:
                    items = tmp
                    logger.debug(f"Successfully got results from {ep}")
                    break
                    
        log_search_provider_activity("duckduckgo", query, len(items))
        
    except Exception as e:
        logger.warning(f"DuckDuckGo search failed: {e}")
        log_search_provider_activity("duckduckgo", query, 0, str(e))
        return []
        
    return _dedupe_by_domain(items, max_n)

def search_urls(query: str, max_n: int = 5):
    """
    Aggregate across providers based on SEARCH_ORDER env var.
    Default: wiki,bing,ddg
    """
    logger.info(f"Searching for: {query} (max {max_n} results)")
    
    order = os.environ.get("SEARCH_ORDER", "wiki,bing,ddg").split(",")
    providers = {
        "wiki": wiki_search,
        "bing": bing_html_search,
        "ddg":  ddg_html_search,
    }
    
    results = []
    seen_urls = set()
    
    for key in order:
        provider_name = key.strip().lower()
        fn = providers.get(provider_name)
        
        if not fn:
            logger.warning(f"Unknown search provider: {provider_name}")
            continue
            
        logger.debug(f"Trying provider: {provider_name}")
        batch = fn(query, max_n)
        
        for it in batch:
            if it["url"] in seen_urls:
                continue
            seen_urls.add(it["url"])
            results.append(it)
            if len(results) >= max_n:
                break
                
        if len(results) >= max_n:
            break
            
    logger.info(f"Search completed: {len(results)} unique results from {len(order)} providers")
    return results
