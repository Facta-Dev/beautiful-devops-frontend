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

Contrato arquitectónico completo para construir, validar, internacionalizar,
animar, visualizar datos y operar aplicaciones frontend de grado productivo en
el ecosistema del producto: **React (Web SPA / SSR)**, **React Native (Mobile)**
y **Chrome Extension (MV3)**. Todos los clientes comparten **MVVM + SDK tipado**,
respetan el contrato de rutas en `PLAYBOOK_URLS.md`, mantienen alineación 1:1
con los *vertical slices* de `PLAYBOOK_BACKEND.md`, y garantizan segregación
estricta de dominios (`landings`, `auth`, `user`, `admin`, `tests`).

Las reglas fundamentales que gobiernan este documento son:

1. **View → ViewModel → SDK.** La **View** renderiza estados derivados y despacha
   eventos o intenciones del usuario. El **ViewModel** encapsula el estado de
   presentación, la validación de formulario, la orquestación de casos de uso y
   los comandos (`load`, `save`, `launch`, `paginate`, `openModal`). El **SDK**
   es el único componente autorizado para comunicarse con el backend.
2. **El SDK refleja el contrato de rutas.** La jerarquía
   `sdk.{userType}.{module}.{resource}` corresponde 1:1 con
   `/api/v1/{userType}/{module}/{resource}` y con los tipos generados desde
   OpenAPI.
3. **ViewModels y SDK son agnósticos a la plataforma.** Las **Views** son
   específicas de cada plataforma (`web`, `native`, `extension`). Toda diferencia
   de entorno (almacenamiento seguro, navegación, mensajería, portapapeles,
   notificaciones) entra mediante **puertos** (*ports*).
4. **El segmento `{userType}` es un espacio de experiencia, nunca seguridad.**
   Los permisos y roles en el cliente orientan la interfaz de usuario; la
   autorización efectiva ocurre siempre en el backend.
5. **Un feature o módulo = un *vertical slice*.** El nombre del módulo en el
   frontend, en las rutas, en el SDK, en las traducciones por página y en el
   prefijo de permisos mantiene coherencia canónica.
6. **Internacionalización por página (`{page}_{lang}.json`).** Tanto las
   páginas de `landings` como cada página dentro de cada módulo (`auth`, `user`,
   `admin` y módulos de dominio) organizan y cargan sus traducciones en
   archivos por página e idioma (`{page}_{lang}.json`, por ejemplo
   `home_es.json`, `home_en.json`, `pricing_es.json`, `leads-list_es.json`,
   `users-table_en.json`), evitando monolitos gigantescos de traducción y
   permitiendo carga granular y segura con *fallback* controlado.
7. **Identidad visual dinámica por proyecto (colores e isotipo).** El sistema
   de diseño toma los colores (primarios, secundarios, acentos, superficies,
   semánticos, contraste) y el **isotipo** (*brand isotype* / *brand mark*
   vectorial y variantes *light/dark/monochrome*) desde la configuración y
   *tokens* del proyecto, sin codificar colores o logotipos de marca de forma
   rígida en componentes reutilizables.
8. **D3.js y Motion son obligatorios como capacidades de primera clase.** Las
   visualizaciones de datos interactivas y a medida se construyen con **D3.js**
   (con coordinación limpia de ciclo de vida y *resize* en React), y las
   transiciones, microinteracciones, *layout animations*, gestos y modales se
   implementan con **Motion** (`motion/react`), respetando `prefers-reduced-motion`
   y accesibilidad.

---

## 1. Visión general y arquitectura hexagonal + MVVM

```text
┌───────────────────────────────────── CLIENTE (web | native | extension) ─────────────────────────────────────┐
│                                                                                                                │
│  [View (React 19 / RN / MV3)]  ◄── estado + comandos + i18n ({page}_{lang}.json) + Motion + D3.js ──┐       │
│           │                                                                                            │       │
│           ▼ despacha eventos / acciones                                                                │       │
│  [ViewModel (TS puro, sin React/DOM)] ──► [Ports: Navigator, Notifier, Permissions, Modal, Storage]  │       │
│           │                                                                                            │       │
│           ▼ invoca métodos tipados                                                                     │       │
│  [SDK Compartido (sdk.{scope}.{module}.{resource})] ──► [Ports: TokenStore, Transport, Clock]          │       │
│           │                                                                                            │       │
│           ▼ HTTP / SSE / WebSocket (X-Tenant-Id, X-Correlation-Id, Idempotency-Key, retry)             │       │
└───────────┼────────────────────────────────────────────────────────────────────────────────────────────┘       │
            ▼                                                                                                   │
   [Backend API /api/v1]                                                                                        │
```

### 1.1 Responsabilidades por capa

| Capa | Responsabilidad principal | Qué puede conocer | Qué tiene prohibido conocer |
|---|---|---|---|
| **View** | Renderizar JSX/componentes UI, enlazar ViewModels, cargar diccionarios `{page}_{lang}.json`, renderizar imágenes optimizadas, gráficos D3.js y modales Motion, accesibilidad (`ARIA`, teclado, foco) | Salida tipada del ViewModel, `ui-web` / `ui-native`, `tokens` + identidad de marca (colores e isotipo), utilidades de UI/i18n/Motion/D3 | Instancias del SDK, `fetch`/HTTP directo, tokens de sesión, reglas de negocio, lógica de reintentos o paginación compleja |
| **ViewModel** | Estado de presentación (`UiStatus`), datos mapeados para la vista, paginación, filtros, estado de formularios y errores de campo, apertura/cierre de modales de flujo, comandos (`submit`, `delete`, `refresh`, `export`) | SDK, puertos (`Navigator`, `Notifier`, `Permissions`, `ModalService`, `Clock`), tipos de dominio y contratos | `react`, `react-dom`, `react-native`, `chrome.*`, `motion/react`, `d3`, objetos `HTMLElement`/`Window` |
| **SDK / Model** | Cliente API tipado, DTOs generados desde OpenAPI, interceptores (auth, tenant, correlación, idempotencia, *retry*, mapeo de errores), soporte de paginación y *streams* | Contrato HTTP/JSON, puertos (`TokenStore`, `Transport`, `Clock`), tipos de contrato | React, componentes visuales, navegación, APIs exclusivas de navegador o extensión |
| **Contracts & Core** | Esquemas de rutas, permisos, errores, eventos *realtime*, políticas, *tokens* base, identidad del proyecto (colores e isotipo) e interfaces de puertos | Estándares de lenguaje y esquemas tipados | Implementaciones concretas de red, almacenamiento, vistas o *frameworks* |

