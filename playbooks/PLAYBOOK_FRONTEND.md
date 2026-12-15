---
id: FRONTEND
version: 2.0.0
status: active
last_reviewed: 2026-12-05
review_cadence_days: 90
owner: client-platform
depends_on: [URLS, SECURITY, BACKEND]
---

# PLAYBOOK_FRONTEND.md — Frontend architecture playbook

## Parts

This playbook is split so each file stays navigable. Sections keep
their original numbers; a reference to a section not in this file lives in a
sibling part.

| Part | File | Covers |
|---|---|---|
| 1 | [`PLAYBOOK_FRONTEND.md`](PLAYBOOK_FRONTEND.md) | 1. Overview and hexagonal architecture + MVVM … 4. Recommended technology stack per capability and module |
| 2 | [`PLAYBOOK_FRONTEND_PART2.md`](PLAYBOOK_FRONTEND_PART2.md) | 5. Per-page internationalization (`{page}_{lang}.json`) in `landings` and all modules … 10. Acceptance checklist (Definition of Done) |


Complete architectural contract to build, validate, internationalize, animate,
visualize data and operate production-grade frontend applications across the
product ecosystem: **React (Web SPA / SSR)**, **React Native (Mobile)** and
**Chrome Extension (MV3)**. Every client shares **MVVM + typed SDK**, respects
the route contract in `PLAYBOOK_URLS.md`, keeps 1:1 alignment with the *vertical
slices* of `PLAYBOOK_BACKEND.md`, and guarantees strict segregation of domains
(`landings`, `auth`, `user`, `admin`, `tests`).

The fundamental rules that govern this document are:

1. **View → ViewModel → SDK.** The **View** renders derived state and dispatches
   user events or intents. The **ViewModel** encapsulates presentation state,
   form validation, use-case orchestration and the commands (`load`, `save`,
   `launch`, `paginate`, `openModal`). The **SDK** is the only component
   authorized to talk to the backend.
2. **The SDK mirrors the route contract.** The
   `sdk.{userType}.{module}.{resource}` hierarchy maps 1:1 to
   `/api/v1/{userType}/{module}/{resource}` and to the types generated from
   OpenAPI.
3. **ViewModels and the SDK are platform-agnostic.** The **Views** are
   platform-specific (`web`, `native`, `extension`). Every environment difference
   (secure storage, navigation, messaging, clipboard, notifications) enters
   through **ports** (*ports*).
4. **The `{userType}` segment is an experience space, never security.** Client
   permissions and roles steer the user interface; effective authorization
   always happens in the backend.
5. **One feature or module = one *vertical slice*.** The module name in the
   frontend, in the routes, in the SDK, in the per-page translations and in the
   permissions prefix keeps canonical consistency.
6. **Per-page internationalization (`{page}_{lang}.json`).** Both the `landings`
   pages and every page inside each module (`auth`, `user`, `admin` and domain
   modules) organize and load their translations in per-page, per-language files
   (`{page}_{lang}.json`, for example `home_es.json`, `home_en.json`,
   `pricing_es.json`, `leads-list_es.json`, `users-table_en.json`), avoiding
   giant translation monoliths and enabling granular, safe loading with
   controlled *fallback*.
7. **Dynamic visual identity per project (colors and isotype).** The design
   system takes the colors (primary, secondary, accent, surfaces, semantic,
   contrast) and the **isotype** (vector *brand isotype* / *brand mark* and
   *light/dark/monochrome* variants) from the project configuration and
   *tokens*, instead of hardcoding brand colors or logos into reusable
   components.
8. **D3.js and Motion are mandatory first-class capabilities.** Interactive and
   custom data visualizations are built with **D3.js** (with clean lifecycle and
   *resize* coordination in React), and transitions, micro-interactions, *layout
   animations*, gestures and modals are implemented with **Motion**
   (`motion/react`), honoring `prefers-reduced-motion` and accessibility.

---

## 1. Overview and hexagonal architecture + MVVM

