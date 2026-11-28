# Backend Testing Guide & Quality Assurance
**Document:** `docs/BACKEND_TESTING_GUIDE.md`  
**Phase:** 1 — Backend Architecture & Infrastructure Foundation  
**Author:** Principal Software Architect & QA Lead  
**Date:** 2026-11-23  

---

## 1. Test Architecture & Directory Layout

The backend automated test suite is structured into 3 distinct verification tiers:

```
backend/tests/
├── conftest.py                  # Pytest fixtures, test database setup, transactional rollback
├── unit/                        # Pure logic & cryptographic tests
│   └── test_security.py         # Password hashing, JWT creation, token expiry & tampering
├── integration/                 # Database constraints & ORM tests
│   └── test_database.py         # Connection, unique constraints, role assignment, profiles
└── api/                         # End-to-end HTTP endpoint tests
    ├── test_health.py           # /health and /health/ready probes
    └── test_auth.py             # /register, /login, /refresh, /logout, /me
```

---

## 2. Test Isolation Philosophy

To guarantee that tests are 100% reproducible and never mutate development data:
1. **Dedicated Test Database:** Tests run against `athlete_mgmt_test` configured in `settings.TEST_DATABASE_URL`.
2. **Transaction Rollback Pattern:**
   In `conftest.py`, each test function runs inside a SQLAlchemy transaction:
   ```python
   @pytest.fixture(scope="function")
   def db_session() -> Session:
       connection = test_engine.connect()
       transaction = connection.begin()
       session = TestingSessionLocal(bind=connection)
       yield session
       session.close()
       transaction.rollback()
       connection.close()
   ```
   At the conclusion of every test, `transaction.rollback()` cleanly discards all inserted records.

---

## 3. Test Execution Results

Executed command:
```bash
.\backend\.venv\Scripts\pytest.exe backend/tests -v
```

### Verified Test Matrix (22 Passed):
| Test Module | Test Case | Target | Result |
|:---|:---|:---|:---:|
| `tests/unit/test_security.py` | `test_password_hashing` | Bcrypt hashing & verification | **PASSED** |
| `tests/unit/test_security.py` | `test_token_digest_hashing` | SHA-256 token digest consistency | **PASSED** |
| `tests/unit/test_security.py` | `test_access_token_creation_and_decoding` | JWT claims, roles, expiry | **PASSED** |
| `tests/unit/test_security.py` | `test_refresh_token_creation_and_expiration` | Refresh token lifespan & JTI | **PASSED** |
| `tests/unit/test_security.py` | `test_tampered_token_rejection` | Cryptographic signature validation | **PASSED** |
| `tests/unit/test_security.py` | `test_expired_token_rejection` | Expired signature detection | **PASSED** |
| `tests/integration/test_database.py` | `test_database_connection` | Live PostgreSQL session | **PASSED** |
| `tests/integration/test_database.py` | `test_create_user_and_unique_email_constraint` | User creation & unique constraint | **PASSED** |
| `tests/integration/test_database.py` | `test_user_role_assignment` | Normalized UserRole junction | **PASSED** |
| `tests/integration/test_database.py` | `test_athlete_profile_relationship` | 1-to-1 AthleteProfile mapping | **PASSED** |
| `tests/integration/test_database.py` | `test_recruiter_profile_relationship` | 1-to-1 RecruiterProfile mapping | **PASSED** |
| `tests/api/test_health.py` | `test_liveness_endpoint` | `GET /api/v1/health` (200 OK) | **PASSED** |
| `tests/api/test_health.py` | `test_readiness_endpoint` | `GET /api/v1/health/ready` (200 OK) | **PASSED** |
| `tests/api/test_auth.py` | `test_user_registration_success` | `POST /api/v1/auth/register` (201 Created) | **PASSED** |
| `tests/api/test_auth.py` | `test_user_registration_duplicate_email` | Duplicate email rejection (409 Conflict) | **PASSED** |
| `tests/api/test_auth.py` | `test_user_registration_invalid_password_length` | Password < 8 validation (422 Error) | **PASSED** |
| `tests/api/test_auth.py` | `test_user_login_success` | `POST /api/v1/auth/login` (200 OK + JWT) | **PASSED** |
| `tests/api/test_auth.py` | `test_user_login_invalid_credentials` | Bad password rejection (401 Error) | **PASSED** |
| `tests/api/test_auth.py` | `test_get_current_user_me` | `GET /api/v1/auth/me` with Bearer JWT | **PASSED** |
| `tests/api/test_auth.py` | `test_get_current_user_unauthorized` | Missing Bearer token (401 Error) | **PASSED** |
| `tests/api/test_auth.py` | `test_token_refresh_and_rotation` | Refresh rotation & old token reuse rejection | **PASSED** |
| `tests/api/test_auth.py` | `test_user_logout` | Session revocation & refresh denial | **PASSED** |

**Total:** 22 passed in 7.26 seconds.
