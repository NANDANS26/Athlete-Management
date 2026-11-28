# Coach Authorization Scope Decision
## Athlete Management Platform | Staging Pre-Provisioning Safety Audit

**Audit Date:** 2026-11-27T07:45:00Z  
**Inspected Modules:** `backend/app/core/authorization.py`, `backend/app/database/models/organization.py`, `backend/app/database/models/sport.py`

---

## 1. Verified Current Behavior

Direct inspection of `verify_coach_athlete_roster_access` in `backend/app/core/authorization.py` confirms:
1. **Organization-Level Coach Authorization:** Queries `OrganizationMembership` for `user_id == coach_user_id`, `is_active == True`, and `role_in_org.in_(["coach", "head_coach", "assistant_coach", "director"])`.
2. **Athlete Organization Membership:** Checks whether `athlete_user_id` has an active (`is_active == True`) `OrganizationMembership` in any of the coach's active `organization_id` values.
3. **Inactive/Revoked Membership Rejection:** Any `is_active == False` membership on either side returns `False` and raises HTTP `403 Forbidden`.
4. **Cross-Organization Rejection:** Coaches in Organization A cannot access athletes in Organization B (`403 Forbidden`).

---

## 2. Schema Gap: Organization-Level vs. Sub-Team Roster Isolation

- The `teams` table exists in `backend/app/database/models/sport.py` with `organization_id` and `sport_id`.
- **There is NO `team_memberships` or `athlete_team_roster` junction table in the schema.**
- **Scope Accuracy:** Current authorization is strictly **organization-level**, not sub-team roster isolation. A coach in Organization A can access all athletes in Organization A, regardless of specific team.

---

## 3. Future Engineering Task (If Sub-Team Isolation Is Required)

Per audit rules, no `team_memberships` migration was created automatically. If product requirements demand sub-team isolation:
1. **Alembic Migration:** Create `team_memberships` (`id`, `team_id` FK -> `teams.id`, `user_id` FK -> `users.id`, `role_in_team`, `is_active`).
2. **Authorization Update:** Update `verify_coach_athlete_roster_access` to join on `team_memberships.team_id` when team-level scoping is enabled, keeping organization-level admin/director overrides explicit and audited.
3. **Tests:** Add cross-team (same-organization) IDOR tests in `backend/tests/api/`.
