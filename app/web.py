from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

WEB_APP_DIR = Path(__file__).resolve().parent.parent / "frontend" / "dist"


def add_web_app(app: FastAPI, directory: Path = WEB_APP_DIR) -> None:
    """Serve the built supervisor app from the API's own address, if it has been built."""
    index = directory / "index.html"
    if not index.is_file():
        return

    @app.get("/", include_in_schema=False)
    def web_app():
        # Asset names change with every build, so browsers must always check for a new page
        return FileResponse(index, headers={"Cache-Control": "no-cache"})

    app.mount("/assets", StaticFiles(directory=directory / "assets"), name="assets")
