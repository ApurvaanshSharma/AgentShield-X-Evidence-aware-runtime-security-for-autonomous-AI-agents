# WHY: exercise Rego without connecting to or modifying either running OPA service.
# WHAT: run the pinned image against explicit files, with no container network.
param()
$ErrorActionPreference = 'Stop'
$policyRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\policies\opa'))
if (-not (Test-Path -LiteralPath (Join-Path $policyRoot 'v3\data.json'))) {
    throw 'Run this script from the AgentShield-X checkout with its reviewed policy files.'
}
$policyImage = 'openpolicyagent/opa:1.22.2@sha256:951ed07a3a41f5b02f68bf6f94ba1c952642daa597c89420986fd597eb09e661'
$policyMount = "type=bind,source=$policyRoot,target=/policies,readonly"
$policyFiles = @('/policies/v3/authorization.rego', '/policies/v3/api.rego', '/policies/v3/response.rego', '/policies/v3/data.json', '/policies/tests/facts.json', '/policies/tests/authorization_test.rego', '/policies/tests/risk_test.rego', '/policies/tests/response_test.rego')
& docker run --rm --network none --mount $policyMount $policyImage check --strict @policyFiles
if ($LASTEXITCODE -ne 0) { throw 'Rego validation failed; do not start the engine.' }
& docker run --rm --network none --mount $policyMount $policyImage test @policyFiles
if ($LASTEXITCODE -ne 0) { throw 'Policy tests failed; review the reported rule.' }
