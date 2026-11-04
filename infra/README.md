# Infrastructure assets

Phase 3 supplies `docker/compose.dev.yaml` for one local PostgreSQL service and `postgres/init/01-lab-roles.sh` for initial database roles. Use the root `.env` explicitly; never print rendered private configuration. Persistent storage is the `agentshieldx-dev_postgres-data` volume. Initialization runs only on an empty volume. Do not delete it to troubleshoot credentials. See [the database guide](../docs/phase-3-guide.md).

This is development infrastructure only. Phase 19 assembles the final reproducible deployment after the intervening features and hardening gates.

Phase 5 adds two explicit host development runners, not a replacement Compose stack: `backend/run_lab.py internal` on 127.0.0.1:9001 and `simulator` on 127.0.0.1:9000. Their data is entirely synthetic. The generated SQLite resource is separate from authoritative PostgreSQL. Follow [the current service guide](../docs/phase-5-guide.md#setup-and-services); final container deployment remains Phase 19.