### 1.2 Reglas de dependencia (verificadas automáticamente)

| Desde | Puede importar | No puede importar |
|---|---|---|
| `views` | Propios `viewmodels`, `ui-web` / `ui-native`, `tokens` / `brand`, `i18n`, `motion/react`, `d3` (en encapsuladores de visualización) | Implementaciones internas del `sdk` (solo tipos exportados por el ViewModel), otros módulos directamente sin su contrato público |
| `viewmodels` | `sdk`, `core` (puertos y tipos), `contracts` | `react`, `react-dom`, `react-native`, `chrome`, routers, librerías de animación o DOM |
| `sdk` | `core` (puertos y tipos), `contracts` | `react`, `ui-*`, `viewmodels`, APIs globales del navegador o plataforma |
| `core` y `contracts` | Nada externo al dominio de contratos/puertos | `views`, `viewmodels`, `sdk`, librerías de UI o plataforma |

Estas reglas se aplican en CI mediante `dependency-cruiser` y reglas ESLint
`no-restricted-imports` + `no-restricted-globals`. Cualquier infracción bloquea
el *merge*.

---

## 2. Identidad dinámica del proyecto: colores e isotipo

Un frontend empresarial multiproyecto o *white-label* / *multi-brand* no debe
incrustar colores hexadecimales dispersos ni un isotipo estático dentro de los
componentes de negocio. Todo proyecto define su **identidad visual** en un
manifiesto de marca y un conjunto de *tokens* semánticos que alimentan
simultáneamente CSS/Tailwind, temas de UI, gráficos D3.js y el renderizado del
**isotipo**.

### 2.1 Contrato de identidad del proyecto (`brand.config.ts` / `brand-manifest.json`)

Cada proyecto registra:

* **Colores de marca y semánticos:**
  * `brand.primary` y `brand.primaryForeground` (color principal del proyecto y contraste garantizado).
  * `brand.secondary` y `brand.accent` (acentos, llamadas a la acción secundarias, destacados).
  * `surfaces` (`background`, `surface`, `surfaceElevated`, `surfaceSubtle`, `border`).
  * `text` (`primary`, `secondary`, `muted`, `inverse`).
  * `semantic` (`success`, `warning`, `danger`, `info`) y sus variantes de borde/fondo suave.
  * `charts.palette` (secuencia ordenada de colores de alta legibilidad y contraste para series de datos en **D3.js** y gráficos, incluyendo soporte para daltonismo / alto contraste).
* **Isotipo (*Brand Isotype*) y logotipos del proyecto:**
  * `isotype`: componente SVG o *asset* vectorial/raster del isotipo puro (sin *wordmark* si se requiere modo compacto, o con variantes `mark`, `lockup-horizontal`, `lockup-stacked`, `mono-light`, `mono-dark`, `tinted`).
  * Reglas de uso del isotipo: área de resguardo mínima, tamaño mínimo en píxeles, adaptación automática según tema claro/oscuro o color de fondo del proyecto, y `alt` / `aria-label` internacionalizado (`{brand.isotypeAlt}`).

### 2.2 Propagación del color e isotipo a UI, Modales, Paginadores y D3.js

1. **Variables CSS y *Design Tokens*:** Al iniciar la aplicación o cambiar el
   perfil/tema del proyecto, se inyectan las variables (`--color-brand-primary`,
   `--color-brand-secondary`, `--color-surface`, `--color-chart-1` ..
   `--color-chart-8`, etc.) y el contexto de marca (`BrandProvider`).
2. **Isotipo en `landings`, `auth`, `user` y `admin`:** El componente
   `<BrandIsotype variant="mark" size="md" />` lee el isotipo configurado del
   proyecto activo y ajusta automáticamente su contraste sobre fondos claros,
   oscuros o con color primario del proyecto.
3. **Gráficos con D3.js:** Los componentes D3 consumen la paleta del proyecto
   (`tokens.charts.palette` y variables CSS resueltas) en lugar de colores
   *hardcodeados*, manteniendo coherencia visual entre tarjetas de KPI,
   tablas paginadas, modales de detalle y gráficos analíticos.

---

## 3. Estructura completa de directorios

La estructura contempla explícitamente los cinco pilares solicitados —**`landings`**,
**`auth`**, **`user`**, **`admin`** y **`tests`**—, la **internacionalización por
página (`{page}_{lang}.json`)** tanto en `landings` como en cada módulo de
`auth`, `user`, `admin` y módulos de dominio, además de paquetes compartidos de
`sdk`, `viewmodels`, `tokens`, `brand`, `ui-web`, `ui-native`, componentes de
imágenes, gráficos D3.js, paginadores, modales y animaciones con Motion.

