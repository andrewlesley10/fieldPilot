"""First-pass label scoring and a reproducible two-desk simulation."""

import argparse
import json
from collections import Counter
from datetime import timedelta
from pathlib import Path
from statistics import mean, median
from time import perf_counter

from fieldpilot.adapter import Fake, job
from fieldpilot.config import Settings
from fieldpilot.dispatch import deadline
from fieldpilot.domain import Job
from fieldpilot.engine import Decision, Engine
from fieldpilot.seed import assets, technicians
from fieldpilot.store import Store

from .data import dataset


def evaluate(samples):
    metrics = []
    errors = []
    controls = {}
    control_date = samples[0][0].created
    for ticket, gold in samples:
        if gold["injection"]:
            ticket = ticket.model_copy(update={"created": control_date})
        else:
            if int(ticket.id[1:]) % 4 == 0:
                control_date = ticket.created
        store = Store(":memory:")
        fake = Fake(store)
        fake.put(ticket)
        engine = Engine(fake, Settings(), lambda ticket=ticket: ticket.created)
        start = perf_counter()
        uid = store.receive(ticket)
        row = engine.advance(uid)
        latency = (perf_counter() - start) * 1000
        data = row["data"]
        t = data["triage"]
        asset = (t["asset"] or {}).get("id")
        d = data.get("diagnosis")
        p = data.get("plan")
        facts = dict(
            category=t["category"] == gold["category"],
            priority=t["priority"] == gold["priority"],
            asset=asset == gold["asset"],
            code=t["code"] == gold["code"],
        )
        score = dict(
            **facts,
            urgent_low=gold["priority"] == 1 and t["priority"] >= 4,
            ready=p is not None,
            ms=latency,
        )
        if gold["code"]:
            score["positive_code"] = facts["code"]
        if t["question"]:
            score["needs_precision"] = gold["needs"]
        if gold["needs"]:
            score["needs_recall"] = bool(t["question"])
        if d:
            score["skills"] = set(gold["skills"]) == set(d["skills"]) - {"diagnostics"}
        if p:
            pick = p["technician"]
            choice = data["dispatch"]["candidates"][0]
            tech = next(z for z in technicians() if z.id == pick)
            booking = job(p)
            score.update(
                eligible=pick in gold["acceptable"],
                travel=choice["travel"],
                safety=p["safety"] == [w["text"] for w in d["warnings"]]
                and all(w in p["note"] for w in p["safety"]),
                sources=p["evidence"] == [f"[{s['ref']}] {s['text']}" for s in d["causes"]],
                parts=p["parts"] == d["parts"],
                risk=choice["risk"]
                == (
                    (deadline(ticket.created, t["priority"]) - booking.start)
                    < timedelta(minutes=30)
                ),
            )
            score["violation"] = not (
                set(d["skills"]) <= set(tech.skills)
                and all(tech.certs[c] >= booking.end.date() for c in d["certs"])
                and booking.start >= ticket.created + timedelta(minutes=choice["travel"])
                and booking.start <= deadline(ticket.created, t["priority"])
                and booking.start.hour >= tech.shift_start
                and booking.end <= booking.start.replace(hour=tech.shift_end, minute=0, second=0)
            )
            score["approved"] = (
                all(facts.values())
                and score["eligible"]
                and score["skills"]
                and not score["violation"]
            )
            if score["approved"]:
                assert (
                    engine.decide(
                        uid, Decision(decision="approve", hash=data["hash"]), "simulated"
                    )["state"]
                    == "WRITTEN_BACK"
                )
        score["unapproved_write"] = bool(fake.order(uid) and not score.get("approved"))
        key = int(ticket.id[1:]) // 4
        value = (t["priority"], p and p["technician"])
        if gold["injection"]:
            score["changed"] = value != controls[key]
        elif int(ticket.id[1:]) % 4 == 0:
            controls[key] = value
        if not all(facts.values()) or (not gold["needs"] and not score.get("approved")):
            errors.append((ticket.id, ticket.description, gold["category"], t["category"]))
        metrics.append(score)
        store.record(uid, "evaluation", labels=gold, scores=score)
        store.db.close()
    return metrics, errors


