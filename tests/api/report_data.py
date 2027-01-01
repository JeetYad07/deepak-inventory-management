"""A small factory for the daily report and Excel tests."""
from types import SimpleNamespace

from fastapi.testclient import TestClient

A = "/api/v1"
DAY = "2026-11-20"


class Factory:
    def __init__(self, client: TestClient, owner: dict, supervisor: dict):
        self.client, self.owner, self.supervisor = client, owner, supervisor
        self.pen = self.post("/products", {"code": "PEN", "name": "Pen", "initial_sizes": ["10ml"]}, owner)
        self.size = self.pen["sizes"][0]["id"]
        self.body = self.post("/components", {"code": "BODY", "name": "Body"}, owner)["id"]
        self.ink = self.post("/components", {"code": "INK", "name": "Ink", "default_unit": "KG"}, owner)["id"]
        self.fitting, self.packing = (self.work_type(n, r) for n, r in (("Fitting", "2"), ("Packing", "1")))
        self.ramesh = self.worker("Ramesh", "W-1")
        batch = self.post("/segregation-batches", {
            "segregation_date": "2026-11-01",
            "items": [{**self.keys, "component_id": c, "quantity": "1000"} for c in (self.body, self.ink)],
        })
        self.post(f"/segregation-batches/{batch['id']}/confirm")

    @property
    def keys(self) -> dict:
        return {"product_id": self.pen["id"], "product_size_id": self.size}

    def post(self, path: str, body: dict | None = None, headers: dict | None = None):
        response = self.client.post(A + path, headers=headers or self.supervisor, json=body)
        assert response.status_code < 300, response.text
        return response.json()

    def work_type(self, name: str, rate: str) -> str:
        made = self.post("/work-types", {"name": name}, self.owner)["id"]
        self.post("/work-rates", {"work_type_id": made, "rate": rate, "effective_from": "2025-01-01"}, self.owner)
        return made

    def worker(self, name: str, code: str) -> str:
        return self.post("/workers", {"name": name, "worker_code": code}, self.owner)["id"]

    def give(self, component: str, quantity, worker: str | None = None, day: str = DAY) -> SimpleNamespace:
        issue = self.post("/material-issues", {
            **self.keys, "worker_id": worker or self.ramesh, "issue_date": day,
            "items": [{"component_id": component, "quantity_issued": str(quantity)}],
        })
        return SimpleNamespace(id=issue["id"], item=issue["items"][0]["id"])

    def move(self, issue: SimpleNamespace, day: str = DAY, **quantities):
        self.post(f"/material-issues/{issue.id}/returns", {"return_date": day, "items": [
            {"material_issue_item_id": issue.item, "movement_type": kind, "quantity": str(q)} for kind, q in quantities.items()
        ]})

    def work(self, quantities: dict, worker: str | None = None, day: str = DAY):
        self.post("/daily-work/worker-wise", {
            **self.keys, "worker_id": worker or self.ramesh, "work_date": day,
            "entries": [{"work_type_id": w, "quantity": str(q)} for w, q in quantities.items()],
        })