```text
┌───────────────────────────────────── CLIENT (web | native | extension) ──────────────────────────────────────┐
│                                                                                                                │
│  [View (React 19 / RN / MV3)]  ◄── state + commands + i18n ({page}_{lang}.json) + Motion + D3.js ───┐       │
│           │                                                                                            │       │
│           ▼ dispatches events / actions                                                                │       │
│  [ViewModel (pure TS, no React/DOM)] ──► [Ports: Navigator, Notifier, Permissions, Modal, Storage]   │       │
│           │                                                                                            │       │
│           ▼ invokes typed methods                                                                      │       │
│  [Shared SDK (sdk.{scope}.{module}.{resource})] ──► [Ports: TokenStore, Transport, Clock]              │       │
│           │                                                                                            │       │
│           ▼ HTTP / SSE / WebSocket (X-Tenant-Id, X-Correlation-Id, Idempotency-Key, retry)             │       │
└───────────┼────────────────────────────────────────────────────────────────────────────────────────────┘       │
            ▼                                                                                                   │
   [Backend API /api/v1]                                                                                        │
```

### 1.1 Responsibilities per layer

| Layer | Main responsibility | What it may know | What it must not know |
|---|---|---|---|
| **View** | Render JSX/UI components, bind ViewModels, load `{page}_{lang}.json` dictionaries, render optimized images, D3.js charts and Motion modals, accessibility (`ARIA`, keyboard, focus) | Typed ViewModel output, `ui-web` / `ui-native`, `tokens` + brand identity (colors and isotype), UI/i18n/Motion/D3 utilities | SDK instances, direct `fetch`/HTTP, session tokens, business rules, retry logic or complex pagination |
| **ViewModel** | Presentation state (`UiStatus`), data mapped for the view, pagination, filters, form state and field errors, opening/closing flow modals, commands (`submit`, `delete`, `refresh`, `export`) | SDK, ports (`Navigator`, `Notifier`, `Permissions`, `ModalService`, `Clock`), domain types and contracts | `react`, `react-dom`, `react-native`, `chrome.*`, `motion/react`, `d3`, `HTMLElement`/`Window` objects |
| **SDK / Model** | Typed API client, DTOs generated from OpenAPI, interceptors (auth, tenant, correlation, idempotency, *retry*, error mapping), pagination support and *streams* | HTTP/JSON contract, ports (`TokenStore`, `Transport`, `Clock`), contract types | React, visual components, navigation, browser-only or extension-only APIs |
| **Contracts & Core** | Route schemas, permissions, errors, *realtime* events, policies, base *tokens*, project identity (colors and isotype) and port interfaces | Language standards and typed schemas | Concrete network, storage, view or *framework* implementations |

### 1.2 Dependency rules (automatically verified)

| From | May import | May not import |
|---|---|---|
| `views` | Its own `viewmodels`, `ui-web` / `ui-native`, `tokens` / `brand`, `i18n`, `motion/react`, `d3` (inside visualization wrappers) | Internal `sdk` implementations (only types exported by the ViewModel), other modules directly without their public contract |
| `viewmodels` | `sdk`, `core` (ports and types), `contracts` | `react`, `react-dom`, `react-native`, `chrome`, routers, animation or DOM libraries |
| `sdk` | `core` (ports and types), `contracts` | `react`, `ui-*`, `viewmodels`, browser or platform global APIs |
| `core` and `contracts` | Nothing outside the contracts/ports domain | `views`, `viewmodels`, `sdk`, UI or platform libraries |

These rules are enforced in CI through `dependency-cruiser` and the ESLint rules
`no-restricted-imports` + `no-restricted-globals`. Any violation blocks the
*merge*.

---

## 2. Dynamic project identity: colors and isotype

A multi-project enterprise frontend or *white-label* / *multi-brand* app must
not hardcode scattered hex colors or a static isotype inside business
components. Every project defines its **visual identity** in a brand manifest
and a set of semantic *tokens* that simultaneously feed CSS/Tailwind, UI
themes, D3.js charts and the rendering of the **isotype**.

### 2.1 Project identity contract (`brand.config.ts` / `brand-manifest.json`)

Every project registers:

* **Brand and semantic colors:**
  * `brand.primary` and `brand.primaryForeground` (project primary color and guaranteed contrast).
  * `brand.secondary` and `brand.accent` (accents, secondary calls to action, highlights).
  * `surfaces` (`background`, `surface`, `surfaceElevated`, `surfaceSubtle`, `border`).
  * `text` (`primary`, `secondary`, `muted`, `inverse`).
  * `semantic` (`success`, `warning`, `danger`, `info`) and their soft border/background variants.
  * `charts.palette` (ordered sequence of highly legible, high-contrast colors for data series in **D3.js** and charts, including color-blindness / high-contrast support).
