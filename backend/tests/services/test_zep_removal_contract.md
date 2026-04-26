# Local Graph Stack Removal Contract

- `rg -n "zep|LOCAL_ZEP|ZEP_" backend/app backend/pyproject.toml .env.example scripts README.md README-ZH.md` should return no active runtime references.
- `/api/graph/build`, `/api/graph/data/<graph_id>`, `/api/simulation/entities/<graph_id>`, `/api/report/tools/search` should still work.
- The frontend graph build flow should still render without API shape changes.
