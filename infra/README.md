# Infrastructure assets

Phase 3 supplies `docker/compose.dev.yaml` for one local PostgreSQL service and `postgres/init/01-lab-roles.sh` for initial database roles. Use the root `.env` explicitly; never print rendered private configuration. Persistent storage is the `agentshieldx-dev_postgres-data` volume. Initialization runs only on an empty volume. Do not delete it to troubleshoot credentials. See [the database guide](../docs/phase-3-guide.md).

This is development infrastructure only. Phase 19 assembles the final reproducible deployment after the intervening features and hardening gates.
