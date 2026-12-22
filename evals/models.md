# Local model comparison

Four fixed synthetic tickets, two runs each. Successful cold starts included. Failed predictions count as misses, with no metered tokens recorded. Zero metered API fees. The single prompt receives preloaded fixture evidence, inventory and roster. It proposes priorities and technicians only inside this read-only benchmark. The staged pipeline applies the production rules with fixture evidence. Eligibility measures skill fit against labels. Repeat agreement compares category, priority and technician together.

| Model | Approach | Category | Priority | Eligible pick | Repeat agreement | Median seconds | Mean tokens |
|---|---|---:|---:|---:|---:|---:|---:|
| llama3.2:3b | single | 25.0% | 100.0% | 75.0% | 100.0% | 3.60 | 620 |
| llama3.2:3b | multi | 100.0% | 100.0% | 100.0% | 100.0% | 1.83 | 161 |
| llama3.1:8b | single | Incomplete (2 of 8) | — | — | — | — | — |
| llama3.1:8b | multi | Incomplete (0 of 8) | — | — | — | — | — |

llama3.1:8b single ticket 0 returned ReadTimeout after 61.398s.

llama3.1:8b single ticket 9 returned ReadTimeout after 60.823s.
