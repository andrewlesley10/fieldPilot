# Operating the pilot

Use synthetic data on one trusted computer. Run one worker per database. The service binds to loopback by default. Stop it before switching profiles. Do not put the console on the public internet.

## Start, monitor and stop

From the checkout run `docker compose up --build -d` and inspect `docker compose ps`. Open [the dispatch desk](http://127.0.0.1:8750). For local Python use `uv sync --locked` then `uv run --frozen uvicorn fieldpilot.app:create_app --factory --port 8750 --no-access-log`. Use Ctrl+C to stop Python or `docker compose down` to preserve the Docker volume.

At shift start check the profile at the top right, open Operations and compare the new incidents with the source queue. Review safety flags first, including incidents waiting for more information. Review polling failures, repeated writes and escalations. Open Timeline for the last successful transition. Every minute the worker scans active pilot tickets, resumes work and logs alerts. Check `docker compose logs --since 15m fieldpilot`. A healthy process alone says nothing about connectivity.

At shift end reconcile approved orders and incident run IDs. Hand unresolved exceptions to the next dispatcher. Never resend a write from a shell. Require evidence before closing a failed order manually. Keep customer communications outside the app.

## Backup and update

Stop the writer. Snapshot the Docker volume or copy the local database and any adjacent WAL and SHM files together to restricted storage. Verify a restored copy with SQLite integrity_check. Update the checkout and rebuild. Run the offline smoke suite and check an isolated demo before switching profiles. Restore the prior checkout and snapshot together on rollback. Reconcile remote effects since the snapshot before starting polling. Treat database and trace files as confidential. Do not commit them.

## Replay

Get a run ID from the incident detail response or the runs endpoint. Run `uv run python -m fieldpilot.replay RUN_ID --model rules` or add `--model llama3.2:3b --evidence mcp`. The comparison uses the original report with the local seed inventory and a clean calendar. It cannot issue ServiceNow writes. Do not replay real customer text against sample ownership. A new run on a live system always needs its own review.
