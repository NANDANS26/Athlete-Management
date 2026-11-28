# Legacy Data Import Guide & Migration Procedures

## 1. Scope & Objective

This document defines the ETL (Extract, Transform, Load) procedure for migrating historical athlete data, recruiter records, and performance metrics from legacy Firebase exports (JSON or Firestore dumps) directly into the PostgreSQL 18.1 schema.

---

## 2. Source-to-Target Data Mapping Rules

| Legacy Source Node | Target PostgreSQL Table | Transformation Rules |
| :--- | :--- | :--- |
| `users/{uid}` | `users`, `user_roles` | Generate UUID or preserve deterministic v5 UUID from legacy UID. Hash passwords using Argon2id if importing credentials, or generate temporary activation links. |
| `athletes/{uid}` | `athlete_profiles` | Map nested camelCase JSON fields (`height`, `weight`, `sport`, `position`, `experience`) to snake_case typed columns (`height_cm`, `weight_kg`, `sport_id`, etc.). |
| `recruiters/{uid}` | `recruiter_profiles` | Map organizational and badge metadata. Set `verification_status = 'verified'` for approved accounts. |
| `performance/{uid}/records` | `performance_records` | Convert string timestamps to ISO 8601 `TIMESTAMPTZ`. Cast string metric values to `DOUBLE PRECISION`. Link to standardized `test_id` if matched. |
| `training/{uid}/plans` | `training_plans`, `training_sessions` | Normalize nested day/exercise arrays into relational rows. |
| `nutrition/{uid}/meals` | `meals` | Clean ingredient strings, parse nutrient numbers into `protein_g`, `carbs_g`, `fats_g`. |
| `health/{uid}/recovery` | `recovery_records` | Verify recovery scores are within 0-100 range. Eliminate corrupted simulation records. |

---

## 3. Dedicated Migration Script

The platform includes an automated batch migration script at `backend/scripts/migrate_legacy_data.py`:

```bash
# Execute dry run to validate schema compatibility without committing
python backend/scripts/migrate_legacy_data.py --source-file ./data/legacy_export.json --dry-run

# Execute full migration with transaction commit
python backend/scripts/migrate_legacy_data.py --source-file ./data/legacy_export.json --commit
```

### Script Execution Logic:
1. **Validation**: Reads the incoming JSON document and validates entries against Pydantic schema contracts.
2. **Deterministic Identity Resolution**: Maps Firebase `uid` to UUIDv5 using the platform namespace (`uuid.uuid5(uuid.NAMESPACE_DNS, f"firebase:{uid}")`) ensuring idempotent re-runs.
3. **Atomic Execution**: All records for a given user profile are inserted in a single database transaction. If any record violates a constraint, the entire user bundle is rolled back and written to `migration_errors.log`.
4. **Attribution Audit**: Writes a record to `audit_logs` documenting `action='legacy_data_import'` and source batch metadata.

---

## 4. Post-Import Data Verification

Run the following SQL queries to verify row integrity post-import:

```sql
-- Check total imported users by role
SELECT r.name, COUNT(u.id) 
FROM users u
JOIN user_roles ur ON u.id = ur.user_id
JOIN roles r ON ur.role_id = r.id
GROUP BY r.name;

-- Verify orphan-free profiles
SELECT count(*) FROM athlete_profiles ap LEFT JOIN users u ON ap.user_id = u.id WHERE u.id IS NULL;

-- Validate performance timeseries continuity
SELECT athlete_id, count(*) AS record_count, min(test_date), max(test_date)
FROM performance_records
GROUP BY athlete_id;
```