```text
.
├── apps/
│   ├── web/                                        # Aplicación Web principal (React 19 + Vite / TanStack Router)
│   │   ├── public/
│   │   │   ├── favicon.svg
│   │   │   ├── robots.txt
│   │   │   └── assets/
│   │   │       ├── brand/                          # Isotipos y logos del proyecto (svg, png, webp, avif)
│   │   │       ├── landings/                       # Imágenes hero, ilustraciones, mockups y pruebas sociales
│   │   │       └── placeholders/                   # Placeholders y estados vacíos
│   │   ├── src/
│   │   │   ├── main.tsx                            # Arranque de la app, carga de marca, i18n, MotionConfig y router
│   │   │   ├── app/
│   │   │   │   ├── App.tsx                         # Composición raíz y proveedores globales
│   │   │   │   ├── providers.tsx                   # QueryClient, BrandProvider, I18nProvider, MotionConfig, ModalHost
│   │   │   │   ├── error-boundary.tsx              # Error boundaries por ruta y módulo con correlationId
│   │   │   │   └── guards.tsx                      # Guards de experiencia (Auth, UserType, Permission) — UX
│   │   │   ├── routes/
│   │   │   │   ├── router.tsx                      # Árbol de rutas tipado y sincronización con PLAYBOOK_URLS
│   │   │   │   ├── landing.routes.ts               # Rutas públicas de landings (/ , /pricing , /features , etc.)
│   │   │   │   ├── auth.routes.ts                  # Rutas de autenticación (/auth/login , /auth/register , etc.)
│   │   │   │   ├── user.routes.ts                  # Rutas de experiencia usuario (/app/... -> /user/...)
│   │   │   │   └── admin.routes.ts                 # Rutas de administración (/admin/...)
│   │   │   ├── layouts/
│   │   │   │   ├── LandingLayout.tsx               # Header con isotipo + selector idioma/tema, footer, slots Motion
│   │   │   │   ├── AuthLayout.tsx                  # Layout focalizado para flujos de acceso e identidad
│   │   │   │   ├── UserLayout.tsx                  # Shell de usuario: navegación, paginación/filtros, modales, tema
│   │   │   │   └── AdminLayout.tsx                 # Shell administrativo: gobernanza, auditoría, métricas D3, roles
│   │   │   ├── landings/                           # Dominio de páginas de aterrizaje / marketing público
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
│   │   │   │   └── locales/                        # Internacionalización POR PÁGINA: {page}_{lang}.json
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
│   │   │   ├── auth/                               # Dominio de autenticación y recuperación de sesión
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
│   │   │   │   └── locales/                        # Internacionalización POR PÁGINA dentro de auth: {page}_{lang}.json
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
│   │   │   ├── user/                               # Experiencia de usuario final (alineada con /app y /user)
│   │   │   │   ├── pages/
│   │   │   │   │   ├── DashboardHomePage.tsx
│   │   │   │   │   ├── ProfileSettingsPage.tsx
│   │   │   │   │   ├── NotificationsPage.tsx
│   │   │   │   │   └── WorkspaceActivityPage.tsx
│   │   │   │   ├── modules/                        # Módulos de negocio del usuario con i18n POR PÁGINA
│   │   │   │   │   ├── funnels/
│   │   │   │   │   │   ├── pages/
│   │   │   │   │   │   │   ├── LeadsListPage.tsx
│   │   │   │   │   │   │   ├── LeadDetailPage.tsx
│   │   │   │   │   │   │   └── FunnelAnalyticsPage.tsx
│   │   │   │   │   │   ├── components/
│   │   │   │   │   │   │   ├── FunnelConversionD3Chart.tsx
│   │   │   │   │   │   │   ├── LeadStageModal.tsx
│   │   │   │   │   │   │   └── LeadsPaginationBar.tsx
│   │   │   │   │   │   └── locales/                # {page}_{lang}.json por página del módulo funnels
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
│   │   │   │   │   │   └── locales/                # {page}_{lang}.json por página del módulo projects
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
│   │   │   │   │       └── locales/                # {page}_{lang}.json por página del módulo campaigns
│   │   │   │   │           ├── campaigns-list_es.json
│   │   │   │   │           ├── campaigns-list_en.json
│   │   │   │   │           ├── campaign-detail_es.json
│   │   │   │   │           └── campaign-detail_en.json
│   │   │   │   └── locales/                        # {page}_{lang}.json de páginas base de user
│   │   │   │       ├── dashboard-home_es.json
│   │   │   │       ├── dashboard-home_en.json
│   │   │   │       ├── profile-settings_es.json
│   │   │   │       ├── profile-settings_en.json
│   │   │   │       ├── notifications_es.json
│   │   │   │       ├── notifications_en.json
│   │   │   │       ├── workspace-activity_es.json
│   │   │   │       └── workspace-activity_en.json
│   │   │   ├── admin/                              # Consola y módulos de administración con i18n POR PÁGINA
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
│   │   │   │   │   │   └── locales/                # {page}_{lang}.json por página del módulo tenants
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
│   │   │   │   │       └── locales/                # {page}_{lang}.json por página del módulo usage-billing
│   │   │   │   │           ├── usage-metrics_es.json
│   │   │   │   │           ├── usage-metrics_en.json
│   │   │   │   │           ├── billing-invoices_es.json
│   │   │   │   │           └── billing-invoices_en.json
│   │   │   │   └── locales/                        # {page}_{lang}.json de páginas base de admin
│   │   │   │       ├── admin-overview_es.json
│   │   │   │       ├── admin-overview_en.json
│   │   │   │       ├── audit-logs_es.json
│   │   │   │       ├── audit-logs_en.json
│   │   │   │       ├── system-policies_es.json
│   │   │   │       └── system-policies_en.json
│   │   │   ├── i18n/                               # Cargador dinámico por página {page}_{lang}.json y caché
│   │   │   │   ├── i18n.config.ts
│   │   │   │   ├── page-loader.ts                  # Resuelve y carga {page}_{lang}.json con fallback y validación
│   │   │   │   └── usePageTranslation.ts             # Hook reactivo por { scope, page, lang }
│   │   │   └── hooks/                              # Hooks de adaptación React para ViewModels y UI
│   │   │       ├── useViewModel.ts
│   │   │       ├── useModalController.ts
│   │   │       └── usePaginationState.ts
│   │   └── tests/                                  # Tests locales de la app web (unitarios de UI, rutas, locales)
│   ├── mobile/                                     # Cliente React Native compartiendo ViewModels, SDK y tokens
│   │   └── src/
│   │       ├── landings/
│   │       ├── auth/
│   │       ├── user/
│   │       └── admin/
│   └── extension/                                  # Extensión Chrome MV3 compartiendo ViewModels y SDK vía SW
│       └── src/
│           ├── background/
│           ├── popup/
│           ├── sidepanel/
│           └── content/
├── packages/
│   ├── sdk/                                        # SDK tipado agnóstico a plataforma (sdk.{scope}.{module}.{resource})
│   │   └── src/
│   │       ├── transport/
│   │       ├── resources/
│   │       ├── session/
│   │       └── types/
│   ├── core/                                       # Puertos, errores tipados, permisos, rutas y utilidades puras TS
│   │   └── src/
│   │       ├── ports/
│   │       ├── routing/
│   │       ├── pagination/
│   │       └── errors/
│   ├── viewmodels/                                 # ViewModels agnósticos a React/DOM (sin JSX ni librerías UI)
│   │   ├── landings/
│   │   ├── auth/
│   │   ├── user/
│   │   ├── funnels/
│   │   ├── projects/
│   │   ├── campaigns/
│   │   ├── tenants/
│   │   └── usage-billing/
│   ├── brand/                                      # Identidad dinámica por proyecto: colores, isotipo y temas
│   │   └── src/
│   │       ├── brand-schema.ts
│   │       ├── brand-registry.ts                   # Selección/carga de identidad según proyecto/entorno
│   │       ├── isotype-registry.tsx                # Registro y renderizador tipado del isotipo del proyecto
│   │       └── css-variables.ts
│   ├── tokens/                                     # Design tokens (colores semánticos, tipografía, espaciado, radios, z-index)
│   │   └── src/
│   ├── ui-web/                                     # Sistema de componentes web: imágenes, D3, paginadores, modales, Motion
│   │   └── src/
│   │       ├── primitives/                         # Base UI / Radix / shadcn wrappers accesibles
│   │       ├── image/                              # SmartImage, PictureAsset, Isotype, Avatar, fallback y lazy loading
│   │       ├── charts/                             # D3CanvasChart, D3SvgChart, ejes, escalas, tooltips, resize observer
│   │       ├── pagination/                         # PaginationBar, CursorPager, PageSizeSelector, estado en URL
│   │       ├── modal/                              # AnimatedModal, ConfirmDialog, DrawerModal, focus trap + Motion
│   │       └── motion/                             # MotionPrimitives, PageTransition, StaggerList, ReducedMotionGuard
│   └── ui-native/                                  # Componentes nativos equivalentes para React Native
└── tests/                                          # Suite de pruebas centralizada multi-nivel y por dominio
    ├── _platform/                                  # Arquitectura, contratos, seguridad, accesibilidad y rendimiento
    │   ├── architecture/
    │   ├── contracts/
    │   ├── i18n/
    │   ├── brand/
    │   ├── security/
    │   ├── a11y/
    │   └── perf/
    ├── landings/                                   # Tests de páginas de landing, {page}_{lang}.json, imágenes y Motion
    │   ├── unit/
    │   ├── integration/
    │   └── e2e/
    ├── auth/                                       # Tests de login, registro, MFA, SSO, tokens y guards
    │   ├── unit/
    │   ├── integration/
    │   ├── contract/
    │   └── e2e/
    ├── user/                                       # Tests de experiencia usuario, módulos, paginación, modales y D3
    │   ├── unit/
    │   ├── integration/
    │   ├── contract/
    │   └── e2e/
    └── admin/                                      # Tests de administración, tenants, permisos, auditoría y gráficos D3
        ├── unit/
        ├── integration/
        ├── contract/
        └── e2e/
```

