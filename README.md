# AshkanERP — Enterprise Resource Planning Platform

> A modular desktop ERP platform built with Python, PySide6 and SQLAlchemy, bringing finance, operations, supply chain, people, projects, analytics and enterprise governance into one integrated business system.

[![Python](https://img.shields.io/badge/Python-3.x-blue?logo=python)](https://www.python.org/)
[![PySide6](https://img.shields.io/badge/UI-PySide6%20%2F%20Qt-green?logo=qt)](https://doc.qt.io/qtforpython/)
[![SQLAlchemy](https://img.shields.io/badge/ORM-SQLAlchemy-red)](https://www.sqlalchemy.org/)
[![SQLite](https://img.shields.io/badge/Database-SQLite-blue?logo=sqlite)](https://www.sqlite.org/)
[![Status](https://img.shields.io/badge/Status-Active%20Development-orange)]()

---

## Overview

**AshkanERP** is a modular Enterprise Resource Planning platform designed as a portfolio-scale engineering project.

The goal is to model the architecture and engineering challenges of a large business application rather than building a single-purpose accounting or inventory application.

The platform brings multiple interconnected business domains into a unified desktop application while maintaining separation between:

- UI and presentation
- business services
- data models
- authentication and authorization
- workflow
- reporting
- security
- testing and quality assurance
- backup and disaster recovery

The current release is:

**Version:** `1.28.0`  
**Phase:** `128`  
**Release Type:** `Production`

---

# Business Domains

AshkanERP is designed around multiple enterprise domains.

## Finance & Accounting

- General Ledger
- Finance
- Accounting
- Treasury & Banking
- Accounts Receivable
- Accounts Payable
- Fiscal Period Management
- Financial Planning
- Budgeting
- Financial Reporting
- Tax Management
- Fixed Assets
- Project Accounting
- Intercompany
- Group Consolidation

## Sales & Commercial

- Sales Management
- Order Management
- Sales & Marketing
- CRM
- Customer Management
- Payment Gateway
- After-Sales Service
- Contract Management

## Procurement & Supply Chain

- Procurement
- Purchasing
- Procurement Planning
- Inventory
- Warehouse Management
- Inventory Costing
- Supply Chain
- Logistics
- Fulfillment
- Fleet Management
- International Trade

## Manufacturing & Operations

- Manufacturing
- MRP
- Maintenance / EAM
- Quality Management
- Supplier Quality
- Field Service
- Work Orders
- Service Requests

## People & Organization

- Human Resources
- Payroll
- Organization Management
- Role-Based Access Control
- Permissions
- Workflow Delegation

## Projects & Governance

- Project Management
- Project Accounting
- Contracts
- Legal
- Document Management
- Workflow Automation
- Enterprise Workflow
- Compliance
- Risk & Security
- Audit

## Intelligence & Reporting

- Business Intelligence
- Analytics
- Enterprise Reporting
- Financial Reports
- Report Export
- Operational Dashboards
- KPI-oriented business services

---

# Technical Stack

| Area | Technology |
|---|---|
| Programming Language | Python |
| Desktop UI | PySide6 / Qt |
| ORM | SQLAlchemy 2.x |
| Database | SQLite |
| Authentication | bcrypt |
| Architecture | Modular service-oriented architecture |
| Localization | Persian RTL / English LTR foundations |
| Testing | Functional, regression, module QA and E2E tooling |
| Recovery | Backup / Restore / Disaster Recovery services |

---

# Architecture

The project separates major responsibilities into dedicated layers.

```text
AshkanERP
│
├── app/
│   │
│   ├── core/
│   │   ├── configuration
│   │   ├── localization
│   │   ├── security
│   │   └── application infrastructure
│   │
│   ├── db/
│   │   ├── models
│   │   ├── database
│   │   └── persistence
│   │
│   ├── services/
│   │   ├── accounting
│   │   ├── finance
│   │   ├── inventory
│   │   ├── procurement
│   │   ├── manufacturing
│   │   ├── crm
│   │   ├── hr
│   │   ├── logistics
│   │   ├── reporting
│   │   ├── workflow
│   │   ├── security
│   │   ├── QA
│   │   └── enterprise services
│   │
│   └── ui/
│       ├── main window
│       ├── dashboards
│       ├── module pages
│       ├── navigation
│       └── UX / theme
│
├── scripts/
├── data/
├── requirements.txt
└── run.py
```

The architecture is intended to keep domain logic out of the UI layer and allow additional business capabilities to be introduced without turning the entire application into a tightly coupled monolith.

---

# Engineering Highlights

## Modular Business Architecture

Business capabilities are implemented as separate services and domains rather than concentrating all business logic inside the UI.

This allows different ERP areas to evolve independently while still sharing common enterprise infrastructure.

## Role-Based Access Control

The platform includes foundations for:

- Users
- Roles
- Permissions
- Role-permission mappings
- Authentication
- Security events
- Access-controlled modules

## Workflow & Approvals

The project includes workflow-oriented services covering:

- workflow definitions
- workflow steps
- approval roles
- SLA configuration
- escalation
- delegation
- enterprise workflows
- automated workflow handling

## Security & Governance

Security-related functionality includes services for:

- authentication
- security governance
- enterprise hardening
- audit-oriented operations
- security events
- data integrity
- performance/security monitoring

## Backup & Disaster Recovery

AshkanERP includes a dedicated backup and disaster-recovery layer covering:

- backup records
- restore workflows
- backup validation
- retention-oriented processes
- recovery readiness
- restore-to-copy workflows

## Testing & Quality Assurance

The project includes dedicated services and scripts for:

- Module QA
- Functional QA
- Regression testing
- Stability checks
- Production readiness
- Sandbox E2E testing
- End-to-end workflow validation

---

# Sandbox End-to-End Testing

One of the important engineering features of the current release is **sandbox transaction testing**.

Business transactions can be executed against a temporary copy of the database rather than directly against the live database.

Conceptually:

```text
Live Database
      │
      ▼
Temporary Sandbox Copy
      │
      ├── Create transaction
      ├── Execute business workflow
      ├── Validate result
      └── Verify integrity
      │
      ▼
Discard Sandbox
```

This approach provides a safer environment for testing multi-step business workflows without intentionally modifying production data.

---

# Current Release

## v1.28.0 — Phase 128

The current release includes the progression of the ERP platform through multiple enterprise capabilities and introduces real sandbox E2E transaction testing.

The release metadata identifies:

```text
Product:      AshkanERP
Version:      1.28.0
Phase:        128
Release Type: Production
Database:     External / local runtime database
```

---

# Localization

The application is designed with bilingual enterprise usage in mind.

### Persian

- RTL interface
- Persian-oriented UI
- localized business terminology

### English

- LTR interface
- English business terminology
- international-oriented presentation

The architecture keeps localization concerns separate from core business logic.

---

# Why I Built This Project

ERP software sits at the intersection of software architecture and real-world business processes.

Building AshkanERP has therefore been an exercise in understanding how different enterprise domains interact:

```text
Sales
  ↓
Orders
  ↓
Procurement
  ↓
Inventory
  ↓
Logistics
  ↓
Finance
  ↓
Accounting
  ↓
Reporting
```

At the same time:

```text
Users
  ↓
Roles
  ↓
Permissions
  ↓
Workflows
  ↓
Approvals
  ↓
Audit / Compliance
```

The project focuses on these cross-domain dependencies rather than treating each module as an isolated CRUD application.

---

# Engineering Focus

The main engineering goals of AshkanERP are:

- Clean separation of responsibilities
- Modular architecture
- Maintainable service boundaries
- Strong data integrity
- Secure access control
- Business workflow modelling
- Testability
- Auditability
- Disaster recovery
- Extensibility
- Internationalization
- Enterprise-oriented UX

---

# Roadmap

The architecture is designed to continue evolving toward:

- Advanced MRP
- Demand planning
- Advanced warehouse management
- Omnichannel / POS
- Subscription management
- Advanced quality management
- Enterprise integrations
- API integration layer
- Advanced BI
- Advanced compliance
- ESG and sustainability
- Deeper intercompany processing
- Group consolidation
- Enterprise automation

---

# Running the Application

```powershell
cd E:\project\python\AshkanERP

.venv\Scripts\activate

pip install -r requirements.txt

python run.py
```

For an existing installation, the local database should not be deleted during upgrades unless a complete database reset is intentionally required.

---

# Project Status

AshkanERP is an active personal engineering and portfolio project.

The repository documents both implemented capabilities and the ongoing roadmap. Module names should therefore be interpreted according to their current implementation status rather than as a claim that every listed ERP capability is fully production-deployed.

---

# Portfolio Context

AshkanERP demonstrates practical experience across:

- Python development
- Desktop application engineering
- Qt / PySide6
- SQLAlchemy
- Database modelling
- Enterprise application architecture
- Business-domain modelling
- Authentication & authorization
- RBAC
- Workflow systems
- Testing & QA
- Security engineering
- Backup and disaster recovery
- Reporting and analytics
- ERP architecture

---

## License

This is a personal engineering project.

A license can be added before public distribution.