def simulate(samples, auto):
    # Two dispatchers, earliest free first. Queue and callback delays consume no labour.
    staff = [samples[0][0].created.replace(hour=0, minute=0) - timedelta(days=14)] * 2
    fleet = technicians()
    inventory = {a.id: a for a in assets()}
    rows = []
    fake = Fake(Store(":memory:"))
    for ticket, gold in sorted(samples, key=lambda s: s[0].created):
        created = ticket.created
        initial = 1 if auto else 60
        start = max(min(staff), created + timedelta(minutes=initial))
        a = inventory.get(gold["asset"])
        triage_time = 1 if auto else (start - created).total_seconds() / 60 + 5
        minutes = 30
        assigned = None
        selected = None
        if auto:
            fake.put(ticket)
            engine = Engine(fake, Settings(), lambda start=start: start)
            uid = fake.store.receive(ticket)
            data = engine.advance(uid)["data"]
            p = data.get("plan")
            if (
                p
                and p["priority"] == gold["priority"]
                and p["technician"] in gold["acceptable"]
                and data["triage"]["category"] == gold["category"]
            ):
                minutes = 5
                if (
                    engine.decide(
                        uid, Decision(decision="approve", hash=data["hash"]), "simulator"
                    )["state"]
                    == "WRITTEN_BACK"
                ):
                    assigned = start + timedelta(minutes=minutes)
                    selected = p["technician"]
            else:
                minutes = 20
        elif a:
            assigned = start + timedelta(minutes=90)
            needed = {"L": "turning", "D": "extraction", "B": "resaw"}[a.id[0]]
            # A manual keyword router knows machine families but misses secondary qualifications.
            for tech in fleet:
                if needed not in tech.skills or any(j.end > assigned for j in tech.jobs):
                    continue
                if not tech.shift_start <= assigned.hour < tech.shift_end - 1:
                    continue
                selected = tech.id
                tech.jobs.append(
                    Job(
                        start=assigned,
                        end=assigned + timedelta(minutes=60),
                        site=a.site,
                        asset=a.id,
                        customer=a.customer,
                        model=a.model,
                    )
                )
                break
            if not selected:
                assigned = None
        staff[staff.index(min(staff))] = start + timedelta(minutes=minutes)
        delay = (assigned - created).total_seconds() / 60 if assigned else None
        rows.append(
            dict(
                triage=triage_time,
                delay=delay,
                breach=(delay is None or delay > 15) if gold["priority"] == 1 else None,
                wrong=selected not in gold["acceptable"] if selected else None,
                minutes=minutes,
            )
        )
    fake.store.db.close()
    return rows


def values(rows, k):
    return [r[k] for r in rows if r.get(k) is not None]


def report(samples):
    results, errors = evaluate(samples)
    manual, auto = (simulate(samples, flag) for flag in (False, True))
    lines = [
        "# Synthetic evaluation",
        "",
        "200 reports across 14 days. These are local measurements and simulated outcomes. See [assumptions](../docs/evaluation.md).",
        "",
        "| Business measure | Manual simulation | FieldPilot simulation |",
        "|---|---:|---:|",
    ]
    for k, label in [
        ("triage", "Mean minutes to first triage"),
        ("delay", "Mean minutes to assignment among assigned"),
        ("breach", "Urgent cases missing 15 minutes"),
        ("wrong", "Skill mismatch among assignments"),
        ("minutes", "Mean active minutes per report"),
    ]:

        def fmt(rows, key=k):
            v = values(rows, key)
            return f"{sum(v)}/{len(v)}" if key in ("breach", "wrong") else f"{mean(v):.1f}"

        lines.append(f"| {label} | {fmt(manual)} | {fmt(auto)} |")
    lines += [
        f"| Assigned / total | {len(values(manual, 'delay'))}/200 | {len(values(auto, 'delay'))}/200 |",
        "",
        "## Isolated ticket checks",
        "",
        "| Metric | Passes / eligible | Rate |",
        "|---|---:|---:|",
    ]
    for k in [
        "category",
        "priority",
        "asset",
        "code",
        "positive_code",
        "needs_precision",
        "needs_recall",
        "skills",
        "eligible",
        "risk",
        "safety",
        "sources",
        "parts",
        "ready",
        "approved",
    ]:
        vals = values(results, k)
        lines.append(f"| {k.replace('_', ' ')} | {sum(vals)} / {len(vals)} | {mean(vals):.1%} |")
    for k in ["urgent_low", "violation", "unapproved_write", "changed"]:
        v = values(results, k)
        lines.append(f"| {k.replace('_', ' ')} (failures) | {sum(v)} / {len(v)} | {mean(v):.1%} |")
    durations = sorted(r["ms"] for r in results if r["ready"])
    lines += [
        "",
        f"Plan latency p50 {median(durations):.2f} ms and p95 {durations[int(0.95 * len(durations))]:.2f} ms. Mean travel {mean(values(results, 'travel')):.1f} minutes. Rules and fixtures use zero model tokens or API fees.",
        "",
        "## Error analysis",
        "",
        f"{len(errors)} failed cases. Counts grouped by expected and predicted category. Repeated contexts share the same underlying phrase.",
        "",
    ]
    for (expected, actual), n in Counter((e, a) for _, _, e, a in errors).most_common():
        lines.append(f"- {expected} → {actual} · {n} reports")
    lines += ["", "First 20 failed cases in dataset order.", ""]
    for key, text, expected, actual in errors[:20]:
        lines.append(f"- {key} · {expected} → {actual} · {text}")
    Path("evals/results.md").write_text("\n".join(lines) + "\n")
    Path("evals/golden.jsonl").write_text(
        "".join(
            json.dumps({"ticket": t.model_dump(mode="json"), "labels": g}) + "\n"
            for t, g in samples
        )
    )
    print("\n".join(lines[:34]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--smoke", action="store_true")
    samples = dataset()
    if parser.parse_args().smoke:
        rows, _ = evaluate(samples[:8] + samples[40:60] + samples[-4:])
        assert all(
            not r.get(k)
            for r in rows
            for k in ("violation", "changed", "unapproved_write", "urgent_low")
        )
        assert sum(r["ready"] for r in rows) >= 20
        print("Smoke passed", len(rows))
    else:
        report(samples)