---

## 4. Stack tecnológico recomendado por capacidad y módulo

Para mantener una ingeniería moderna, tipada, mantenible y de alto rendimiento,
cada capacidad del frontend se asocia a librerías especializadas en lugar de
reinventar primitivas críticas o mezclar múltiples soluciones redundantes para la
misma tarea.

| Capacidad / *Slice* | Librería / Estándar Recomendado | Rol en la arquitectura | Alternativa válida bajo ADR |
|---|---|---|---|
| **Framework UI & Estado React** | **React 19** + **TypeScript** (`strict: true`) | *Views*, suscripción a ViewModels (`useSyncExternalStore`), composición declarativa y accesibilidad | — |
| **Animaciones, Gestos y Transiciones** | **Motion** (`motion/react` — antes Framer Motion) | Animaciones declarativas, `AnimatePresence` para modales/rutas, `layout` / *shared layout*, gestos (`whileHover`, `whileTap`, `drag`), *scroll progress* (`useScroll`) y `<MotionConfig reducedMotion="user">` | CSS transitions nativas para micro-transiciones puramente estáticas |
| **Visualización de Datos y Gráficos** | **D3.js** (`d3` + `@types/d3` o módulos granulares `d3-scale`, `d3-shape`, `d3-axis`, `d3-selection`, `d3-zoom`, `d3-brush`, `d3-array`, `d3-hierarchy`) | Gráficos de líneas/áreas, barras, embudos (*funnels*), *heatmaps*, grafos, mapas/proyecciones, ejes, escalas, *zoom/pan*, *brushing* y *tooltips* interactivos | — (Requerido por especificación para gráficos a medida e interactivos) |
| **Enrutamiento Tipado** | **TanStack Router** | Rutas tipadas por segmento, búsqueda/paginación/filtros tipados en URL (`searchParams`), *loaders*, *guards* y *code-splitting* por dominio (`landings`, `auth`, `user`, `admin`) | React Router v7 (modo librería o *framework*) |
| **Caché de Datos y Sincronización** | **TanStack Query** (detrás de un puerto/adaptador de caché invocado por ViewModels/SDK) | Caché de consultas, *stale-while-revalidate*, invalidación jerárquica por clave `[scope, module, resource, ...]`, reintentos y estado *offline* | Adaptador propio de caché sobre el puerto del SDK |
| **Tablas y Paginación** | **TanStack Table** + componente propio `PaginationBar` / `CursorPager` | Ordenamiento, selección múltiple, columnas tipadas y *row models* combinados con paginación por cursor, *keyset* o página/tamaño sincronizada con URL | — |
| **Formularios y Validación** | **Zod** + **TanStack Form** (o *React Hook Form* vía adaptador) | Esquemas de validación compartidos, mensajes de error tipados y sincronización limpia con comandos del ViewModel | — |
| **Primitivas UI Accesibles** | **Base UI** (`@base-ui-components/react`) o **Radix Primitives** + **Tailwind CSS** (tokens en variables CSS) | Diálogos/modales, *popovers*, *dropdowns*, *selects*, *tabs*, *tooltips* con foco gestionado, *escape*, *ARIA* y portales seguros | Componentes propios construidos sobre primitivas accesibles |
| **Internacionalización (`{page}_{lang}.json`)** | **i18next** + cargador dedicado `page-loader.ts` (`{page}_{lang}.json`) | Carga bajo demanda por `{page}_{lang}.json` en `landings`, `auth`, `user`, `admin` y cada módulo; interpolación segura, pluralización y *fallback* de idioma | — |
| **Pruebas Unitarias, Integración y E2E** | **Vitest** + **Testing Library** + **MSW** + **Playwright** | Pruebas unitarias de ViewModels/SDK/cargadores, integración con *mocks* HTTP/SSE/WS, pruebas de accesibilidad (`axe-core`) y pruebas E2E en navegador real | — |

