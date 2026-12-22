# ServiceNow developer instance

**Acceptance status** · The table mappings, setup lifecycle and retry behaviour have been exercised against mock HTTP responses. No personal developer instance was available for a live rebuild or a real write. Treat the provisioning script as a PDI bootstrap to validate with a ServiceNow administrator.

## Prepare a new sandbox

1. Sign in to [ServiceNow Developers](https://developer.servicenow.com/) and request a [Personal Developer Instance](https://developer.servicenow.com/dev.do?_escaped_fragment_=%2Fguides%2Fxanadu%2Fdeveloper-program%2Fea-guide%2Fpersonal-developer-instances-pdis). Use a disposable instance with synthetic data. Confirm that you are authorised to create tables, roles, dictionary entries, ACLs and users there.
2. Run `uv sync --locked` and `uv run python -m scripts.configure_pdi`. Paste only the origin, for example `https://dev12345.service-now.com`. This creates a private `.env.live` with fresh random dispatcher and integration passwords. Keep the file local. If you already have a dedicated profile, set FP_ENV to its path instead.
3. Run `scripts/rebuild-instance` for a dry run. Review [the script](../scripts/rebuild_instance.py) and the target instance before applying. Stop if the instance already has unrelated tables or accounts under the same names.
4. To provision that isolated sandbox, run `FP_ENV=.env.live scripts/rebuild-instance --apply`. It prompts for a temporary provisioning account and password. The password is hidden. The script also accepts SN_SETUP_USER and SN_SETUP_PASSWORD from a secure process environment. Never put either in the runtime profile. This is the only administrative step. It creates a sample incident, not a dispatched job.
5. In the instance verify the dictionary, unique indexes, service account, role, ACLs and field access below. ServiceNow may block metadata changes or require administrator elevation for ACLs. A 403 is a stop condition. Have an authorised instance administrator create or deploy the blocked metadata using the native interface and retest. Do not relax platform security. Reruns reuse records found by natural keys. They do not repair drift or rotate passwords.
6. Run `FP_ENV=.env.live uv run python -m scripts.smoke` for the read-only incident, asset and roster checks. Confirm unrelated incidents, user administration, deletion, and changes to unrelated fields are denied to the API user. Verify these permissions in the instance ACL debugger before enabling write-back.
7. Ensure MaintainIQ v1 is built in the sibling checkout. Start `FP_ENV=.env.live uv run uvicorn fieldpilot.app:create_app --factory --host 127.0.0.1 --port 8753 --no-access-log`. Use your local FP_USER and FP_PASSWORD at [the console](http://127.0.0.1:8753). Check the profile at top right. This process can perform real PDI writes once you approve.

## Table contract

| Table | Data | Runtime operations |
|---|---|---|
| incident | Standard incident fields plus u_fp_customer and u_fp_run | Read active pilot incidents and patch approved fields |
| u_fp_customer | u_code and u_name | Read |
| u_fp_asset | u_code, u_customer, u_data with model, serial, location, coordinates and install date | Read |
| u_fp_tech | u_code, u_user referencing a synthetic sys_user ID, u_data with base and shift | Read |
| u_fp_skill | u_code, u_tech, u_skill and u_expires for cert.* entries | Read |
| u_fp_order | u_run, u_incident, u_asset, u_technician, u_start, u_duration, u_summary, u_plan_hash and u_data | Read and create only |

The integration identity is fieldpilot.api with the u_fieldpilot_api role and web-service-only access. Verify it has no inherited administrator or broad IT roles. Use UTC for raw timestamps. Confirm u_run is uniquely indexed, the order payload can hold 32,000 characters and all linked technician IDs are valid assignment targets. Only records with an authorised pilot customer code should be visible. An ACL granting field access does not revoke other existing permissions. Review the complete effective role set.

The [Table API](https://www.servicenow.com/docs/r/api-reference/rest-apis/c_TableAPI.html) may ignore invalid query clauses. The adapter scopes queries, requests selected fields, checks results and re-reads before each write. Missing fields may indicate [REST ACL restrictions](https://www.servicenow.com/docs/r/api-reference/rest-api-explorer/c_RESTAPI.html). Polling scans all active unprocessed pilot incidents once per minute. This avoids a timestamp watermark gap on a small instance.

## Live acceptance checklist

Create a fresh pilot incident with u_fp_customer PC-01 and the short description “D-12 weak suction”. Confirm no order appears during planning. Modify the description in the PDI and confirm the earlier plan cannot be used. Review the new version, then approve only if the evidence and assignment are correct. Confirm one order linked by run ID and incident updates to priority, impact, urgency, hardware category, assigned_to, state 2, work_notes and u_fp_run. Check the actual stored values after business rules run. Repeat polling and verify no duplicate order. Rebuild on a fresh sandbox and repeat before declaring a release.

The two remote mutations are separate. A version read cannot prevent a competing edit in the final network interval. Use a server-side transactional version check and a unique reservation mechanism before any production rollout.
