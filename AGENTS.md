# OmniRestaurant — Engineering Instructions

## Project Objective

Build a complete, functional restaurant management MVP for the OmniTeckno full-stack engineering assessment.

The application must use real PostgreSQL records, secure APIs, role-based permissions and integrated business workflows.

## Technology Stack

- Frontend: React, TypeScript, Vite
- Styling: Tailwind CSS, shadcn/ui
- Icons: Lucide React
- Routing: React Router
- Server state: TanStack Query
- Backend: Python, Django, Django REST Framework
- Database: PostgreSQL 16 running in Docker
- Authentication: JWT
- API documentation: drf-spectacular / OpenAPI
- Version control: Git
- Future deployment: Ubuntu Linux, Docker Compose, Nginx, Gunicorn

## Existing Environment

- React and Django are already initialized.
- PostgreSQL is configured and running in Docker.
- Database connectivity has been verified.
- Python is available through py -3.13.
- Backend virtual environment is backend/.venv.
- Docker CLI may require its absolute executable path because it is not currently in PowerShell PATH.
- Git is initialized on main.
- No database migrations have been applied.

Preserve the existing working environment. Do not unnecessarily reinstall or reinitialize anything.

## Agent Behavior

- Read TASK.md before implementing.
- Inspect existing files and configuration.
- Work autonomously through the assigned tasks.
- Make reasonable technical decisions independently.
- Do not stop after completing individual modules.
- Ask the user only when genuinely blocked.
- Fix errors encountered during implementation.
- Keep TASK.md updated with actual progress.
- Never mark incomplete or untested features as complete.
- Do not claim success without verification.
- Avoid unnecessary architectural complexity.
- Do not perform production deployment until explicitly requested.

## Backend Standards

- Use a modular Django monolith.
- Organize applications by business domain.
- Create the custom User model before initial migrations.
- Use serializers for validation.
- Separate complex business logic into service functions.
- Use database transactions and row-level locking for critical operations.
- Use Decimal for monetary values.
- Use foreign keys, unique constraints, indexes and timestamps.
- Enforce explicit business state transitions.
- Prevent duplicate payments and duplicate stock deductions.
- Use versioned REST endpoints under /api/v1/.
- Implement consistent API errors, pagination, filtering and search.
- Generate OpenAPI documentation.
- Avoid unnecessary database queries.

## Security Standards

- Enforce permissions on the backend, not just the frontend.
- Implement restaurant-level data isolation.
- Prevent unauthorized access to records belonging to another restaurant.
- Hash all user passwords.
- Keep secrets in environment variables.
- Never commit .env files.
- Configure CORS and CSRF appropriately.
- Maintain audit records for critical actions.
- Use fictional customer data.
- Simulate payments; never integrate real financial transactions.

## Frontend Standards

- Build a professional restaurant operations dashboard.
- Use TypeScript with proper types.
- Create reusable components.
- Connect every functional screen to real backend APIs.
- Implement role-based navigation and protected routes.
- Include loading, empty, error and success states.
- Provide useful form validation and confirmation dialogs.
- Support desktop, tablet and mobile layouts.
- Do not use hardcoded dashboard statistics.
- Do not create nonfunctional buttons or placeholder features.

## Design Direction

- Clean, modern enterprise SaaS interface.
- Light neutral backgrounds.
- Emerald green primary accent.
- Dark, readable typography.
- Manrope or a similar professional sans-serif font.
- Consistent spacing, borders and component styling.
- Compact sidebar navigation.
- Clear operational status indicators.
- Avoid excessive gradients, glassmorphism, oversized headings and unnecessary animations.

## Database Management

- Django models and migrations are the source of truth for the database schema.
- Never manually create application tables through SQL.
- Preserve the PostgreSQL Docker volume.
- Never delete the database volume or reset data without explicit approval.
- Provide an idempotent seed management command.
- Store fictional demo records and role-specific test accounts.

## Testing Standards

Test critical business workflows, permissions, data isolation, invalid transitions, stock deduction, payment settlement and reporting.

Use PostgreSQL for integration testing.

Run frontend lint, TypeScript checks and production build.

Fix discovered errors before reporting completion.

## Completion Standards

At the end of each major execution:

1. Update TASK.md.
2. Report completed and incomplete features.
3. Report tests and their actual results.
4. Document important technical decisions.
5. Update README.md.
6. Provide any necessary manual instructions.
7. Keep the application runnable.
8. Never hide known limitations.