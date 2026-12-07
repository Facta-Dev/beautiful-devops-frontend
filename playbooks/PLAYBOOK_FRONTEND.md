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

## 5. Per-page internationalization (`{page}_{lang}.json`) in `landings` and all modules

The per-page internationalization requirement states that **every page of
`landings`** and **every page of every module** (in `auth`, `user`, `admin` and
the domain submodules) has its own per-page, per-language translation file
following the pattern:

```text
{page}_{lang}.json
```

Concrete examples:

* In `apps/web/src/landings/locales/`:
  * `home_es.json`, `home_en.json`, `home_pt.json`
  * `pricing_es.json`, `pricing_en.json`, `pricing_pt.json`
  * `features_es.json`, `features_en.json`, `features_pt.json`
* In `apps/web/src/auth/locales/`:
  * `login_es.json`, `login_en.json`, `login_pt.json`
  * `register_es.json`, `register_en.json`, `register_pt.json`
  * `mfa-challenge_es.json`, `mfa-challenge_en.json`, `mfa-challenge_pt.json`
* In `apps/web/src/user/modules/funnels/locales/`:
  * `leads-list_es.json`, `leads-list_en.json`, `leads-list_pt.json`
  * `lead-detail_es.json`, `lead-detail_en.json`, `lead-detail_pt.json`
  * `funnel-analytics_es.json`, `funnel-analytics_en.json`, `funnel-analytics_pt.json`
* In `apps/web/src/admin/modules/tenants/locales/`:
  * `tenants-list_es.json`, `tenants-list_en.json`, `tenants-list_pt.json`
  * `tenant-users_es.json`, `tenant-users_en.json`, `tenant-users_pt.json`

### 5.1 Design and loading rules for `{page}_{lang}.json`

1. **Per-page cohesion:** Each `{page}_{lang}.json` file contains exclusively
   the visible keys of that page and its direct subcomponents (titles,
   subtitles, field labels, button texts, validation messages, table headers,
   chart/modal labels, image and isotype `alt`).
2. **Bounded shared common keys:** Only cross-cutting shell or brand elements
   (for example `brand`, `navigation`, `commonActions`, `pagination`,
   `statusLabels`) live in a minimal common space; everything else lives in
   `{page}_{lang}.json`.
3. **Dynamic loading and in-memory cache:** When navigating to a page (for
   example `pricing` in `landings` or `leads-list` in `user/modules/funnels`),
   the loader requests `{page}_{lang}.json` for the active language (`lang`),
   falling back to the default language (`defaultLang`, e.g. `es` or `en`) when
   the requested language is missing or incomplete, and caching the resolved
   dictionary by `(namespace, page, lang)`.
4. **No literal text in ViewModels or Views:** ViewModels emit codes/keys or
   structured states; Views resolve the text through the page *hook*
   `usePageTranslation({ domain, module, page })`.
5. **Validation in CI:** A platform *test* (`tests/_platform/i18n/`) verifies
   that every page declared in the routes has its `{page}_{lang}.json` files for
   the supported languages, that they are valid JSON, that there are no orphan
   or broken keys, and that interpolation does not fail.

### 5.2 `{page}_{lang}.json` example

`apps/web/src/landings/locales/pricing_en.json`:

```json
{
  "pageTitle": "Transparent plans and pricing",
  "pageSubtitle": "Scale your operation without surprises or hidden blocks.",
  "brandIsotypeAlt": "Project isotype",
  "heroImageAlt": "Interactive panel of real-time metrics and funnels",
  "billingCycle": {
    "monthly": "Monthly",
    "annual": "Annual (save up to 20%)",
    "badgeSave": "Annual savings"
  },
  "tiers": {
    "starter": {
      "name": "Starter",
      "cta": "Start free",
      "description": "Ideal for teams starting their operation."
    },
    "growth": {
      "name": "Growth",
      "cta": "Try Growth",
      "description": "Advanced analytics with D3, automation and collaboration."
    },
    "enterprise": {
      "name": "Enterprise",
      "cta": "Talk to sales",
      "description": "Multi-tenant governance, audit, SSO and a dedicated SLA."
    }
  },
  "chart": {
    "title": "Cost projection by event volume",
    "xAxisLabel": "Monthly events (thousands)",
    "yAxisLabel": "Estimated cost (USD)"
  }
}
```

---

## 6. Images, D3.js, pagination, modals and motion in React

### 6.1 Image and isotype management