* **Isotype (*Brand Isotype*) and project logos:**
  * `isotype`: SVG component or vector/raster *asset* of the pure isotype (without *wordmark* when a compact mode is required, or with `mark`, `lockup-horizontal`, `lockup-stacked`, `mono-light`, `mono-dark`, `tinted` variants).
  * Isotype usage rules: minimum clear space, minimum size in pixels, automatic adaptation to light/dark theme or the project background color, and internationalized `alt` / `aria-label` (`{brand.isotypeAlt}`).

### 2.2 Propagating color and isotype to UI, modals, paginators and D3.js

1. **CSS variables and *design tokens*:** On application start or when the
   project profile/theme changes, the variables (`--color-brand-primary`,
   `--color-brand-secondary`, `--color-surface`, `--color-chart-1` ..
   `--color-chart-8`, etc.) and the brand context (`BrandProvider`) are
   injected.
2. **Isotype in `landings`, `auth`, `user` and `admin`:** The
   `<BrandIsotype variant="mark" size="md" />` component reads the configured
   isotype of the active project and automatically adjusts its contrast on
   light backgrounds, dark backgrounds, or backgrounds using the project primary
   color.
3. **Charts with D3.js:** D3 components consume the project palette
   (`tokens.charts.palette` and resolved CSS variables) instead of *hardcoded*
   colors, keeping visual consistency between KPI cards, paginated tables,
   detail modals and analytics charts.

---

## 3. Complete directory structure

The structure explicitly covers the five requested pillars —**`landings`**,
**`auth`**, **`user`**, **`admin`** and **`tests`**—, the **per-page
internationalization (`{page}_{lang}.json`)** both in `landings` and in each
module of `auth`, `user`, `admin` and the domain modules, plus shared packages
for `sdk`, `viewmodels`, `tokens`, `brand`, `ui-web`, `ui-native`, image
components, D3.js charts, paginators, modals and Motion animations.

