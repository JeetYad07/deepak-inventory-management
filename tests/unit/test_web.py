from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.web import add_web_app


def make_client(directory):
    app = FastAPI()
    add_web_app(app, directory)
    return TestClient(app)


def test_serves_the_built_web_app(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<title>Factory register</title>")
    (tmp_path / "assets" / "index-abc.js").write_text("run()")
    client = make_client(tmp_path)

    page = client.get("/")
    assert "Factory register" in page.text
    # An old page would ask for files that the next release has removed
    assert page.headers["cache-control"] == "no-cache"
    assert client.get("/assets/index-abc.js").text == "run()"
    assert client.get("/api/v1/unknown").status_code == 404


def test_api_runs_without_a_built_web_app(tmp_path):
    assert make_client(tmp_path).get("/").status_code == 404


def test_sends_a_video_in_parts(tmp_path):
    """iPhones refuse to play a video from a server that cannot do this."""
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("app")
    (tmp_path / "assets" / "video-abc.mp4").write_bytes(b"0123456789")

    part = make_client(tmp_path).get("/assets/video-abc.mp4", headers={"Range": "bytes=2-5"})
    assert (part.status_code, part.content) == (206, b"2345")
    assert part.headers["content-type"] == "video/mp4"
    assert part.headers["content-range"] == "bytes 2-5/10"