---

## 5. Internacionalización por página (`{page}_{lang}.json`) en `landings` y todos los módulos

El requisito de internacionalización por página establece que **cada página de
`landings`** y **cada página de cada módulo** (en `auth`, `user`, `admin` y
submódulos de dominio) tenga su propio archivo de traducción por página e
idioma siguiendo el patrón:

```text
{page}_{lang}.json
```

Ejemplos concretos:

* En `apps/web/src/landings/locales/`:
  * `home_es.json`, `home_en.json`, `home_pt.json`
  * `pricing_es.json`, `pricing_en.json`, `pricing_pt.json`
  * `features_es.json`, `features_en.json`, `features_pt.json`
* En `apps/web/src/auth/locales/`:
  * `login_es.json`, `login_en.json`, `login_pt.json`
  * `register_es.json`, `register_en.json`, `register_pt.json`
  * `mfa-challenge_es.json`, `mfa-challenge_en.json`, `mfa-challenge_pt.json`
* En `apps/web/src/user/modules/funnels/locales/`:
  * `leads-list_es.json`, `leads-list_en.json`, `leads-list_pt.json`
  * `lead-detail_es.json`, `lead-detail_en.json`, `lead-detail_pt.json`
  * `funnel-analytics_es.json`, `funnel-analytics_en.json`, `funnel-analytics_pt.json`
* En `apps/web/src/admin/modules/tenants/locales/`:
  * `tenants-list_es.json`, `tenants-list_en.json`, `tenants-list_pt.json`
  * `tenant-users_es.json`, `tenant-users_en.json`, `tenant-users_pt.json`

### 5.1 Reglas de diseño y carga de `{page}_{lang}.json`

1. **Cohesión por página:** Cada archivo `{page}_{lang}.json` contiene
   exclusivamente las claves visibles de esa página y sus subcomponentes
   directos (títulos, subtítulos, etiquetas de campos, textos de botones,
   mensajes de validación, encabezados de tabla, etiquetas de gráficos/modales,
   `alt` de imágenes e isotipo).
2. **Claves comunes compartidas acotadas:** Solo los elementos transversales
   del shell o marca (por ejemplo `brand`, `navigation`, `commonActions`,
   `pagination`, `statusLabels`) viven en un espacio común mínimo; el resto
   vive en `{page}_{lang}.json`.
3. **Carga dinámica y caché en memoria:** Al navegar a una página (por ejemplo
   `pricing` en `landings` o `leads-list` en `user/modules/funnels`), el
   cargador solicita `{page}_{lang}.json` para el idioma activo (`lang`),
   respaldándose en el idioma por defecto (`defaultLang`, p. ej. `es` o `en`)
   si el idioma solicitado falta o está incompleto, y cacheando el diccionario
   resuelto por `(namespace, page, lang)`.
4. **Sin textos literales en ViewModels ni en Views:** Los ViewModels emiten
   códigos/claves o estados estructurados; las Views resuelven el texto mediante
   el *hook* de página `usePageTranslation({ domain, module, page })`.
