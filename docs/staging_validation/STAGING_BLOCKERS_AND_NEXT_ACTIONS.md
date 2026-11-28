# Staging Release Blockers & Actionable Next Steps
## Athlete Management Platform | Staging Acceptance Validation

**Assessment Date:** 2026-11-27T07:36:00Z  
**Release Target:** `v1.0.0-rc1` (Commit `49698ea`)  

---

## 1. Executive Summary

This document catalogs the outstanding release blockers, operational requirements, and exact project owner decisions required to transition the Athlete Management Platform from release candidate status (`v1.0.0-rc1`) to a live, validated staging deployment.

---

## 2. Critical Release Blockers (Must Be Resolved Before Staging Acceptance)

The following items are hard blockers that currently prevent certifying the staging deployment:

| Blocker ID | Category | Description | Impact | Required Resolution |
| :---: | :--- | :--- | :--- | :--- |
| **BLK-01** | Infrastructure | **No Dedicated Staging Server** | Staging acceptance cannot occur on a local development workstation. | Project owner must provision a dedicated Linux (Ubuntu 22.04/24.04) or Windows host. |
| **BLK-02** | Networking & TLS | **No Staging FQDN or TLS Certificates** | Reverse proxy cannot terminate HTTPS or test secure cookie exchange (`__Host-` prefixes). | Project owner must allocate DNS hostname (e.g. `staging.athlete-mgmt.internal`) and TLS certs. |
| **BLK-03** | Database | **Unverified Database Disaster Recovery** | Database restore drill into an isolated staging database could not be executed safely. | Execute `pg_restore` drill on the newly provisioned staging PostgreSQL 18 instance. |
| **BLK-04** | Secrets Management | **Staging Environment Variables Unpopulated** | Live staging instance cannot start with development keys. | Project owner must populate secure staging secrets from `.env.production.example`. |

---

## 3. Operational Requirements & Technical Debts (Non-Blocking for Staging)

These items do not block initial staging deployment, but must be addressed prior to any production promotion:

| Item ID | Category | Description | Recommendation |
| :---: | :--- | :--- | :--- |
| **OPR-01** | Data Lifecycle | **Host-Native Retention Purge Scheduling** | Install daily cron `/etc/cron.daily/athlete_purge` to execute `DataQualityFramework.purge_expired_rejections(retention_days=30)`. |
| **OPR-02** | Roster Modeling | **Sub-Team Roster Junction Table** | If coach authorization must be restricted below the Organization level to specific athletic sub-teams, add a migration for `team_memberships`. |
| **OPR-03** | Redaction Tuning | **Sensitive Key Substring Expansion** | Expand `SyncEngine.SENSITIVE_PAYLOAD_KEYS` to include `"credential"`, `"cred"`, `"auth"`, and `"pass"` to catch singular variations. |
| **OPR-04** | Third-Party Sandboxes | **Strava Developer Portal App Registration** | Register an official staging application in Strava developer portal to promote Strava adapter to sandbox testing. |

---

## 4. Exact Decisions & Authorizations Required from Project Owner

To proceed with live staging deployment, the project owner must provide input and authorization on the following four decisions:

```
┌──────────────────────────────────────────────────────────────────────────────────────┐
│                      PROJECT OWNER DECISION CHECKLIST                                │
├──────────────────────────────────────────────────────────────────────────────────────┤
│ [ ] DECISION 1: Staging Hosting Platform                                             │
│     Approve hosting provider (AWS EC2, DigitalOcean Droplet, GCP Compute, or         │
│     on-premises bare metal) and authorize VM allocation (4 vCPU / 8 GB RAM / 50 GB). │
│                                                                                      │
│ [ ] DECISION 2: Domain Name & Networking                                             │
│     Provide designated staging domain name and authorize Let's Encrypt automated     │
│     ACME TLS certificate issuance.                                                   │
│                                                                                      │
│ [ ] DECISION 3: Third-Party Developer Credentials                                    │
│     Provide Strava API Sandbox Client ID and Client Secret, or confirm that Strava   │
│     should remain in local contract simulator mode during staging.                   │
│                                                                                      │
│ [ ] DECISION 4: Official Release Tagging Approval                                    │
│     Grant explicit authorization to cut and push Git tag `v1.0.0-rc1` against        │
│     commit `49698ea` upon completion of the staging deployment drill.                │
└──────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 5. Proposed Next Execution Sequence

Upon receiving project owner approval and host credentials:
1. **Host Setup:** Execute automated native setup script (`STAGING_DEPLOYMENT_REPORT.md` Section 4) on target server.
2. **Database Provisioning:** Initialize PostgreSQL 18 and apply Alembic head `e7f8a91b2c3d`.
3. **Backup & Restore Drill:** Execute full backup and test restoration on staging instance to resolve `BLK-03`.
4. **Service Startup:** Start systemd services (`athlete-staging.service`, `nginx.service`).
5. **Acceptance Re-test:** Re-run `staging_acceptance_test.py` over HTTPS against staging domain.
6. **Final Staging Sign-Off:** Promote `v1.0.0-rc1` to STAGING ACCEPTED.