* **Optimization and modern formats:** Serve images in modern formats
  (`AVIF` / `WebP` with `PNG`/`JPG` *fallback*, or vector SVG for isotypes and
  icons) through `<picture>` and the `width`, `height`, `srcSet`, `sizes`,
  `loading="lazy"` (for images below the *above-the-fold*) and `decoding="async"`
  attributes.
* **Avoid *Cumulative Layout Shift* (CLS):** Every image or isotype must reserve
  its aspect ratio or explicit dimensions before loading.
* **Loading and error states:** If a remote or *asset* image fails, the
  `SmartImage` component shows a clean *fallback* with the project color/isotype
  and a descriptive `alt` attribute, avoiding broken browser icons.

### 6.2 Charts and interactive visualizations with D3.js

**D3.js** is used for interactive, analytical and custom data visualizations
(time series, conversion funnels, stage distribution, maps/hierarchies,
comparison charts in `user` and `admin`, and showcase visualizations in
`landings`).

Strict rules for integrating **D3.js** with **React 19**:

1. **Separation of responsibilities (DOM / SVG vs. React state):**
   * The data, filters, ranges and selections live in the **ViewModel** and in
     the view props.
   * The D3 component encapsulates the `<svg>` or `<canvas>` container, computes
     scales (`d3.scaleLinear`, `d3.scaleBand`, `d3.scaleTime`, `d3.scaleOrdinal`),
     shape generators (`d3.line`, `d3.area`, `d3.arc`), axes (`d3.axisBottom`,
     `d3.axisLeft`), transitions, *zoom/brush* and *hover/click* interaction.
2. **Clean updates and resource cleanup:**
   * Use `useRef` on the SVG/canvas container and `useEffect` / `useLayoutEffect`
     with cleanup (`cleanup`) on unmount or container change, plus
     `ResizeObserver` for responsive adaptability without overflow.
   * Apply the project identity colors and the chart palette
     (`brand.charts.palette`).
3. **Accessibility in D3 charts:**
   * Include `<title>`, `<desc>` and `role="img"` / `aria-label` attributes
     internationalized from `{page}_{lang}.json`, plus an accessible data table
     or textual summary for screen readers when the chart is key to the
     decision.

### 6.3 Consistent pagination in lists and tables

Every high-volume list (`leads`, `projects`, `campaigns`, `tenants`, `users`,
`audit-logs`, `billing-invoices`) must use an explicit pagination model
supported by the SDK and the ViewModel:

* **Strategy support:**
  * **Cursor / *keyset pagination*** (`cursor`, `nextCursor`, `prevCursor`,
    `hasMore`, `limit`) for real-time flows or large and mutable sets.
  * **Offset / page pagination** (`page`, `pageSize`, `totalItems`, `totalPages`)
    when the API and the view require direct page jumps and a page size
    selector (`10`, `25`, `50`, `100`).
* **URL synchronization (`searchParams`):** The page/cursor state, `pageSize`,
  sorting (`sortBy`, `sortDir`) and filters are reflected in the URL query
  parameters so the link is shareable, reloadable and compatible with the
  browser back/forward buttons.
* **`PaginationBar` component:** Shows the visible range (`showing X–Y of Z` or
  `page N`), previous/next controls, a page size selector and automatic
  disabling during `isLoading` or `isFetching`, preventing accidental double
  clicks.

### 6.4 Accessible animated modals with Motion

Modals (destructive confirmations, *lead* stage editing, role assignment in
`admin`, invoice inspection, advanced filters or previews) combine **UI
primitive accessibility** (`Base UI` / `Radix` Dialog) with **Motion**
(`motion/react`):

* **Animated lifecycle (`AnimatePresence`):** Smooth mount and unmount with
  opacity and scale/offset transitions (`initial`, `animate`, `exit`), honoring
  `<MotionConfig reducedMotion="user">`.
* **Mandatory accessibility:** Trap focus inside the open modal, return focus
  to the trigger element on close, close on `Escape` and *backdrop* (when it is
  not a blocking critical action), and bind `aria-labelledby` and
  `aria-describedby` from `{page}_{lang}.json`.
* **Control from the ViewModel / `ModalService`:** The ViewModel decides when to
  open a flow modal (for example `openStageModal(leadId)` or
  `confirmDelete(userId)`), receives the typed result and runs the corresponding
  command in the SDK.

### 6.5 Motion across the frontend (`motion/react`)