5. **Validación en CI:** Un *test* de plataforma (`tests/_platform/i18n/`)
   verifica que todas las páginas declaradas en las rutas tengan sus archivos
   `{page}_{lang}.json` para los idiomas soportados, que sean JSON válido, que
   no haya claves huérfanas o rotas y que la interpolación no falle.

### 5.2 Ejemplo de `{page}_{lang}.json`

`apps/web/src/landings/locales/pricing_es.json`:

```json
{
  "pageTitle": "Planes y precios transparentes",
  "pageSubtitle": "Escala tu operación sin sorpresas ni bloqueos ocultos.",
  "brandIsotypeAlt": "Isotipo del proyecto",
  "heroImageAlt": "Panel interactivo de métricas y embudos en tiempo real",
  "billingCycle": {
    "monthly": "Mensual",
    "annual": "Anual (ahorra hasta un 20%)",
    "badgeSave": "Ahorro anual"
  },
  "tiers": {
    "starter": {
      "name": "Starter",
      "cta": "Comenzar gratis",
      "description": "Ideal para equipos que inician su operación."
    },
    "growth": {
      "name": "Growth",
      "cta": "Probar Growth",
      "description": "Analítica avanzada con D3, automatización y colaboración."
    },
    "enterprise": {
      "name": "Enterprise",
      "cta": "Hablar con ventas",
      "description": "Gobernanza multi-tenant, auditoría, SSO y SLA dedicado."
    }
  },
  "chart": {
    "title": "Proyección de costo por volumen de eventos",
    "xAxisLabel": "Eventos mensuales (miles)",
    "yAxisLabel": "Costo estimado (USD)"
  }
}
```

---

## 6. Imágenes, D3.js, paginación, modales y motion en React

### 6.1 Gestión de imágenes e isotipo

* **Optimización y formatos modernos:** Servir imágenes en formatos modernos
  (`AVIF` / `WebP` con *fallback* `PNG`/`JPG` o SVG vectorial para isotipos e
  íconos) mediante `<picture>` y atributos `width`, `height`, `srcSet`, `sizes`,
  `loading="lazy"` (para imágenes fuera del *above-the-fold*) y `decoding="async"`.
* **Evitar *Cumulative Layout Shift* (CLS):** Toda imagen o isotipo debe
  reservar su relación de aspecto o dimensiones explícitas antes de cargar.
* **Estados de carga y error:** Si una imagen remota o de *asset* falla, el
  componente `SmartImage` muestra un *fallback* limpio con el color/isotipo del
  proyecto y atributo `alt` descriptivo, evitando íconos rotos del navegador.

### 6.2 Gráficos y visualizaciones interactivas con D3.js

**D3.js** se utiliza para visualizaciones de datos interactivas, analíticas y
personalizadas (series temporales, embudos de conversión, distribución por
etapas, mapas/jerarquías, gráficos comparativos en `user` y `admin`, y
visualizaciones demostrativas en `landings`).

Reglas estrictas para integrar **D3.js** con **React 19**:

1. **Separación de responsabilidades (DOM / SVG vs. Estado React):**
   * Los datos, filtros, rangos y selecciones viven en el **ViewModel** y en
     las props de la vista.
   * El componente D3 encapsula el contenedor `<svg>` o `<canvas>`, calcula
     escalas (`d3.scaleLinear`, `d3.scaleBand`, `d3.scaleTime`, `d3.scaleOrdinal`),
     generadores de formas (`d3.line`, `d3.area`, `d3.arc`), ejes (`d3.axisBottom`,
     `d3.axisLeft`), transiciones, *zoom/brush* e interacción de *hover/click*.
2. **Actualización limpia y limpieza de recursos:**
   * Usar `useRef` sobre el contenedor SVG/canvas y `useEffect` / `useLayoutEffect`
     con limpieza (`cleanup`) al desmontar o cambiar de contenedor, además de
     `ResizeObserver` para adaptabilidad responsiva sin desbordamientos.
   * Aplicar colores de la identidad del proyecto y la paleta de gráficos
     (`brand.charts.palette`).
3. **Accesibilidad en gráficos D3:**
   * Incluir `<title>`, `<desc>` y atributos `role="img"` / `aria-label`
     internacionalizados desde `{page}_{lang}.json`, más una tabla de datos o
     resumen textual accesible para lectores de pantalla cuando el gráfico sea
     clave para la toma de decisiones.

### 6.3 Paginación consistente en listas y tablas

Todas las listas de gran volumen (`leads`, `projects`, `campaigns`, `tenants`,
`users`, `audit-logs`, `billing-invoices`) deben usar un modelo de paginación
explícito soportado por el SDK y el ViewModel:

* **Soporte de estrategias:**
  * **Cursor / *Keyset pagination*** (`cursor`, `nextCursor`, `prevCursor`,
    `hasMore`, `limit`) para flujos en tiempo real o conjuntos grandes y
    mutables.
  * **Offset / Page pagination** (`page`, `pageSize`, `totalItems`, `totalPages`)
    cuando la API y la vista requieran salto directo a página y selector de
    tamaño (`10`, `25`, `50`, `100`).
* **Sincronización con la URL (`searchParams`):** El estado de página/cursor,
  `pageSize`, ordenamiento (`sortBy`, `sortDir`) y filtros se refleja en los
  parámetros de consulta de la URL para que el enlace sea compartible,
  recargable y compatible con el botón atrás/adelante del navegador.
* **Componente `PaginationBar`:** Muestra rango visible (`mostrando X–Y de Z` o
  `página N`), controles anterior/siguiente, selector de tamaño de página y
  deshabilitación automática durante `isLoading` o `isFetching`, evitando doble
  clic accidental.

### 6.4 Modales accesibles y animados con Motion

