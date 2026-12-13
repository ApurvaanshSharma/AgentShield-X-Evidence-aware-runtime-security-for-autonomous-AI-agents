# Commit ID map, version 2

On 13 December 2026 the research paper drafts were removed from the whole history before the repository was made public (ADR-099). From 25 November 2026 the paper had been kept outside the repository (`paper/` is ignored), but ten commits made earlier that day still contained it. The history was rewritten so that no commit contains `paper/`:

- The eight commits that changed only `paper/` no longer exist.
- The twelve later commits received new IDs. Apart from `paper/`, every file in every remaining commit is byte-for-byte identical to before, and author, dates and messages are unchanged. The final state of the repository is the same tree as before.
- The 69 commits made before 25 November keep their IDs.

Records that cannot change keep the original IDs, as with the [first map](commit-id-map.md): the `git_commit` field of retained runs and the records built from them (for example `8fa104c` in [attack-suite-v2.json](artifacts/attack-suite-v2.json), its [review](attack-suite-v2-review.md) and ADR-097/098), IDs inside commit messages, and the "Current ID" column of the first map. Use this table to find the commit that now holds the same code.

| Original ID | Current ID | Date and subject |
| --- | --- | --- |
| `2e19ef1` | `86f119e` | 2026-11-25 docs: correct the exfil score pairing and add the Stage 2 paper plan |
| `0f34257` | removed | 2026-11-25 docs(paper): draft the LaTeX skeleton, Method, Setup and Results (Stage 3) |
| `5d0de7f` | removed | 2026-11-25 docs(paper): draft Introduction and Related Work; confirm all references |
| `f36f7e3` | removed | 2026-11-25 docs(paper): draft Threat Model, Implementation, Limitations, Conclusion and abstract |
| `6b0dee6` | removed | 2026-11-25 docs(paper): draw Fig. 1 in TikZ and compile the first full draft |
| `e4912e9` | removed | 2026-11-25 docs(paper): Stage 5 mock reviews and revision, with a verified risk bound |
| `e7c4b26` | removed | 2026-11-25 docs(paper): Stage 6 checks: embedded fonts, verified references, checklist |
| `c09d876` | removed | 2026-11-25 docs(paper): resolve blocked reference checks and record the name decision |
| `b63afa6` | removed | 2026-11-25 docs(paper): add an IEEE-style Word version generated from the LaTeX |
| `9b307d0` | `4de35c4` | 2026-11-25 docs: use neutral wording in a startup troubleshooting note |
| `85663f8` | `0af130c` | 2026-11-25 docs: update viva answers with the adapter v5 and exfiltration results |
| `35f8ee8` | `8425c73` | 2026-11-25 docs: quote current commit IDs and add a map from the original ones |
| `684fefd` | `9ea404f` | 2026-11-25 chore: keep the research paper out of the repository |
| `23ea178` | `29d96f9` | 2026-11-28 docs: use neutral wording for the report authoring environment |
| `950d5e1` | `ab9b707` | 2026-11-28 docs: add report Addendum B and current test counts |
| `9b87a1f` | `4184f30` | 2026-11-28 docs: record the cause of the silent service stops (ADR-096) |
| `af6bdd1` | `260678d` | 2026-12-01 test: refuse self-approval of a paused sensitive action |
| `8fa104c` | `1623443` | 2026-12-02 feat: add attack-suite-v2 and its pre-registered study plan (ADR-097) |
| `7cec36c` | `bc32cdc` | 2026-12-02 docs: report attack-suite-v2 results (ADR-098) |
| `e9b6d43` | `070d09e` | 2026-12-13 docs: report attack-suite-v2 in README and ignore brag-output |

Attack-suite-v2 ran on `8fa104c` with a clean tree; `1623443` holds exactly the same files, so the run's code is unchanged. The paper itself is kept outside the repository.
