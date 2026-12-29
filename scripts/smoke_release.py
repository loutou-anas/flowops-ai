"""Validate the release gateway from inside API container; no credentials needed."""
import json
import re
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler
from urllib.error import HTTPError

BASE="http://frontend:5173"

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None

opener=build_opener(ProxyHandler({}),NoRedirect())

def get(path, expected, body=None):
    request=Request(BASE+path,data=body,headers={"Content-Type":"application/json"} if body else {})
    try:
        with opener.open(request,timeout=10) as response:
            assert response.status==expected,(path,response.status,expected)
            return response.headers,response.read()
    except HTTPError as response:
        assert response.code==expected,(path,response.code,expected)
        return response.headers,response.read()

headers,html=get("/",200)
page=html.decode("utf-8")
assert "FlowOps AI" in page
assert "/src/main.tsx" not in page and "/@vite/client" not in page
assert "frame-ancestors 'none'" in headers["Content-Security-Policy"]
assert headers["X-Content-Type-Options"]=="nosniff"
assert headers["X-Frame-Options"]=="DENY"
assert "no-cache" in headers.get("Cache-Control","")
assets=re.findall(r'(?:src|href)="(/assets/[^"]+)"',page)
assert any(asset.endswith(".js") for asset in assets)
assert any(asset.endswith(".css") for asset in assets)
for path in assets:
    h,content=get(path,200)
    assert content and "max-age=31536000" in h.get("Cache-Control","")
    assert "frame-ancestors 'none'" in h["Content-Security-Policy"]
print("Passed: compiled static HTML, JavaScript/CSS, cache policy, security headers.")

assert json.loads(get("/health",200)[1])["version"]=="0.6.0"
assert json.loads(get("/ready",200)[1])["status"]=="ready"
headers,_=get("/api/v1/workflows",401)
assert "no-store" in headers.get("Cache-Control","")
for path in ("/metrics","/docs","/redoc","/openapi.json","/@vite/client","/api/not-exposed"):
    get(path,404)
get("/api/v1/agents/triage",413,b'{"ticket":"'+b'x'*70000+b'"}')
print("Passed: readiness, protected endpoints, private diagnostics, request size limit.")
with opener.open("http://api:8000/metrics",timeout=10) as response:
    metrics=response.read().decode()
    assert "flowops_database_metrics_available 1.0" in metrics
print("Passed: internal Prometheus metrics remain available.")
print("Release gateway checks passed.")
