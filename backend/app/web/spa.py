"""Serve the compiled frontend. Paths under /api never reach this fallback."""

from pathlib import Path

from starlette.datastructures import Headers
from starlette.responses import FileResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.api.error_handlers import http_error
from app.api.middleware.request_policy import is_api_path
from app.api.responses import error_response


class StaticFrontend:
    """Files are listed once at start, so a request can never name another file."""

    def __init__(self, app: ASGIApp, directory: Path):
        self.app = app
        self.files = (
            {f"/{path.relative_to(directory).as_posix()}": path for path in directory.rglob("*") if path.is_file()}
            if directory.is_dir()
            else {}
        )

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or is_api_path(scope["path"]):
            await self.app(scope, receive, send)
            return
        scope["dcms.route"] = "frontend"
        if scope["method"] not in ("GET", "HEAD"):
            await error_response(http_error(405), {"Allow": "GET, HEAD"})(scope, receive, send)
            return
        path = scope["path"]
        file = self.files.get(path)
        if file is None and self._is_page(path, Headers(scope=scope)):
            file = self.files.get("/index.html")
        if file is None:
            await error_response(http_error(404))(scope, receive, send)
            return
        # Build output under /assets has content hashes in its file names.
        cache = "public, max-age=31536000, immutable" if path.startswith("/assets/") else "no-cache"
        await FileResponse(file, headers={"Cache-Control": cache})(scope, receive, send)

    @staticmethod
    def _is_page(path: str, headers: Headers) -> bool:
        """A client-side route: a browser navigation without a file extension."""
        return (
            not path.startswith("/assets/")
            and "." not in path.rpartition("/")[2]
            and "text/html" in headers.get("accept", "")
        )
