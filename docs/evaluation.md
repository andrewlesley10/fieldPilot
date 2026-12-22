# Evaluation guide

Run `uv run python -m evals.run --smoke` for the 32-case offline CI gate. Run `uv run python -m evals.run` to regenerate [results](../evals/results.md) and [labels](../evals/golden.jsonl). No network, model or production account is involved. [Initial results](../evals/initial.md) preserve the error analysis before expanding symptom recognition. The final evaluation also fixes the clock across each injection pair.

## What is measured

There are 50 written stems with ordinary, spare-capacity, stopped-line and injection variants. Each has category, asset, indicator, priority, impact, urgency, required skills and an acceptable set. Only eight reports have a real indicator. Each isolated test resets the schedule. Security checks compare priority and chosen technician between paired inputs. The writer checks compare warnings, cited evidence and parts with the supplied fixture. The hard-constraint score checks credentials, shift, travel and arrival. Unit tests cover calendar conflicts. These checks do not score the real manuals or prove model safety.

An approval in this benchmark means the proposed facts and qualifications passed label checks. Approval rate is conditional on a draft being produced. The test set was used to tune the rules, so the final rate is a development score. It is not an independent estimate of generalisation. The manually reviewed [discovery cases](sample-review.md) cover extra exceptions. Independent human review of every generated label remains pending.

## Business simulation

The seed is 44. Fourteen calendar days have more weekday and morning arrivals. The same reports reach two simulated desks. The manual process assumes an initial 60-minute queue, 5 minutes to triage, 30 active minutes and 60 minutes waiting for callbacks. It assigns the first available technician matching the machine family, without checking secondary skills. The two simulated workers become available after their active minutes. This simplifies the callback sequence.

The local workflow assumes a one-minute intake delay, five active minutes on a matching plan and twenty on unresolved cases. It uses actual planning code and simulated approvals with persistent bookings. An unresolved case stays unassigned. Mean assignment time excludes these cases. Urgent deadline failures include them. Compare coverage alongside speed. A 15-minute assignment goal is separate from site arrival. Neither baseline includes emergency interruptions, breaks, overnight rosters or real service outcomes.

## Local model comparison

Start Ollama with the locally installed models and run `uv run python -m evals.models`. The script resumes from `.local/paired-v2.json`. Move that file aside to start a new measurement. The [paired results](../evals/models.md) use four fixed tickets, repeated twice. The single prompt gets the same fixture inventory, evidence and roster preloaded. It has no write tools. The staged version uses the orchestrator with a clean schedule. The staged trace identifies an individual failed step. A single-prompt error requires inspecting the whole response. This small comparison does not establish a general advantage. The 8B run was stopped after two timeouts on the 8 GB development machine. Raw results are in [predictions](../evals/predictions.json).

If a metric regresses, group failures by unique symptom first. Check whether the case was unassigned, confused with another category or blocked by policy. Add a regression test, keep an independent test split for future tuning and rerun both methods. Never turn a safety or qualification failure into an acceptable assignment.