**Motion** is used intentionally and sparingly in:

* Section transitions and *micro-interactions* in `landings` (*hero* entrance,
  *scroll progress* bound to `useScroll`, interactive cards with `whileHover` /
  `whileTap`).
* Modals, *drawers*, *toasts* and *tabs* (`AnimatePresence` and shared *layout*
  animations).
* Smooth state transitions in `user` and `admin` without delaying
  interactivity or blocking the main thread.
* **Golden rule of performance and accessibility:** Prefer animating
  GPU-accelerated properties (`transform`: `x`, `y`, `scale`, `rotate` and
  `opacity`), avoid animating heavy *layout* properties in large lists with
  hundreds of nodes, and always honor `prefers-reduced-motion`.

---

## 7. Frontend design patterns (MVVM + SDK)

### 7.1 Platform-agnostic ViewModel pattern with reactive subscription

```ts
// packages/viewmodels/funnels/leads-list.vm.ts
export type UiStatus =
  | 'idle'
  | 'loading'
  | 'ready'
  | 'empty'
  | 'offline'
  | 'forbidden'
  | 'not-found'
  | 'error';

export interface PaginationMeta {
  page: number;
  pageSize: number;
  totalItems: number | null;
  nextCursor: string | null;
  hasMore: boolean;
}

export interface LeadsListVmState {
  status: UiStatus;
  items: LeadItemVm[];
  pagination: PaginationMeta;
  searchQuery: string;
  selectedStage: string | null;
  activeLeadForModal: LeadItemVm | null;
  errorMessageKey: string | null;
  correlationId: string | null;
}

export interface LeadsListViewModel {
  getState(): LeadsListVmState;
  subscribe(listener: () => void): () => void;
  load(params?: { page?: number; pageSize?: number; cursor?: string | null; q?: string; stage?: string | null }): Promise<void>;
  setPage(page: number): Promise<void>;
  setPageSize(pageSize: number): Promise<void>;
  nextCursorPage(): Promise<void>;
  openStageModal(leadId: string): void;
  closeStageModal(): void;
  confirmStageChange(leadId: string, nextStage: string): Promise<boolean>;
  destroy(): void;
}
```

### 7.2 Typed SDK pattern per domain (`sdk.{userType}.{module}.{resource}`)

```ts
// packages/sdk/src/resources/app/funnels.leads.ts
export interface ListLeadsQuery {
  page?: number;
  pageSize?: number;
  cursor?: string | null;
  q?: string;
  stage?: string | null;
  signal?: AbortSignal;
}

export interface PaginatedResult<T> {
  items: T[];
  page: number;
  pageSize: number;
  totalItems: number | null;
  nextCursor: string | null;
  hasMore: boolean;
}

export interface AppFunnelsLeadsResource {
  list(query: ListLeadsQuery): Promise<PaginatedResult<LeadDto>>;
  get(leadId: string, signal?: AbortSignal): Promise<LeadDto>;
  updateStage(
    leadId: string,
    payload: { stage: string },
    options?: { idempotencyKey?: string; signal?: AbortSignal },
  ): Promise<LeadDto>;
}
```

### 7.3 Declarative, responsive D3.js chart component pattern

React renders the SVG; d3 only provides the math (scales, shapes, ticks).
`d3-selection`, `d3-axis` and `d3-transition` are not imported: mutating the
DOM by hand breaks SSR, token-based theming and headless assertions. The size
is measured by `useChartSize`; each chart paints its `<rect>`/`<line>` as JSX
and adds an `sr-only` table with the same data (WCAG 1.1.1).

