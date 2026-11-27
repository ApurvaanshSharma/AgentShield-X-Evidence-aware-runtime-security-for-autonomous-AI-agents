# AgentShield X report package

**Addendum A (24 November 2026).** Work done after the report was accepted is summarised separately in [addendum.md](addendum.md), delivered as [Word](../../output/docx/agentshieldx-report-addendum-a.docx) and [PDF](../../output/pdf/agentshieldx-report-addendum-a.pdf) and built by [build-addendum.js](build-addendum.js). The accepted report and its files below are unchanged.

**Addendum B (28 November 2026).** Work from 24–25 November after Addendum A (the attack suite, adapter v5, the permission-valid exfiltration study and the risk bound) is in [addendum-b.md](addendum-b.md), delivered as [Word](../../output/docx/agentshieldx-report-addendum-b.docx) and [PDF](../../output/pdf/agentshieldx-report-addendum-b.pdf) and built by the same script. The bound comes from [risk_bound.py](risk_bound.py), with its output in [risk-bound-v1.txt](../artifacts/risk-bound-v1.txt).

Use [the Phase 21 guide](../phase-21-guide.md) and [review checklist](../phase-21-review.md). The report is delivered as [editable Word](../../output/docx/agentshieldx-final-report.docx) and [matching PDF](../../output/pdf/agentshieldx-final-report.pdf). [manuscript.md](manuscript.md) is the canonical prose; [claim-map.json](claim-map.json) separates claim classes and references; [figures/values.json](figures/values.json) binds the derived plots to retained data.

The four complete Python files are [figures.py](figures.py), [build.py](build.py), [check_artifacts.py](check_artifacts.py) and [verify.py](verify.py). Their explanations and full source appear in [the source walkthrough](../phase-21-source-walkthrough.md). Read-only verification uses the existing project Python 3.14. Authoring uses the separately bundled artifact dependencies.

**Verify the accepted report at its own commit.** `verify.py` checks the source files exactly as they were when the report was delivered (commit `ac2690c`), so it fails on later development by design. To verify it, check out that commit in a separate folder:

```powershell
git worktree add --detach ..\asx-phase21 ac2690c
cd ..\asx-phase21
..\Agent-ShieldX\.venv\Scripts\python.exe docs\report\verify.py
cd ..\Agent-ShieldX
git worktree remove ..\asx-phase21
```

Checked on 24 November 2026: `"status": "PASS"` at `ac2690c`. No research trial, inference, human observation or runtime feature is added.

The manuscript deliberately preserves the C/X tie, two broad-grant misses, actual-model failures, unresolved bounds, untested H3, scoped H4 and failed security gate. The old study's source identity remains distinct from the current implementation and this report. The local references travel with the repository; they are not claimed as public publications.