```text
.
├── apps/
│   ├── web/                                        # Main web application (React 19 + Vite / TanStack Router)
│   │   ├── public/
│   │   │   ├── favicon.svg
│   │   │   ├── robots.txt
│   │   │   └── assets/
│   │   │       ├── brand/                          # Project isotypes and logos (svg, png, webp, avif)
│   │   │       ├── landings/                       # Hero images, illustrations, mockups and social proof
│   │   │       └── placeholders/                   # Placeholders and empty states
│   │   ├── src/
│   │   │   ├── main.tsx                            # App bootstrap, brand loading, i18n, MotionConfig and router
│   │   │   ├── app/
│   │   │   │   ├── App.tsx                         # Root composition and global providers
│   │   │   │   ├── providers.tsx                   # QueryClient, BrandProvider, I18nProvider, MotionConfig, ModalHost
│   │   │   │   ├── error-boundary.tsx              # Per-route and per-module error boundaries with correlationId
│   │   │   │   └── guards.tsx                      # Experience guards (Auth, UserType, Permission) — UX
│   │   │   ├── routes/
│   │   │   │   ├── router.tsx                      # Typed route tree and synchronization with PLAYBOOK_URLS
│   │   │   │   ├── landing.routes.ts               # Public landing routes (/ , /pricing , /features , etc.)
│   │   │   │   ├── auth.routes.ts                  # Authentication routes (/auth/login , /auth/register , etc.)
│   │   │   │   ├── user.routes.ts                  # User experience routes (/app/... -> /user/...)
│   │   │   │   └── admin.routes.ts                 # Administration routes (/admin/...)
│   │   │   ├── layouts/
│   │   │   │   ├── LandingLayout.tsx               # Header with isotype + language/theme selector, footer, Motion slots
│   │   │   │   ├── AuthLayout.tsx                  # Focused layout for access and identity flows
│   │   │   │   ├── UserLayout.tsx                  # User shell: navigation, pagination/filters, modals, theme
│   │   │   │   └── AdminLayout.tsx                 # Admin shell: governance, audit, D3 metrics, roles
│   │   │   ├── landings/                           # Landing page domain / public marketing
│   │   │   │   ├── pages/
│   │   │   │   │   ├── HomeLandingPage.tsx
│   │   │   │   │   ├── FeaturesLandingPage.tsx
│   │   │   │   │   ├── PricingLandingPage.tsx
│   │   │   │   │   ├── EnterpriseLandingPage.tsx
│   │   │   │   │   └── ContactLandingPage.tsx
│   │   │   │   ├── sections/
│   │   │   │   │   ├── HeroSection.tsx
│   │   │   │   │   ├── InteractiveShowcaseSection.tsx
│   │   │   │   │   ├── MetricsPreviewD3Section.tsx
│   │   │   │   │   ├── PricingComparisonSection.tsx
│   │   │   │   │   └── CtaBannerSection.tsx
│   │   │   │   └── locales/                        # PER-PAGE internationalization: {page}_{lang}.json
│   │   │   │       ├── home_es.json
│   │   │   │       ├── home_en.json
│   │   │   │       ├── home_pt.json
│   │   │   │       ├── features_es.json
│   │   │   │       ├── features_en.json
│   │   │   │       ├── features_pt.json
│   │   │   │       ├── pricing_es.json
│   │   │   │       ├── pricing_en.json
│   │   │   │       ├── pricing_pt.json
│   │   │   │       ├── enterprise_es.json
│   │   │   │       ├── enterprise_en.json
│   │   │   │       ├── enterprise_pt.json
│   │   │   │       ├── contact_es.json
│   │   │   │       ├── contact_en.json
│   │   │   │       └── contact_pt.json
│   │   │   ├── auth/                               # Authentication and session recovery domain
│   │   │   │   ├── pages/
│   │   │   │   │   ├── LoginPage.tsx
│   │   │   │   │   ├── RegisterPage.tsx
│   │   │   │   │   ├── ForgotPasswordPage.tsx
│   │   │   │   │   ├── ResetPasswordPage.tsx
│   │   │   │   │   ├── MfaChallengePage.tsx
│   │   │   │   │   └── SsoCallbackPage.tsx
│   │   │   │   ├── components/
│   │   │   │   │   ├── AuthBrandHeader.tsx
│   │   │   │   │   ├── OAuthProviderButtons.tsx
│   │   │   │   │   └── SessionStatusBanner.tsx
│   │   │   │   └── locales/                        # PER-PAGE internationalization inside auth: {page}_{lang}.json
│   │   │   │       ├── login_es.json
│   │   │   │       ├── login_en.json
│   │   │   │       ├── login_pt.json
│   │   │   │       ├── register_es.json
│   │   │   │       ├── register_en.json
│   │   │   │       ├── register_pt.json
│   │   │   │       ├── forgot-password_es.json
│   │   │   │       ├── forgot-password_en.json
│   │   │   │       ├── forgot-password_pt.json
│   │   │   │       ├── reset-password_es.json
│   │   │   │       ├── reset-password_en.json
│   │   │   │       ├── reset-password_pt.json
│   │   │   │       ├── mfa-challenge_es.json
│   │   │   │       ├── mfa-challenge_en.json
│   │   │   │       ├── mfa-challenge_pt.json
│   │   │   │       ├── sso-callback_es.json
│   │   │   │       ├── sso-callback_en.json
│   │   │   │       └── sso-callback_pt.json
│   │   │   ├── user/                               # End-user experience (aligned with /app and /user)
│   │   │   │   ├── pages/
│   │   │   │   │   ├── DashboardHomePage.tsx
│   │   │   │   │   ├── ProfileSettingsPage.tsx
│   │   │   │   │   ├── NotificationsPage.tsx
│   │   │   │   │   └── WorkspaceActivityPage.tsx
│   │   │   │   ├── modules/                        # User business modules with PER-PAGE i18n
│   │   │   │   │   ├── funnels/
│   │   │   │   │   │   ├── pages/
│   │   │   │   │   │   │   ├── LeadsListPage.tsx
│   │   │   │   │   │   │   ├── LeadDetailPage.tsx
│   │   │   │   │   │   │   └── FunnelAnalyticsPage.tsx
│   │   │   │   │   │   ├── components/
│   │   │   │   │   │   │   ├── FunnelConversionD3Chart.tsx
│   │   │   │   │   │   │   ├── LeadStageModal.tsx
│   │   │   │   │   │   │   └── LeadsPaginationBar.tsx
│   │   │   │   │   │   └── locales/                # {page}_{lang}.json per page of the funnels module
│   │   │   │   │   │       ├── leads-list_es.json
│   │   │   │   │   │       ├── leads-list_en.json
│   │   │   │   │   │       ├── lead-detail_es.json
│   │   │   │   │   │       ├── lead-detail_en.json
│   │   │   │   │   │       ├── funnel-analytics_es.json
│   │   │   │   │   │       └── funnel-analytics_en.json
│   │   │   │   │   ├── projects/
│   │   │   │   │   │   ├── pages/
│   │   │   │   │   │   │   ├── ProjectsListPage.tsx
│   │   │   │   │   │   │   └── ProjectDetailPage.tsx
│   │   │   │   │   │   ├── components/
│   │   │   │   │   │   │   ├── ProjectTimelineD3Chart.tsx
│   │   │   │   │   │   │   ├── LaunchProjectModal.tsx
│   │   │   │   │   │   │   └── ProjectsPaginationBar.tsx
│   │   │   │   │   │   └── locales/                # {page}_{lang}.json per page of the projects module
│   │   │   │   │   │       ├── projects-list_es.json
│   │   │   │   │   │       ├── projects-list_en.json
│   │   │   │   │   │       ├── project-detail_es.json
│   │   │   │   │   │       └── project-detail_en.json
│   │   │   │   │   └── campaigns/
│   │   │   │   │       ├── pages/
│   │   │   │   │       │   ├── CampaignsListPage.tsx
│   │   │   │   │       │   └── CampaignDetailPage.tsx
│   │   │   │   │       ├── components/
│   │   │   │   │       │   ├── CampaignPerformanceD3Chart.tsx
│   │   │   │   │       │   └── CampaignFilterModal.tsx
│   │   │   │   │       └── locales/                # {page}_{lang}.json per page of the campaigns module
│   │   │   │   │           ├── campaigns-list_es.json
│   │   │   │   │           ├── campaigns-list_en.json
│   │   │   │   │           ├── campaign-detail_es.json
│   │   │   │   │           └── campaign-detail_en.json
│   │   │   │   └── locales/                        # {page}_{lang}.json of base user pages
│   │   │   │       ├── dashboard-home_es.json
│   │   │   │       ├── dashboard-home_en.json
│   │   │   │       ├── profile-settings_es.json
│   │   │   │       ├── profile-settings_en.json
│   │   │   │       ├── notifications_es.json
│   │   │   │       ├── notifications_en.json
│   │   │   │       ├── workspace-activity_es.json
│   │   │   │       └── workspace-activity_en.json
│   │   │   ├── admin/                              # Admin console and modules with PER-PAGE i18n
│   │   │   │   ├── pages/
│   │   │   │   │   ├── AdminOverviewPage.tsx
│   │   │   │   │   ├── AuditLogsPage.tsx
│   │   │   │   │   └── SystemPoliciesPage.tsx
│   │   │   │   ├── modules/
│   │   │   │   │   ├── tenants/
│   │   │   │   │   │   ├── pages/
│   │   │   │   │   │   │   ├── TenantsListPage.tsx
│   │   │   │   │   │   │   └── TenantUsersPage.tsx
│   │   │   │   │   │   ├── components/
│   │   │   │   │   │   │   ├── TenantQuotaD3Chart.tsx
│   │   │   │   │   │   │   ├── UserRoleModal.tsx
│   │   │   │   │   │   │   └── TenantUsersPaginationBar.tsx
│   │   │   │   │   │   └── locales/                # {page}_{lang}.json per page of the tenants module
│   │   │   │   │   │       ├── tenants-list_es.json
│   │   │   │   │   │       ├── tenants-list_en.json
│   │   │   │   │   │       ├── tenant-users_es.json
│   │   │   │   │   │       └── tenant-users_en.json
│   │   │   │   │   └── usage-billing/
│   │   │   │   │       ├── pages/
│   │   │   │   │       │   ├── UsageMetricsPage.tsx
│   │   │   │   │       │   └── BillingInvoicesPage.tsx
│   │   │   │   │       ├── components/
│   │   │   │   │       │   ├── UsageTimeseriesD3Chart.tsx
│   │   │   │   │       │   └── InvoiceDetailsModal.tsx
│   │   │   │   │       └── locales/                # {page}_{lang}.json per page of the usage-billing module
│   │   │   │   │           ├── usage-metrics_es.json
│   │   │   │   │           ├── usage-metrics_en.json
│   │   │   │   │           ├── billing-invoices_es.json
│   │   │   │   │           └── billing-invoices_en.json
│   │   │   │   └── locales/                        # {page}_{lang}.json of base admin pages
│   │   │   │       ├── admin-overview_es.json
│   │   │   │       ├── admin-overview_en.json
│   │   │   │       ├── audit-logs_es.json
│   │   │   │       ├── audit-logs_en.json
│   │   │   │       ├── system-policies_es.json
│   │   │   │       └── system-policies_en.json
│   │   │   ├── i18n/                               # Dynamic per-page {page}_{lang}.json loader and cache
│   │   │   │   ├── i18n.config.ts
│   │   │   │   ├── page-loader.ts                  # Resolves and loads {page}_{lang}.json with fallback and validation
│   │   │   │   └── usePageTranslation.ts             # Reactive hook per { scope, page, lang }
│   │   │   └── hooks/                              # React adapter hooks for ViewModels and UI
│   │   │       ├── useViewModel.ts
│   │   │       ├── useModalController.ts
│   │   │       └── usePaginationState.ts
│   │   └── tests/                                  # Local web app tests (UI unit tests, routes, locales)
│   ├── mobile/                                     # React Native client sharing ViewModels, SDK and tokens
│   │   └── src/
│   │       ├── landings/
│   │       ├── auth/
│   │       ├── user/
│   │       └── admin/
│   └── extension/                                  # Chrome MV3 extension sharing ViewModels and SDK through the SW
│       └── src/
│           ├── background/
│           ├── popup/
│           ├── sidepanel/
│           └── content/
├── packages/
│   ├── sdk/                                        # Platform-agnostic typed SDK (sdk.{scope}.{module}.{resource})
│   │   └── src/
│   │       ├── transport/
│   │       ├── resources/
│   │       ├── session/
│   │       └── types/
│   ├── core/                                       # Ports, typed errors, permissions, routes and pure TS utilities
│   │   └── src/
│   │       ├── ports/
│   │       ├── routing/
│   │       ├── pagination/
│   │       └── errors/
│   ├── viewmodels/                                 # React/DOM-agnostic ViewModels (no JSX and no UI libraries)
│   │   ├── landings/
│   │   ├── auth/
│   │   ├── user/
│   │   ├── funnels/
│   │   ├── projects/
│   │   ├── campaigns/
│   │   ├── tenants/
│   │   └── usage-billing/
│   ├── brand/                                      # Dynamic per-project identity: colors, isotype and themes
│   │   └── src/
│   │       ├── brand-schema.ts
│   │       ├── brand-registry.ts                   # Identity selection/loading per project/environment
│   │       ├── isotype-registry.tsx                # Typed registry and renderer of the project isotype
│   │       └── css-variables.ts
│   ├── tokens/                                     # Design tokens (semantic colors, typography, spacing, radii, z-index)
│   │   └── src/
│   ├── ui-web/                                     # Web component system: images, D3, paginators, modals, Motion
│   │   └── src/
│   │       ├── primitives/                         # Accessible Base UI / Radix / shadcn wrappers
│   │       ├── image/                              # SmartImage, PictureAsset, Isotype, Avatar, fallback and lazy loading
│   │       ├── charts/                             # D3CanvasChart, D3SvgChart, axes, scales, tooltips, resize observer
│   │       ├── pagination/                         # PaginationBar, CursorPager, PageSizeSelector, URL state
│   │       ├── modal/                              # AnimatedModal, ConfirmDialog, DrawerModal, focus trap + Motion
│   │       └── motion/                             # MotionPrimitives, PageTransition, StaggerList, ReducedMotionGuard
│   └── ui-native/                                  # Equivalent native components for React Native
└── tests/                                          # Centralized multi-level, per-domain test suite
    ├── _platform/                                  # Architecture, contracts, security, accessibility and performance
    │   ├── architecture/
    │   ├── contracts/
    │   ├── i18n/
    │   ├── brand/
    │   ├── security/
    │   ├── a11y/
    │   └── perf/
    ├── landings/                                   # Landing page tests, {page}_{lang}.json, images and Motion
    │   ├── unit/
    │   ├── integration/
    │   └── e2e/
    ├── auth/                                       # Login, registration, MFA, SSO, token and guard tests
    │   ├── unit/
    │   ├── integration/
    │   ├── contract/
    │   └── e2e/
    ├── user/                                       # User experience tests, modules, pagination, modals and D3
    │   ├── unit/
    │   ├── integration/
    │   ├── contract/
    │   └── e2e/
    └── admin/                                      # Administration tests, tenants, permissions, audit and D3 charts
        ├── unit/
        ├── integration/
        ├── contract/
        └── e2e/
```

