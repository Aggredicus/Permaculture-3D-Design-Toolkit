# Security posture and hosting limits

This is a private pilot for trusted operators. Keep it on loopback with test data until the release checklist is complete. No outside security audit has been performed.

## Controls and boundaries

- The server listens on 127.0.0.1:8765 with an exact host and origin check. It uses no session cookies, CORS wildcard, externally hosted scripts or arbitrary file-serving routes. The studio keeps the bearer key in memory. Treat anyone holding it as the owner of that account.
- Operator-issued, high-entropy keys have digests in SQLite. Queries scope reads and writes to the authenticated account. Stale writes require an explicit reload. Account disablement stops subsequent requests. In-flight work can finish.
- Use a dedicated non-login user, operator-owned code and a private state directory. The [systemd template](ops/fieldwork.service) assumes /opt/fieldwork and /var/lib/fieldwork. Provision accounts with the same service user and FIELD_DATA. Review available systemd controls, verify the installed unit and test restart and restore. The database contains plaintext site data. Protect disks and backups accordingly.
- The global pilot limit is 300 API requests per minute per process. Use one instance. Two concurrent jobs can run. A worker has 6 CPU seconds, 8 seconds of elapsed time and a 768 MiB address-space limit. It receives bounded JSON and a fixed format, not code, paths or commands. Linux process limits alone do not provide a tenant sandbox. The child shares the service identity.
- Do not expose media tools through this API. Decode only trusted local files in a separate unprivileged environment with no unnecessary network or filesystem access. FFmpeg, COLMAP and Nerfstudio can invoke other programs. Never load third-party model checkpoints or configurations as trusted jobs.

## Operator commands

```sh
python3 -m field.server usage --month 2026-12
python3 -m field.server disable --owner ACCOUNT_ID
```

The quota is elapsed worker milliseconds per UTC month, including startup and failed runs. A transaction reserves 8 seconds before work begins. The remainder is released on settlement. A crash can leave a reservation. Review those entries before reconciliation. Fewer than 8 remaining seconds prevents new jobs. There is also a 10,000-job monthly cap per account. Storage slots persist across months. The report separates successes, failures, unclosed reservations and current stored bytes. This is operational accounting. No payment collection or invoicing runs.

## Before outside customers

1. Run behind a reviewed HTTPS reverse proxy on your own hardware. Preserve the expected Host, configure `--origin https://your-host`, restrict ingress and test origin rejection. Add per-account and client rate limits, body limits, idle timeouts and monitoring. Keep the Python listener private.
2. Require expiring sessions, revocation and account recovery. Add per-job OS isolation without access to the project database, egress controls, disk limits and a separate GPU queue. Test two accounts through the entire proxy and worker path.
3. Review every dependency and model license. Generate a hash-locked build and SBOM for the target platform, scan it, patch findings, verify backups by restoring them, drill incident response and establish data deletion and retention rules. Expose the exact running source revision through the studio link.
4. Require storage, compute, failure and refund policies plus reconciliation against independent job timing before billing. Never treat the example limits as prices. Do not store payment card details here.
5. Run [field validation](ops/validation.md), the browser suite, abuse-resistance and load tests, and an independent security review. Keep credentials and customer files out of tickets and logs. Report sensitive issues privately to the repository owner.

References for review include [OWASP REST Security](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html), [File Upload](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html) and [API resource consumption](https://owasp.org/API-Security/editions/2023/en/0xa4-unrestricted-resource-consumption/).
