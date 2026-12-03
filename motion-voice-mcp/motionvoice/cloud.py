"""Cloud mode: one public URL that serves the MCP endpoint, file downloads and a small upload page.

  /<TOKEN>/mcp            MCP streamable-HTTP endpoint (add this URL to Claude.ai / ChatGPT connectors)
  /<TOKEN>/files/<name>   download generated files
  /<TOKEN>/upload         upload images / audio from your phone or browser
  /                       health check

Set MOTIONVOICE_TOKEN to a long random secret. Without it anyone who knows the URL could use your server.
"""
from __future__ import annotations

import html
import mimetypes
import os
import re
import secrets
import time
from pathlib import Path
from urllib.parse import quote, unquote

from .util import file_url, output_dir

UPLOAD_PAGE = """<!doctype html><html lang="bn"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Motion Voice upload</title>
<style>body{{font-family:system-ui,sans-serif;max-width:640px;margin:24px auto;padding:0 16px;background:#0f1720;color:#e8eef5}}
.card{{background:#1a2531;border-radius:14px;padding:18px;margin:14px 0}}input,button{{font-size:16px}}
button{{background:#3b82f6;color:#fff;border:0;border-radius:10px;padding:10px 18px}}code{{word-break:break-all;color:#9fd3ff}}
a{{color:#9fd3ff}}li{{margin:6px 0}}</style></head><body>
<h2>🎬 Motion Voice — ফাইল আপলোড</h2>
<div class="card"><form method="post" enctype="multipart/form-data">
<p>ছবি / অডিও / ভিডিও বেছে নিন:</p><input type="file" name="file" multiple required><br><br>
<button type="submit">আপলোড</button></form></div>
{result}
<div class="card"><b>সাম্প্রতিক ফাইল</b> (নাম কপি করে AI-কে বলুন, যেমন: "uploads/abc_kid.png দিয়ে ভিডিও বানাও")<ul>{files}</ul></div>
</body></html>"""


def _list_files(token: str, limit: int = 30) -> str:
    out = output_dir()
    items = sorted((p for p in out.rglob("*") if p.is_file() and "inputs" not in p.parts),
                   key=lambda p: p.stat().st_mtime, reverse=True)[:limit]
    rows = []
    for p in items:
        rel = p.relative_to(out).as_posix()
        rows.append(f'<li><a href="/{token}/files/{quote(rel)}">{html.escape(rel)}</a></li>')
    return "".join(rows) or "<li>এখনো কিছু নেই</li>"


def serve(mcp, host: str, port: int) -> None:
    import uvicorn
    from starlette.requests import Request
    from starlette.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse

    token = os.environ.get("MOTIONVOICE_TOKEN", "").strip()
    if not token:
        token = secrets.token_urlsafe(18)
        print(f"WARNING: MOTIONVOICE_TOKEN not set, using a temporary one: {token}", flush=True)
    os.environ["MOTIONVOICE_TOKEN"] = token
    mcp_path = f"/{token}/mcp"
    # Hosted behind a proxy (Hugging Face, Render...): the token path is the protection, accept any Host header
    try:
        from mcp.server.transport_security import TransportSecuritySettings
        sec = TransportSecuritySettings(enable_dns_rebinding_protection=False)
    except ImportError:
        sec = None
    try:
        inner = mcp.streamable_http_app(streamable_http_path=mcp_path, stateless_http=True, host="0.0.0.0",
                                        transport_security=sec)
    except TypeError:  # mcp 1.x
        mcp.settings.streamable_http_path = mcp_path
        mcp.settings.stateless_http = True
        if sec is not None and hasattr(mcp.settings, "transport_security"):
            mcp.settings.transport_security = sec
        inner = mcp.streamable_http_app()

    out = output_dir()
    base = os.environ.get("PUBLIC_URL") or (f"https://{os.environ['SPACE_HOST']}" if os.environ.get("SPACE_HOST") else f"http://{host}:{port}")
    print(f"MCP endpoint : {base.rstrip('/')}{mcp_path}", flush=True)
    print(f"Upload page  : {base.rstrip('/')}/{token}/upload", flush=True)

    async def app(scope, receive, send):
        if scope["type"] != "http":
            return await inner(scope, receive, send)
        path = scope["path"]
        if path == "/health":
            return await PlainTextResponse("motion-voice MCP is running ✅")(scope, receive, send)
        if path in ("/", "/studio", "/studio/"):
            studio = Path(__file__).parent / "static" / "studio.html"
            return await HTMLResponse(studio.read_text(encoding="utf-8"))(scope, receive, send)
        if not path.startswith(f"/{token}/"):
            return await PlainTextResponse("not found", status_code=404)(scope, receive, send)
        sub = path[len(token) + 1:]
        if sub.startswith("/files/"):
            rel = unquote(sub[len("/files/"):])
            f = (out / rel).resolve()
            if out.resolve() not in f.parents or not f.is_file():
                return await PlainTextResponse("file not found", status_code=404)(scope, receive, send)
            return await FileResponse(f, media_type=mimetypes.guess_type(f.name)[0] or "application/octet-stream",
                                      filename=f.name)(scope, receive, send)
        if sub == "/upload":
            req = Request(scope, receive)
            result = ""
            if req.method == "POST":
                form = await req.form(max_part_size=200 * 1024 * 1024)
                saved = []
                for up in form.getlist("file"):
                    name = re.sub(r"[^\w.\-]+", "_", Path(up.filename or "file").name)
                    dst = out / "uploads" / f"{int(time.time())}_{name}"
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    dst.write_bytes(await up.read())
                    saved.append(dst)
                if req.headers.get("accept", "").startswith("application/json"):
                    return await JSONResponse([{"name": d.relative_to(out).as_posix(), "url": file_url(d)} for d in saved])(scope, receive, send)
                lis = "".join(f"<li><code>{html.escape(d.relative_to(out).as_posix())}</code></li>" for d in saved)
                result = f'<div class="card">✅ আপলোড হয়েছে। AI-কে এই নাম দিন:<ul>{lis}</ul></div>'
            page = UPLOAD_PAGE.format(result=result, files=_list_files(token))
            return await HTMLResponse(page)(scope, receive, send)
        return await inner(scope, receive, send)

    uvicorn.run(app, host=host, port=port, proxy_headers=True, forwarded_allow_ips="*")