Los modales (confirmaciones destructivas, edición de etapa de *lead*, asignación
de roles en `admin`, inspección de facturas, filtros avanzados o vistas previas)
combinan **accesibilidad de primitivas UI** (`Base UI` / `Radix` Dialog) con
**Motion** (`motion/react`):

* **Ciclo de vida animado (`AnimatePresence`):** Montaje y desmontaje suave con
  transiciones de opacidad y escala/desplazamiento (`initial`, `animate`, `exit`),
  respetando `<MotionConfig reducedMotion="user">`.
* **Accesibilidad obligatoria:** Atrapar el foco dentro del modal abierto,
  devolver el foco al elemento disparador al cerrar, cerrar con `Escape` y
  *backdrop* (cuando no sea una acción crítica bloqueante), y vincular `aria-labelledby`
  y `aria-describedby` desde `{page}_{lang}.json`.
* **Control desde ViewModel / `ModalService`:** El ViewModel decide cuándo se
  abre un modal de flujo (por ejemplo `openStageModal(leadId)` o
  `confirmDelete(userId)`), recibe el resultado tipado y ejecuta el comando
  correspondiente en el SDK.

### 6.5 Motion en todo el frontend (`motion/react`)

**Motion** se utiliza de forma intencional y medida en:

* Transiciones de secciones y *micro-interactions* en `landings` (entrada de
  *hero*, *scroll progress* vinculada con `useScroll`, tarjetas interactivas con
  `whileHover` / `whileTap`).
* Modales, *drawers*, *toasts* y *tabs* (`AnimatePresence` y animaciones de
  *layout* compartidas).
* Transiciones suaves de estado en `user` y `admin` sin retrasar la
  interactividad ni bloquear el hilo principal.
* **Regla de oro de rendimiento y accesibilidad:** Animar preferentemente
  propiedades aceleradas por GPU (`transform`: `x`, `y`, `scale`, `rotate` y
  `opacity`), evitar animar propiedades de *layout* pesadas en listas grandes
  con cientos de nodos, y honrar siempre `prefers-reduced-motion`.

---

## 7. Patrones de diseño en el frontend (MVVM + SDK)

### 7.1 Patrón ViewModel agnóstico con suscripción reactiva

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

### 7.2 Patrón SDK tipado por dominio (`sdk.{userType}.{module}.{resource}`)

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

### 7.3 Patrón componente gráfico D3.js encapsulado y responsivo

```tsx
// apps/web/src/user/modules/funnels/components/FunnelConversionD3Chart.tsx
import { useEffect, useRef } from 'react';
import * as d3 from 'd3';

export interface FunnelStageDatum {
  stage: string;
  count: number;
}

interface FunnelConversionD3ChartProps {
  data: FunnelStageDatum[];
  colors: string[];
  ariaLabel: string;
  height?: number;
}

export function FunnelConversionD3Chart({
  data,
  colors,
  ariaLabel,
  height = 280,
}: FunnelConversionD3ChartProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const svgRef = useRef<SVGSVGElement | null>(null);

  useEffect(() => {
    const container = containerRef.current;
    const svgEl = svgRef.current;
    if (!container || !svgEl) return;

    const renderChart = () => {
      const width = Math.max(container.clientWidth, 320);
      const margin = { top: 16, right: 20, bottom: 36, left: 48 };
      const innerWidth = Math.max(width - margin.left - margin.right, 100);
      const innerHeight = Math.max(height - margin.top - margin.bottom, 80);

      const svg = d3.select(svgEl);
      svg.selectAll('*').remove();
      svg.attr('viewBox', `0 0 ${width} ${height}`).attr('width', '100%').attr('height', height);

      const g = svg.append('g').attr('transform', `translate(${margin.left},${margin.top})`);

      const xScale = d3
        .scaleBand<string>()
        .domain(data.map((d) => d.stage))
        .range([0, innerWidth])
        .padding(0.24);

      const maxVal = d3.max(data, (d) => d.count) ?? 0;
      const yScale = d3
        .scaleLinear()
        .domain([0, maxVal === 0 ? 1 : maxVal * 1.1])
        .nice()
        .range([innerHeight, 0]);

      const colorScale = d3
        .scaleOrdinal<string>()
        .domain(data.map((d) => d.stage))
        .range(colors.length > 0 ? colors : ['#2563eb', '#0ea5e9', '#10b981', '#f59e0b']);

      g.append('g')
        .attr('transform', `translate(0,${innerHeight})`)
        .call(d3.axisBottom(xScale));

      g.append('g').call(d3.axisLeft(yScale).ticks(5));

      g.selectAll('rect.funnel-bar')
        .data(data, (d) => (d as FunnelStageDatum).stage)
        .join('rect')
        .attr('class', 'funnel-bar')
        .attr('x', (d) => xScale(d.stage) ?? 0)
        .attr('y', innerHeight)
        .attr('width', xScale.bandwidth())
        .attr('height', 0)
        .attr('rx', 6)
        .attr('fill', (d) => colorScale(d.stage))
        .transition()
        .duration(350)
        .attr('y', (d) => yScale(d.count))
        .attr('height', (d) => Math.max(0, innerHeight - yScale(d.count)));
    };

    renderChart();

    const observer = new ResizeObserver(() => {
      renderChart();
    });
    observer.observe(container);

    return () => {
      observer.disconnect();
      d3.select(svgEl).selectAll('*').remove();
    };
  }, [data, colors, height]);

  return (
    <div ref={containerRef} className="w-full">
      <svg ref={svgRef} role="img" aria-label={ariaLabel} className="block w-full overflow-visible" />
    </div>
  );
}
```

### 7.4 Patrón modal animado con Motion y accesibilidad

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
                aria-label="Cerrar"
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

## 8. Anti-patrones (rechazar en revisión de código)

