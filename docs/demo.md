# Five-minute customer walkthrough

The local recording uses training evidence and synthetic incidents. No live customer data, ServiceNow, external narration or manufacturer passages are included.

| Time | Show |
|---|---|
| 00:00 | A busy morning for two dispatchers and twelve technicians |
| 00:25 | A new dust collector incident |
| 00:50 | Asset match, impact, urgency and rule |
| 01:15 | Evidence and safety wording |
| 01:40 | Availability, exclusions and travel scores |
| 02:05 | A site access instruction entered by the dispatcher |
| 02:30 | Review and approval of the final plan |
| 02:55 | Result and audit history |
| 03:20 | An attempted assignment override |
| 03:45 | Safety escalation and a missing tag |
| 04:10 | Operational metrics and simulated effort |
| 04:35 | Assignment coverage, missed deadlines and next steps |

To record a new walkthrough on macOS, install Chrome, ffmpeg and the Samantha voice. Run `uv run playwright install ffmpeg`. Start a new synthetic profile with `FP_MODE=demo FP_EVIDENCE=fixture FP_MODEL=rules FP_DB=.local/movie-demo.sqlite uv run uvicorn fieldpilot.app:create_app --factory --port 8752`. In another terminal run `uv run python scripts/record_demo.py`. The script creates and approves one fake incident. It writes `.local/FieldPilot-demo.mp4`. Use an unused database and a fresh .local/movie directory when changing the narration.