```tsx
// apps/web/src/user/modules/funnels/components/FunnelConversionD3Chart.tsx
import { useMemo } from 'react';
import { scaleBand, scaleLinear } from 'd3-scale';
import { ChartDataTable, ChartEmpty } from '../../ui/charts/chart-shell';
import { useChartSize } from '../../ui/charts/use-chart-size';

export interface FunnelStageDatum {
  stage: string;
  count: number;
}

export function FunnelConversionD3Chart({
  data,
  ariaLabel,
  height = 280,
}: {
  data: FunnelStageDatum[];
  ariaLabel: string;
  height?: number;
}) {
  const [ref, size] = useChartSize<HTMLDivElement>(640);
  const margin = { top: 16, right: 20, bottom: 36, left: 48 };
  const innerWidth = Math.max(size.width - margin.left - margin.right, 100);
  const innerHeight = Math.max(height - margin.top - margin.bottom, 80);
  const max = Math.max(...data.map((d) => d.count), 1);

  const x = useMemo(
    () =>
      scaleBand<string>()
        .domain(data.map((d) => d.stage))
        .range([0, innerWidth])
        .padding(0.24),
    [data, innerWidth],
  );
  const y = useMemo(
    () => scaleLinear().domain([0, max * 1.1]).nice().range([innerHeight, 0]),
    [max, innerHeight],
  );

  if (data.length === 0) return <ChartEmpty message={ariaLabel} />;

  return (
    <div ref={ref}>
      <svg viewBox={`0 0 ${size.width} ${height}`} role="img" aria-label={ariaLabel}>
        <title>{ariaLabel}</title>
        {data.map((d) => (
          <rect
            key={d.stage}
            x={x(d.stage)}
            y={y(d.count)}
            width={x.bandwidth()}
            height={innerHeight - y(d.count)}
            fill="var(--color-chart-1)"
          />
        ))}
        {data.map((d) => (
          <text
            key={d.stage}
            x={(x(d.stage) ?? 0) + x.bandwidth() / 2}
            y={innerHeight + 20}
            textAnchor="middle"
          >
            {d.stage}
          </text>
        ))}
      </svg>
      <ChartDataTable
        caption={ariaLabel}
        columns={[{ header: 'Stage' }, { header: 'Count' }]}
        rows={data.map((d) => [d.stage, String(d.count)])}
      />
    </div>
  );
}
```

### 7.4 Animated modal pattern with Motion and accessibility

```tsx
// packages/ui-web/src/modal/AnimatedModal.tsx
import type { ReactNode } from 'react';
import { useEffect } from 'react';
import { AnimatePresence, motion } from 'motion/react';

interface AnimatedModalProps {
  open: boolean;
  onClose: () => void;
  titleId: string;
  title: string;
  children: ReactNode;
}

export function AnimatedModal({ open, onClose, titleId, title, children }: AnimatedModalProps) {
  useEffect(() => {
    if (!open) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        onClose();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [open, onClose]);

  return (
    <AnimatePresence>
      {open && (
        <motion.div
          role="dialog"
          aria-modal="true"
          aria-labelledby={titleId}
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.18 }}
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
          onClick={onClose}
        >
          <motion.div
            initial={{ opacity: 0, scale: 0.96, y: 8 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.97, y: 6 }}
            transition={{ type: 'spring', stiffness: 360, damping: 28 }}
            className="w-full max-w-lg rounded-xl border border-[var(--color-border)] bg-[var(--color-surface-elevated)] p-6 text-[var(--color-text-primary)] shadow-xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="mb-4 flex items-center justify-between">
              <h2 id={titleId} className="text-lg font-semibold">
                {title}
              </h2>
              <button
                type="button"
                onClick={onClose}
                aria-label="Close"
                className="rounded-md px-2 py-1 text-sm opacity-75 hover:opacity-100"
              >
                ✕
              </button>
            </div>
            {children}
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
```

---

The example above shows the animated lifecycle; the focus trap is not
improvised. A flow modal uses the `useDialogFocus` primitive (first focus on
open, `Tab` trapped, `Escape` closes, focus restored to the trigger) and is
wrapped in `<MotionConfig reducedMotion="user">`. The title and description are
linked with `aria-labelledby`/`aria-describedby` from `{page}_{lang}.json`; the
backdrop closes except on blocking critical actions. A modal missing any of
these pieces is a review finding.

---

## 8. Anti-patterns (reject in code review)

