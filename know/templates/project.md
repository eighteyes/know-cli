# Project Context

> **Note**: This document references entities in `.ai/know/spec-graph.json` and `.ai/know/code-graph.json`. Use the **know-tool skill** to query these graphs for detailed information.

## Purpose

[High-level description of what this project does and why it exists]

**Key Users**: `user:developer`, `user:end-user`
**Primary Objectives**: `objective:build-features`, `objective:analyze-data`
**Core Features**: `feature:user-auth`, `feature:data-export`

## Tech Stack

**Language**: [Primary language]
**Frameworks**: [Main frameworks/libraries]
**Key Dependencies**: `external-dep:react`, `external-dep:postgresql`, `external-dep:redis`

## Architecture Overview

[Plain language description of how the system is organized]

**Core Modules**: `module:main`, `module:core`, `module:api`
**Packages**: `package:src`, `package:tests`, `package:config`
**Integration Points**: `module:main` → `component:cli-commands`, `module:api` → `component:rest-endpoints`

### Architecture Patterns
[Design patterns: MVC/MVVM/microservices/event-driven | Architectural style | Key integration patterns]

## Project Conventions

### Code Style
[Formatter: Prettier/Black/Ruff | Linter: ESLint/Pylint | Naming: camelCase/snake_case | File naming patterns]

### Testing Strategy
[Framework: Jest/pytest/etc | Coverage requirements | Test organization | CI/CD testing]

### Git Workflow
[Branch naming: feature/fix/etc | Commit conventions: Conventional Commits/etc | PR process]

## Domain Context

[Domain-specific knowledge that AI assistants need to understand]

**Business Logic**: `business-logic:order-processing`, `business-logic:inventory-sync`
**Data Models**: `data-model:user-schema`, `data-model:product-catalog`

## Important Constraints

**Technical**: [Performance requirements | Platform/runtime constraints | API/protocol requirements]
**Security**: [Authentication/authorization | Data protection | Compliance requirements]
**Deployment**: [Target platforms | CI/CD pipeline | Environment-specific constraints]

## Graph Summary

**Spec Graph**: [X entities] - Maps user intent to features
**Code Graph**: [Y entities] - Maps implementation structure
**Status**: [run `know check validate`]

---

*For detailed graph exploration, activate the know-tool skill*
