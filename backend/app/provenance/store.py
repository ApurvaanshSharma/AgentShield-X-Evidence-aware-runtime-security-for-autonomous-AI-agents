"""Fixed parameterized Cypher against the authenticated, owned local namespace."""

import json

from neo4j import GraphDatabase

from app.controlled.contracts import ExecutionError

PRODUCTION_NAMESPACE = "agentshieldx-evidence-v1"
TEST_NAMESPACE = "agentshieldx-evidence-test-v1"


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


class GraphStore:
    def __init__(self, settings, *, test=False):
        self.settings = settings
        self.namespace = TEST_NAMESPACE if test else PRODUCTION_NAMESPACE
        self.owner = settings.graph_test_owner_id if test else settings.graph_owner_id
        self.driver = None
        if settings.neo4j_password and self.owner:
            self.driver = GraphDatabase.driver(
                settings.neo4j_uri,
                auth=(
                    settings.neo4j_username,
                    settings.neo4j_password.get_secret_value(),
                ),
                connection_timeout=1,
                connection_acquisition_timeout=1,
                max_connection_pool_size=2,
                max_transaction_retry_time=0,
                telemetry_disabled=True,
            )

    def params(self, generation=None, session_id=None):
        return {
            "namespace": self.namespace,
            "owner": str(self.owner),
            "generation": generation,
            "session": str(session_id) if session_id else None,
        }

    def run(self, tx, query, **params):
        return list(tx.run(query, **params))

    def _driver(self):
        if self.driver is None:
            raise ExecutionError("GRAPH_NOT_CONFIGURED")
        return self.driver

    def bootstrap(self):
        driver = self._driver()
        with driver.session(database="neo4j") as session:
            session.run(
                "CREATE CONSTRAINT asx_namespace_unique IF NOT EXISTS FOR "
                "(n:ASXNamespace) REQUIRE n.name IS UNIQUE"
            ).consume()
            session.run(
                "CREATE CONSTRAINT asx_evidence_unique IF NOT EXISTS FOR "
                "(n:ASXEvidence) REQUIRE n.key IS UNIQUE"
            ).consume()
            # Reads are scoped by these four fields, not the unique event key.
            # Without these indexes they scan every namespace's retained graph.
            session.run(
                "CREATE RANGE INDEX asx_evidence_session IF NOT EXISTS FOR "
                "(n:ASXEvidence) ON "
                "(n.namespace,n.owner,n.generation,n.session_id)"
            ).consume()
            session.run(
                "CREATE RANGE INDEX asx_evidence_link_session IF NOT EXISTS FOR "
                "()-[r:ASX_EVIDENCE_LINK]-() ON "
                "(r.namespace,r.owner,r.generation,r.session_id)"
            ).consume()
            session.run("CALL db.awaitIndexes(30)").consume()
            with session.begin_transaction(timeout=2) as tx:
                found = self.run(
                    tx,
                    "MATCH (n:ASXNamespace {name:$namespace}) RETURN n.owner AS owner",
                    **self.params(),
                )
                if found and found[0]["owner"] != str(self.owner):
                    raise ExecutionError("GRAPH_OWNER_MISMATCH")
                if not found:
                    count = self.run(
                        tx,
                        "MATCH (n:ASXEvidence {namespace:$namespace}) "
                        "RETURN count(n) AS "
                        "count",
                        **self.params(),
                    )[0]["count"]
                    if count:
                        raise ExecutionError("GRAPH_UNOWNED_DATA")
                    self.run(
                        tx,
                        "CREATE (:ASXNamespace {name:$namespace, owner:$owner, "
                        "version:'provenance-v1'})",
                        **self.params(),
                    )
                tx.commit()

    def check(self, tx):
        found = self.run(
            tx,
            "MATCH (n:ASXNamespace {name:$namespace}) RETURN n.owner AS "
            "owner, n.version AS version",
            **self.params(),
        )
        if (
            not found
            or found[0]["owner"] != str(self.owner)
            or found[0]["version"] != "provenance-v1"
        ):
            raise ExecutionError("GRAPH_OWNER_MISMATCH")

    def ping(self):
        with (
            self._driver().session(database="neo4j") as session,
            session.begin_transaction(timeout=2) as tx,
        ):
            self.check(tx)

    def project(self, generation, session_id, fragment):
        params = self.params(generation, session_id)

        def key(value):
            return f"{self.namespace}:{generation}:{value}"

        nodes = [
            {"key": key(item["id"]), "data": encoded(item)}
            for item in fragment["nodes"]
        ]
        edges = [
            {
                "key": key(item["id"]),
                "source": key(item["source"]),
                "target": key(item["target"]),
                "data": encoded(item),
            }
            for item in fragment["edges"]
        ]
        with (
            self._driver().session(database="neo4j") as session,
            session.begin_transaction(timeout=3) as tx,
        ):
            self.check(tx)
            found = self.run(
                tx,
                """
                UNWIND $rows AS row
                MERGE (n:ASXEvidence {key:row.key})
                ON CREATE SET n.namespace=$namespace, n.owner=$owner,
                  n.generation=$generation, n.session_id=$session, n.data=row.data
                RETURN n.key AS key, n.data AS data, n.owner AS owner
            """,
                **params,
                rows=nodes,
            )
            if {r["key"]: r["data"] for r in found} != {
                r["key"]: r["data"] for r in nodes
            } or any(r["owner"] != str(self.owner) for r in found):
                raise ExecutionError("GRAPH_INTEGRITY_MISMATCH")
            found = self.run(
                tx,
                """
                UNWIND $rows AS row
                MATCH (a:ASXEvidence {key:row.source}), (b:ASXEvidence {key:row.target})
                MERGE (a)-[r:ASX_EVIDENCE_LINK {key:row.key}]->(b)
                ON CREATE SET r.namespace=$namespace, r.owner=$owner,
                  r.generation=$generation, r.session_id=$session, r.data=row.data
                RETURN r.key AS key, r.data AS data, r.owner AS owner
            """,
                **params,
                rows=edges,
            )
            if (
                {r["key"]: r["data"] for r in found}
                != {r["key"]: r["data"] for r in edges}
                or len(found) != len(edges)
                or any(r["owner"] != str(self.owner) for r in found)
            ):
                raise ExecutionError("GRAPH_INTEGRITY_MISMATCH")
            tx.commit()

    def read(self, generation, session_id):
        params = self.params(generation, session_id)
        with (
            self._driver().session(database="neo4j") as session,
            session.begin_transaction(timeout=3) as tx,
        ):
            self.check(tx)
            nodes = self.run(
                tx,
                """MATCH (n:ASXEvidence {namespace:$namespace,owner:$owner,
                  generation:$generation,session_id:$session})
                RETURN n.data AS data LIMIT 2001""",
                **params,
            )
            edges = self.run(
                tx,
                """MATCH (a:ASXEvidence)-[r:ASX_EVIDENCE_LINK
                  {namespace:$namespace,owner:$owner,generation:$generation,
                   session_id:$session}]->(b:ASXEvidence)
                RETURN r.data AS data, a.data AS source, b.data AS target LIMIT 6001""",
                **params,
            )
            if len(nodes) > 2000 or len(edges) > 6000:
                raise ExecutionError("GRAPH_INTEGRITY_MISMATCH")
            try:
                values = [json.loads(row["data"]) for row in nodes]
                links = [json.loads(row["data"]) for row in edges]
                if any(
                    not isinstance(item, dict) or not isinstance(item.get("id"), str)
                    for item in values + links
                ) or any(
                    item["source"] != json.loads(row["source"])["id"]
                    or item["target"] != json.loads(row["target"])["id"]
                    for item, row in zip(links, edges, strict=True)
                ):
                    raise ValueError("Invalid projection shape.")
            except ValueError, TypeError, KeyError:
                raise ExecutionError("GRAPH_INTEGRITY_MISMATCH") from None
            return {"nodes": values, "edges": links}

    def close(self):
        if self.driver:
            self.driver.close()
