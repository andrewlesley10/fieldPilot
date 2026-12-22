"""Stable synthetic reference data. Only six IDs have MaintainIQ history."""

from datetime import date

from .domain import Asset, Site, Tech

CATALOG = {
    "L-01": (1, "Turning · Bay 1"),
    "L-02": (1, "Turning · Bay 2"),
    "B-07": (1, "Resaw · Line 1"),
    "B-08": (2, "Resaw · Line 2"),
    "D-12": (1, "Extraction · West"),
    "D-14": (2, "Extraction · East"),
}
MODELS = {"L": "G0844", "B": "G0919", "D": "G1029Z2"}
NAMES = [
    "Nimali",
    "Arun",
    "Thilini",
    "Ravi",
    "Farah",
    "Kamal",
    "Lakshan",
    "Anjali",
    "Hiran",
    "Maya",
    "Dilan",
    "Nirosha",
]


def site(i: int) -> Site:
    return Site(lat=6.90 + (i * 13 % 23) * 0.004, lon=79.85 + (i * 7 % 19) * 0.004)


def assets() -> list[Asset]:
    rows = dict(CATALOG)
    for i in range(3, 41):
        for prefix in MODELS:
            rows[f"{prefix}-{40 + i}"] = (i, f"Workshop {i}")
    return [
        Asset.model_validate(
            dict(
                id=k,
                model=MODELS[k[0]],
                customer=f"PC-{i:02}",
                location=label,
                serial="FP-" + k,
                installed="2024-03-01",
                site=site(i),
                catalog=k in CATALOG,
            )
        )
        for k, (i, label) in rows.items()
    ]


def technicians() -> list[Tech]:
    result = []
    for i, name in enumerate(NAMES):
        skills = ["diagnostics", ["turning", "resaw", "extraction"][i % 3]]
        certs = {"machine": date(2031, 1, 1)}
        if i < 9:
            skills.append("electrical")
            certs["electrical"] = date(2031, 1, 1)
        if i % 3 == 1 and i != 10:
            skills.append("hydraulics")
        if i >= 9:
            skills += ["turning", "resaw", "extraction"]
        result.append(
            Tech(
                id=f"T{i + 1:02}",
                name=name,
                skills=sorted(set(skills)),
                certs=certs,
                base=site(i + 2),
                shift_start=6 if i < 9 else 10,
                shift_end=18 if i < 9 else 22,
            )
        )
    return result
