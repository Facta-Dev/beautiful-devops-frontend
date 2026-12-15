---
id: FRONTEND_PART2
version: 1.0.0
status: active
last_reviewed: 2026-12-05
review_cadence_days: 90
owner: client-platform
depends_on: [FRONTEND]
---

# PLAYBOOK_FRONTEND_PART2.md — PLAYBOOK_FRONTEND.md — Frontend architecture playbook (part 2)

> Part 2 of 2. Main entry: [`PLAYBOOK_FRONTEND.md`](PLAYBOOK_FRONTEND.md). Covers: 5. Per-page internationalization (`{page}_{lang}.json`) in `landings` and all modules … 10. Acceptance checklist (Definition of Done).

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