| Anti-pattern | Why it fails and what to do instead |
|---|---|
| **SDK or `fetch` calls inside React Views or ViewModels** | Breaks the MVVM separation, makes ViewModels untestable without network/DOM and exposes HTTP details to the visual layer. Channel every call through the typed `sdk` resources invoked by the ViewModel. |
| **Importing `react`, `d3` or `motion/react` inside `packages/viewmodels`** | Couples presentation logic to the *framework* and breaks reuse across web, mobile and extension. Keep ViewModels in pure TypeScript. |
| **A single giant `translations.json` file instead of `{page}_{lang}.json`** | Increases the initial download size, mixes keys from `landings`, `auth`, `user` and `admin`, and makes per-page coverage auditing harder. Use `{page}_{lang}.json` in `landings` and in every module. |
| **Hardcoded colors and isotype in business components** | Prevents adapting the frontend to different projects or themes without touching views. Read semantic colors, the D3 chart palette and the isotype from `packages/brand` and `packages/tokens`. |
| **Direct SVG mutations with D3 without cleanup or `ResizeObserver`** | Leaves orphan nodes, duplicated *event listeners* or fixed charts that do not fit the container. Clean up in the `useEffect` *cleanup* and observe dimensions with `ResizeObserver`. |
| **Pagination not synchronized with the URL and controls not disabled while loading** | Causes inconsistent states on reload or back navigation, or duplicate submissions on fast clicks. Synchronize page/cursor/filters and block in-flight actions. |
| **Modals without `AnimatePresence`, without `role="dialog"` / `Escape` or ignoring `reducedMotion`** | Break keyboard/screen-reader accessibility or ignore the user's motion preferences. Wrap with `<MotionConfig reducedMotion="user">` and comply with ARIA semantics. |
| **Trusting route guards or `can()` as real security** | The `landings`/`auth`/`user`/`admin` guards are UX and navigation; the backend must always validate session, *tenant*, permissions and resource ownership. |

---

## 9. Test strategy and structure in `tests/`

The test strategy covers each domain (`landings`, `auth`, `user`, `admin`) and
the cross-cutting controls (`_platform`) with the following levels:

* **Unit (`unit/`):** ViewModel validation with a *fake* SDK and *mock* ports,
  the `{page}_{lang}.json` loader (including language *fallback* and missing
  keys), the brand identity validator (colors and isotype), pagination logic
  and modal state.
* **Integration (`integration/`):** SDK + interceptors + cache interaction with
  **MSW** (*Mock Service Worker*), full authentication and token renewal flows,
  page/cursor and filter changes, and the modal + command + state update flow.
* **Contract (`contract/`):** Verification of route, permission, error code and
  data schema contracts against `contracts/v1/` and shared *fixtures*.
* **Platform (`tests/_platform/`):**
  * `architecture/`: import rules between `views`, `viewmodels`, `sdk`, `core`
    and `brand`.
  * `i18n/`: integrity of every `{page}_{lang}.json` in `landings`, `auth`,
    `user` and `admin`.
  * `brand/`: presence and validity of colors and isotypes per project.
  * `a11y/`: accessibility audit (`axe-core`), ARIA roles, contrast and
    `prefers-reduced-motion`.
  * `perf/`: performance budgets, image loading, D3 rendering performance and
    Motion transitions.
* **End-to-End (`e2e/`):** Critical journeys in a real browser with
  **Playwright** over `landings` (`{page}_{lang}.json` language switching,
  navigation, animations/charts), `auth` (sign-in, errors, redirection),
  `user` (paginated listing, D3 chart, action modal, empty/error states) and
  `admin` (*tenant*/user management, D3 metrics, *guards* and access control).

### 9.1 Deployment

The build of this application (`npm ci && npm run build` -> `dist/`) is the
entry point of the deployment contract (`PLAYBOOK_DEVOPS_FRONTEND.md`): the
deploy kit adds runtime `config.json`, `version.json`, cache and security
headers, sealing, probes and rollback without rebuilding per environment. Keep
the build environment-agnostic; per-environment values live in `config.json`.
The paired reference implementation is `beautiful-react` (app) ->
`beautiful-devops-frontend` (deploy).

---

## 10. Acceptance checklist (Definition of Done)

- [ ] The structure covers `landings`, `auth`, `user`, `admin` and `tests` with
      a clear separation between `views`, `viewmodels`, `sdk`, `core`, `brand`,
      `tokens` and `ui-web` / `ui-native`.
- [ ] Every page of `landings` and every page of every module has its
      per-page, per-language `{page}_{lang}.json` translation files and dynamic
      loading with a tested *fallback*.
- [ ] The colors (UI and D3 charts) and the isotype come from the project
      brand configuration/tokens, never *hardcoded* in views.
- [ ] Views only consume ViewModels and UI components; ViewModels are
      *framework*-independent and consume the typed SDK and the ports.
- [ ] Images are served optimized with defined dimensions/aspect ratio and safe
      *fallbacks*; complex charts use **D3.js** in a responsive and accessible
      way; listings use consistent pagination; modals use **Motion**
      (`motion/react`) with accessibility and respect for `reducedMotion`.
- [ ] The tests in `tests/` (`unit`, `integration`, `contract`, `e2e` and
      `_platform`) pass without warnings or architecture violations.