---

## 4. Recommended technology stack per capability and module

To keep the engineering modern, typed, maintainable and high performing, each
frontend capability maps to specialized libraries instead of reinventing
critical primitives or mixing several redundant solutions for the same task.

| Capability / *Slice* | Recommended library / standard | Role in the architecture | Valid alternative under ADR |
|---|---|---|---|
| **React UI & state framework** | **React 19** + **TypeScript** (`strict: true`) | *Views*, ViewModel subscription (`useSyncExternalStore`), declarative composition and accessibility | — |
| **Animations, gestures and transitions** | **Motion** (`motion/react` — formerly Framer Motion) | Declarative animations, `AnimatePresence` for modals/routes, `layout` / *shared layout*, gestures (`whileHover`, `whileTap`, `drag`), *scroll progress* (`useScroll`) and `<MotionConfig reducedMotion="user">` | Native CSS transitions for purely static micro-transitions |
| **Data visualization and charts** | **D3.js** (`d3` + `@types/d3` or granular modules `d3-scale`, `d3-shape`, `d3-axis`, `d3-selection`, `d3-zoom`, `d3-brush`, `d3-array`, `d3-hierarchy`) | Line/area charts, bars, funnels, *heatmaps*, graphs, maps/projections, axes, scales, *zoom/pan*, *brushing* and interactive *tooltips* | — (Required by specification for custom and interactive charts) |
| **Typed routing** | **TanStack Router** | Segment-typed routes, typed search/pagination/filters in the URL (`searchParams`), *loaders*, *guards* and per-domain *code-splitting* (`landings`, `auth`, `user`, `admin`) | React Router v7 (library or *framework* mode) |
| **Data caching and synchronization** | **TanStack Query** (behind a cache port/adapter invoked by ViewModels/SDK) | Query cache, *stale-while-revalidate*, hierarchical invalidation by key `[scope, module, resource, ...]`, retries and *offline* state | Own cache adapter on top of the SDK port |
| **Tables and pagination** | **TanStack Table** + own `PaginationBar` / `CursorPager` component | Sorting, multiple selection, typed columns and *row models* combined with cursor, *keyset* or page/size pagination synchronized with the URL | — |
| **Forms and validation** | **Zod** + **TanStack Form** (or *React Hook Form* through an adapter) | Shared validation schemas, typed error messages and clean synchronization with ViewModel commands | — |
| **Accessible UI primitives** | **Base UI** (`@base-ui-components/react`) or **Radix Primitives** + **Tailwind CSS** (tokens as CSS variables) | Dialogs/modals, *popovers*, *dropdowns*, *selects*, *tabs*, *tooltips* with managed focus, *escape*, *ARIA* and safe portals | Own components built on top of accessible primitives |
| **Internationalization (`{page}_{lang}.json`)** | **i18next** + dedicated loader `page-loader.ts` (`{page}_{lang}.json`) | On-demand loading per `{page}_{lang}.json` in `landings`, `auth`, `user`, `admin` and each module; safe interpolation, pluralization and language *fallback* | — |
| **Unit, integration and E2E tests** | **Vitest** + **Testing Library** + **MSW** + **Playwright** | Unit tests for ViewModels/SDK/loaders, integration with HTTP/SSE/WS *mocks*, accessibility tests (`axe-core`) and E2E tests in a real browser | — |

---

---

> Continues in [`PLAYBOOK_FRONTEND_PART2.md`](PLAYBOOK_FRONTEND_PART2.md).
