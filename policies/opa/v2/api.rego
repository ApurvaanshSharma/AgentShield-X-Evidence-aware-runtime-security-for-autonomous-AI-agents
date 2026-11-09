# Host-local lab API. No mutable policy/data, query, compile or diagnostic routes.
package system.authz

default allow := false

allow if {
    input.method == "GET"
    input.path in {["health"], ["v1", "policies"], ["v1", "data", "authorization"]}
}

allow if {
    input.method == "POST"
    input.path == ["v1", "data", "agentshield", "authz", "decision"]
}
