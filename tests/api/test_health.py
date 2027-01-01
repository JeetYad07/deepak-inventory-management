"""Uptime monitors ask whether the app is up, with either kind of request."""


def test_health_answers_get_and_head(client):
    assert client.get("/health").json()["status"] == "healthy"
    head = client.head("/health")
    assert (head.status_code, head.content) == (200, b"")
