# AshkanERP — Phase 103

## Advanced After-Sales & Field Service

Phase 103 adds an enterprise after-sales and field-service layer on top of Phase 102.

### Highlights
- Customer warranties and coverage records
- Service requests with SLA due time and priority
- Field Service Work Orders and technician assignment
- Service parts usage and service cost tracking
- Work Order completion and service resolution
- Service activities / status history
- Service KPI dashboard: requests, open workload, SLA breaches, active work orders, service cost
- RBAC permissions: `service.view`, `service.manage`
- Additive database migration; existing data is preserved

## Run

```powershell
cd E:\project\python\AshkanERP
.venv\Scripts\activate
python run.py
```

Do not delete `data\\ashkanerp.db` when upgrading from an earlier phase.


## Phase 119
Backup, Restore & Disaster Recovery Center — verified SQLite backups, restore-to-copy, retention, validation history, and DR readiness.

## Phase 127
See `README_PHASE127.md` for End-to-End Business Workflow QA and cross-module workflow readiness checks.


## Phase 128
Real Sandbox E2E Transaction Testing. Business transactions are executed only against a temporary copy of the database; the live database is preserved.
"# ashkan-erp-platform" 
"# ashkan-erp-platform" 
