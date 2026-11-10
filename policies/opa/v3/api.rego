# Host-local lab API. No mutable policy/data, query, compile or diagnostic routes.
package system.authz

default allow := false

allow if {
    input.method == "GET"
    input.path in {["health"], ["v1", "policies"], ["v1", "data", "authorization"], ["v1", "data", "response"]}
}

allow if {
    input.method == "POST"
    input.path in {["v1", "data", "agentshield", "authz", "decision"], ["v1", "data", "agentshield", "response", "decision"]}
}