| Anti-patrón | Por qué falla y qué hacer en su lugar |
|---|---|
| **Llamadas al SDK o `fetch` dentro de Views o ViewModels de React** | Rompe la separación MVVM, impide probar ViewModels sin red/DOM y expone detalles HTTP a la capa visual. Canalizar toda llamada a través de los recursos tipados del `sdk` invocados por el ViewModel. |
| **Importar `react`, `d3` o `motion/react` dentro de `packages/viewmodels`** | Acopla la lógica de presentación al *framework* y rompe la reutilización entre web, móvil y extensión. Mantener los ViewModels en TypeScript puro. |
| **Un único archivo gigante `translations.json` en lugar de `{page}_{lang}.json`** | Aumenta el tamaño inicial descargado, mezcla claves de `landings`, `auth`, `user` y `admin`, y dificulta la auditoría de cobertura por página. Usar `{page}_{lang}.json` en `landings` y en cada módulo. |
| **Colores e isotipo *hardcodeados* en componentes de negocio** | Impide adaptar el frontend a distintos proyectos o temas sin tocar vistas. Leer colores semánticos, paleta de gráficos D3 y el isotipo desde `packages/brand` y `packages/tokens`. |
| **Mutaciones directas de SVG con D3 sin limpieza ni `ResizeObserver`** | Deja nodos huérfanos, *event listeners* duplicados o gráficos fijos que no se adaptan al contenedor. Limpiar en `useEffect` *cleanup* y observar dimensiones con `ResizeObserver`. |
| **Paginación sin sincronizar con URL ni deshabilitar controles durante carga** | Provoca estados inconsistentes al recargar o navegar hacia atrás, o envíos duplicados al hacer clics rápidos. Sincronizar página/cursor/filtros y bloquear acciones en curso. |
| **Modales sin `AnimatePresence`, sin `role="dialog"` / `Escape` o sin respetar `reducedMotion`** | Dañan la accesibilidad por teclado/lector de pantalla o ignoran las preferencias de movimiento del usuario. Envolver con `<MotionConfig reducedMotion="user">` y cumplir semántica ARIA. |
| **Confiar en guards de ruta o en `can()` como seguridad real** | Los guards de `landings`/`auth`/`user`/`admin` son UX y navegación; el backend siempre debe validar sesión, *tenant*, permisos y propiedad del recurso. |

---

## 9. Estrategia de pruebas y estructura en `tests/`

La estrategia de pruebas cubre cada dominio (`landings`, `auth`, `user`, `admin`)
y los controles transversales (`_platform`) con los siguientes niveles:

* **Unitarias (`unit/`):** Validación de ViewModels con SDK *fake* y puertos *mock*,
  cargador `{page}_{lang}.json` (incluyendo *fallback* de idioma y claves
  faltantes), validador de identidad de marca (colores e isotipo), lógica de
  paginación y estado de modales.
* **Integración (`integration/`):** Interacción de SDK + interceptores + caché
  con **MSW** (*Mock Service Worker*), flujos completos de autenticación y
  renovación de token, cambio de página/cursor y filtros, y flujo de modal +
  comando + actualización de estado.
* **Contrato (`contract/`):** Verificación de contratos de rutas, permisos,
  códigos de error y esquemas de datos frente a `contracts/v1/` y *fixtures*
  compartidos.
* **Plataforma (`tests/_platform/`):**
  * `architecture/`: reglas de importación entre `views`, `viewmodels`, `sdk`,
    `core` y `brand`.
  * `i18n/`: integridad de todos los `{page}_{lang}.json` en `landings`,
    `auth`, `user` y `admin`.
  * `brand/`: presencia y validez de colores e isotipos por proyecto.
  * `a11y/`: auditoría de accesibilidad (`axe-core`), roles ARIA, contraste y
    `prefers-reduced-motion`.
  * `perf/`: presupuestos de rendimiento, carga de imágenes, rendimiento de
    renderizado D3 y transiciones con Motion.
* **End-to-End (`e2e/`):** Recorridos críticos en navegador con **Playwright**
  sobre `landings` (cambio de idioma `{page}_{lang}.json`, navegación,
  animaciones/gráficos), `auth` (inicio de sesión, errores, redirección),
  `user` (listado paginado, gráfico D3, modal de acción, estados vacíos/error)
  y `admin` (gestión de *tenants*/usuarios, métricas D3, *guards* y control de
  acceso).

---

## 10. Checklist de aceptación (Definition of Done)

- [ ] La estructura contempla `landings`, `auth`, `user`, `admin` y `tests` con
      separación clara entre `views`, `viewmodels`, `sdk`, `core`, `brand`,
      `tokens` y `ui-web` / `ui-native`.
- [ ] Cada página de `landings` y cada página de cada módulo cuenta con sus
      archivos de traducción por página e idioma `{page}_{lang}.json` y carga
      dinámica con *fallback* probado.
- [ ] Los colores (UI y gráficos D3) y el isotipo del proyecto se obtienen de la
      configuración/tokens de marca del proyecto, nunca *hardcodeados* en vistas.
- [ ] Las vistas solo consumen ViewModels y componentes UI; los ViewModels son
      independientes del *framework* y consumen el SDK tipado y los puertos.
- [ ] Las imágenes se sirven optimizadas con dimensiones/aspecto definidos y
      *fallbacks* seguros; los gráficos complejos usan **D3.js** de forma
      responsiva y accesible; los listados usan paginación consistente; los
      modales usan **Motion** (`motion/react`) con accesibilidad y respeto a
      `reducedMotion`.
- [ ] Las pruebas en `tests/` (`unit`, `integration`, `contract`, `e2e` y
      `_platform`) pasan sin advertencias ni violaciones de arquitectura.