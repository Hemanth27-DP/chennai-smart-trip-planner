# Progress

## Done
- **Phase 0**: repo layout, rules, CI file (not yet run: there is no GitHub repository).
- **Phase 1**: models, seed data for Chennai with 5 origin cities, fixture and live clients, database cache, feasibility, filtering, budget.
- **Phase 2**: genetic scheduler, validity checker, plan generation, frozen contract in `docs/openapi.json`.

## Next
- Phase 3 frontend, Phases 4 and 5 backend modules (stubs return 501 until then).

## Decisions
- "Return" date and time mean when the group leaves Chennai. Each service within 4 hours of the requested time is considered and the cheapest wins.
- The minimum budget covers the round trip and hotel only, as specified. Local rides and entry fees come on top, so a budget at exactly the minimum gives plans marked over budget.
- An over-budget plan is still shown, marked as such, and only suggests places that are free to enter.
- Vehicle mix (bike/auto/cab) is the cheapest that seats the group. The ride time is that of the slowest vehicle.
- One travel-time matrix is used per plan (10:00 on Day 1), not one per hour. Doing it per hour would multiply Google costs.
- Default preference weights favour fewer transfers (1.0). The paper leaves weights to the user.
- Photo names are never cached because Google's terms forbid it. This is the one exception to "cache all Google responses".

## Open questions
- UI copy has not arrived. All text is in `frontend/src/copy.ts`, ready to be replaced.
- Which GitHub repository to use.
- Every value in `backend/data/cities/chennai` needs your check.
