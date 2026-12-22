"""Read a historical incident into an isolated workflow with no write capability."""

import argparse

from .adapter import Fake
from .config import Settings, settings
from .domain import Ticket
from .engine import Engine
from .store import Data, Store, dump


class Replay(Fake):
    def _send(self, table: str, key: str, payload: Data) -> str:
        raise RuntimeError("Replay cannot write")


def replay(original: Data, model: str, evidence: str = "fixture") -> Data:
    ticket = Ticket.model_validate(original["data"]["ticket"])
    store = Store(":memory:")
    fake = Replay(store)
    fake.put(ticket)
    cfg = Settings.model_validate(
        dict(model=model, evidence=evidence, maintainiq_path=settings().maintainiq_path)
    )
    engine = Engine(fake, cfg, lambda: ticket.created)
    uid = store.receive(ticket)
    result = engine.advance(uid)
    store.db.close()

    def summary(row: Data) -> Data:
        data = row["data"]
        t = data.get("triage", {})
        return dict(
            state=row["state"],
            category=t.get("category"),
            priority=t.get("priority"),
            technician=data.get("plan", {}).get("technician"),
            question=t.get("question"),
            error=data.get("error"),
            diagnosis=data.get("diagnosis"),
        )

    return dict(before=summary(original), after=summary(result))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("run")
    p.add_argument("--model", default="rules")
    p.add_argument("--evidence", choices=["fixture", "mcp"], default="fixture")
    args = p.parse_args()
    cfg = settings()
    print(
        dump(replay(Store(cfg.db, cfg.mode + cfg.sn_url).get(args.run), args.model, args.evidence))
    )
