---
name: verify-app
description: >-
  Verifies Pune FloodLens AI after code changes by running backend pytest tests,
  frontend TypeScript typechecking, and the Next.js production build. Use when
  the user asks to verify, test, or validate changes before finishing.
---

# Verify Pune FloodLens AI

Run only the checks relevant to the files that changed (or all three for full-stack changes).

## Steps

1. **Backend tests** (when `backend/` or `scripts/` changed):
   - Working directory: `backend/`
   - Run: `.\.venv\Scripts\python.exe -m pytest -v`
2. **Frontend TypeScript check** (when `frontend/` changed):
   - Working directory: `frontend/`
   - Run: `npx tsc --noEmit`
3. **Frontend production build** (for larger UI/routing/dependency changes):
   - Working directory: `frontend/`
   - Run: `npm run build`

## Validation

- Confirm all executed commands exit with code `0`.
- If a check fails, inspect the exact error, fix the root cause (without weakening tests or silencing TypeScript errors with `any`), and re-run the failing check.
- Report a concise pass/fail summary of each command run.
