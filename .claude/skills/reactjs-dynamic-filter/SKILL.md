---
name: reactjs-dynamic-filter
description: Build dynamic filter system for dashboard pages. Covers all 6 filter types — URL filter, global-all, global-partial, nested/dependent, use-as-filter (widget-to-widget), and exclude-self. Use when adding any filter widget, making a widget emit filters to others, or wiring a new page to the filter store.
---

# Dynamic Filter Skill

Every filter in this project flows through one centralized Zustand store. Read this skill completely before writing any filter-related code.

> Detailed type specs → [references/filter-types.md](references/filter-types.md)
> Rules & anti-patterns → [references/filter-rules.md](references/filter-rules.md)

---

## Visual Conventions (filter appearance) — recommended baseline

These conventions come from a real production migration and are worth defaulting to whenever the
active design system doesn't already dictate the filter UI's shape. Treat them as a strong default,
not an override of an explicit design-system spec.

### 1. Filter surface is a neutral/primary surface, not a secondary/gray one

The strip wrapping filter controls should blend with the page background (primary surface token),
with a border as the only separator — not a visually "boxed" secondary/gray background that makes the
filter bar look like its own card.

```tsx
// ✅ Filter strip — primary surface, bottom border only
<div className="border-b border-(--border-primary) bg-(--bg-primary)">
  <div className="flex items-center gap-2 px-4 py-2.5">{/* filter trigger(s) */}</div>
</div>

// ❌ Avoid — filter strip on a secondary/card surface, competing with the page
<div className="border-b border-(--border-primary) bg-(--bg-secondary)"> … </div>
```

### 2. Option filters: collapsed trigger → dropdown, not a flat always-open list

A filter that picks from a list of options should render as a compact, collapsed trigger (e.g.
"All" / "N selected") that reveals its options in a popover on click. Avoid an always-visible flat
checkbox/radio list sitting open in the panel — it doesn't scale past a handful of options and clutters
the panel.

- Build (or reuse) one shared dropdown-select component for this across the app — do not reinvent a
  bespoke select per page.
- For long option lists (dozens+ of values — place names, usernames, categories), add type-to-search
  inside the popover, ideally auto-enabled past a threshold count rather than hand-rolled per instance.
- If an upstream config explicitly requests an inline radio/checkbox style for a specific filter,
  that's a legitimate override — honor it as an exception, not the default.
- **Selected options should DROP OUT of the list, not stay visible with a checkmark toggle.** This
  matches `react-select`'s default `hideSelectedOptions` for `isMulti` (the ERP's own dropdown):
  once a value is picked it becomes a chip in the trigger and disappears from the option list
  entirely. A shadcn Command/Combobox-style "keep it visible, toggle a checkmark" pattern is a
  common default that reads as a visible fidelity gap next to the ERP reference — filter the
  rendered options by `!selected.includes(value)` rather than rendering a check icon.

### 2b. Date-range filters: collapsed box → nested two-level popover, never open text inputs

A date-range field should not render as two always-editable `Input type="text"` boxes with a
separate row of preset buttons below — that's noticeably "not quite matching" a Fusion-style
reference even when every value works correctly. The reference shape:

- One collapsed, clickable box: a calendar icon in a shaded left square + the formatted range (or
  a placeholder like "Selected Date") — never hand-typed.
- Clicking it opens a **first-level popover**: a single row of SHORT-CODE preset buttons —
  `T | W | M | Q | Y | ADV` — each with a hover tooltip spelling out the full name (Today, This
  Week, This Month, This Quarter, This Year, Advanced). Picking a non-`ADV` preset applies
  immediately and closes the popover.
- Picking `ADV` opens a **second, nested popover**: a left column of relative-date presets (Custom
  Date, Last 24 Hours, Last N days/months) + a right side with a (dual-month, for ranges) calendar,
  a time input per month, and Cancel/Apply Filter buttons.

```tsx
// ✅ collapsed box → first popover (short codes + tooltip) → nested calendar popover on ADV
<Popover open={open} onOpenChange={setOpen}>
  <PopoverTrigger asChild>
    <button><CalendarIcon /> {formattedRangeOrPlaceholder}</button>
  </PopoverTrigger>
  <PopoverContent>
    {presets.map((p) => (
      <Tooltip key={p.code}><TooltipTrigger asChild><button onClick={() => apply(p)}>{p.code}</button></TooltipTrigger>
        <TooltipContent>{p.fullName}</TooltipContent></Tooltip>
    ))}
    {/* ADV button opens a nested Popover here instead of applying directly */}
  </PopoverContent>
</Popover>

// ❌ Avoid — always-editable inputs, no collapsed/staged interaction
<Input value={dateFrom} onChange={...} /> <span>to</span> <Input value={dateTo} onChange={...} />
<div>{presets.map((p) => <button onClick={() => apply(p)}>{p.fullName}</button>)}</div>
```

### 3. Group all filters for a page into ONE panel behind a single trigger

Prefer a single `[ Filter {n} ⌄ ]` trigger that opens one staged panel containing every filterable
field for the page (date range, dimensions, etc.), with a shared Reset / Apply footer — over scattering
each field as its own always-visible control or a row of separate trigger buttons. This keeps the
toolbar compact and gives the user one predictable place to adjust all filtering.

- A store-driven generic filter bar naturally satisfies this if every field is registered with it.
- A page with a hand-built filter (no shared store) should still funnel all its fields into one
  trigger + panel, rather than exposing a second/third trigger alongside it — if a new field doesn't
  fit, add it to the panel instead of adding another toolbar control.
- **Don't hand-roll this from scratch if a reusable implementation already exists in the
  project.** Check for a domain-agnostic module first — in this project it's
  `src/modules/filter-system/`, with `FilterPillBar`/`FilterPill`/`FilterPillPanel` for
  trigger+panel chrome, `useTimeframeControl`+`TimeframeSection` for the date field,
  `FilterField`/`FilterFieldGroup`/`useFilterFieldsState` for declarative per-field descriptors →
  generic renderer covering §5's text/textarea switch plus a `'single-select'` valueKind for a
  field whose export `operator` is `"is"` rather than `"is one of"`, `ActiveFilterChips`, and
  `TopicSelectDialog` for the `topic`/`account` styleType's own trigger (confirmed reusable
  across 2+ domains — it's driven by mock data internally, not tied to one domain's backend).
  Reuse/extend it instead of building a second implementation of the same pattern; only build a
  domain-specific picker if a domain's export genuinely doesn't carry `isTopic`/`isAccount` on
  that field. Full mapping from ERP
  export config to this component set: `erp-dashboard-migrator` skill →
  `references/03-analysis/design-filter.md` § Reusable frontend implementation pattern.
- The trigger's badge count should reflect the number of active field *groups*, not raw filter values.

### 4. Committed filters should show as chips beside the trigger, not just a count badge

A count badge on the trigger tells the user *how many* filters are active but not *what* they are.
Render one chip per committed filter next to the trigger so the current filter state is visible
without opening anything.

```tsx
// ✅ trigger + a chip per applied filter
<button>Filter {n > 0 && <span>{n}</span>} ⌄</button>
{activeFilters.map((f) => (
  <FilterChip key={f.key} title={`${f.label}: ${f.value}`}>
    {f.label}: {f.value}
  </FilterChip>
))}

// ❌ Avoid — only a count badge, no visibility into what's applied
<button>Filter <span>{activeCount}</span> ⌄</button>
```

- Chips must reflect **committed** filter state, never staged/in-progress panel state — they update
  only after Apply, not on every keystroke/click inside the panel.
- **Two legitimate chip philosophies — pick one deliberately, don't mix them:**
  - **App-UX default (this section's baseline):** chips are clickable (reopen the panel or, if you
    add it, remove that one field directly) and a categorical chip with multiple values can spell
    them out (`Platform: facebook, instagram`).
  - **Strict ERP-fidelity migration (Fusion reference):** chips are **read-only info, not
    interactive** — no click handler, no remove ("×") affordance at all; clearing a field happens
    only by reopening the panel (or full Reset). A categorical ("is one of") chip never spells out
    the values — it's always `{field label} {circular count badge}`, even at exactly 1 selected
    value (don't collapse to `label: value` for a single selection). Give each chip an icon keyed
    by field kind (clock for dates, a text-glyph icon for free-text/keyword fields) instead of
    relying on label text alone. A field the ERP treats as its own picker (e.g. a Topic/Account
    selector) gets its own trigger, never a duplicate entry in the generic chip row. Full contract
    + real screenshots: `erp-dashboard-migrator` skill → `references/03-analysis/design-filter.md`
    § Active-filter chips.
  - Whichever philosophy you pick, apply it consistently across every chip on the page — don't mix
    removable and read-only chips in the same bar.
- **The badge count is not always `chips.length`.** If a hidden field carries a permanent/default
  value with no UI control at all (a pinned tenant filter, an always-on exclude list), and the
  source system's own "how many filters are active" semantics count it too, the trigger badge can
  legitimately read higher than the number of chips actually rendered — verify what the count is
  *supposed* to mean (visible fields only, vs. every filter with a real value) before assuming a
  mismatch is a bug.

### 5. A text field's `style` is a two-way switch — check it per field, not once for the page

If an upstream filter config carries a `style` hint on a free-text field, it's picking between
**two editors**, not just occasionally flagging a special case: `style: "text-input"` (default) →
single-line `<Input>`; `style: "text-area"` + `rows: N` → an actual multi-line `<Textarea
rows={N}>`. A page can legitimately mix both — e.g. single-line category fields alongside a
multi-line free-text Query field — so read `style`/`rows` per field, don't assume one style covers
every text filter on the page.

---

## Stack

| Layer | Library / File |
|-------|---------------|
| State | Zustand — `src/modules/dynamic-filter/store/filter.store.ts` |
| Types | `src/modules/dynamic-filter/types/filter.types.ts` |
| Hooks | `useResolvedFilterParams`, `useFilterEmitter`, `useUrlFilters` |
| HOC | `withFilterSupport` — `src/modules/dynamic-filter/hoc/withFilterSupport.tsx` |
| Components | `src/modules/dynamic-filter/components/` — 18 filter components |
| Config | `{page}/config/{page}.filter-map.ts` per page |

---

## Module Structure

```
src/modules/dynamic-filter/
├── types/
│   ├── filter.types.ts         ← FilterState, FilterEvent, WidgetFilterConfig, WidgetFilterMap
│   └── index.ts
├── store/
│   └── filter.store.ts         ← Zustand: dispatch, resolve, clearFilterKey, reset, setFilterMap
├── hooks/
│   ├── use-url-filters.ts      ← sync URL → store on page load
│   ├── use-resolved-filters.ts ← useResolvedFilters, useResolvedFilterParams
│   └── use-filter-emitter.ts   ← useFilterEmitter: emit, emitMultiple, clear
├── hoc/
│   └── withFilterSupport.tsx   ← HOC: inject resolvedFilters into any widget
├── utils/
│   ├── filter.merge.ts         ← mergeFilters() — pure function
│   ├── filter.scope.ts         ← isApplicable() — pure function
│   └── filter.url.ts           ← parseUrlParams(), serializeToUrl()
├── components/
│   ├── Filter.tsx              ← Single select (global/partial)
│   ├── DependentFilter.tsx     ← Select whose options depend on another filter's value
│   ├── TextDebounce.tsx        ← Text input with debounce
│   ├── TagInput.tsx            ← Multi-tag input (Enter/comma)
│   ├── Radio.tsx               ← RadioGroup single select
│   ├── SelectAsync.tsx         ← Select with async fetch
│   ├── TreeSelect.tsx          ← Hierarchical tree select
│   ├── Checkbox.tsx            ← Multi-select via checkboxes
│   ├── MultiSelectStatic.tsx   ← Multi-select popover (static options)
│   ├── MultiSelectAsync.tsx    ← Multi-select popover (async fetch)
│   ├── Toggle.tsx              ← Boolean toggle (Switch)
│   ├── NumberInput.tsx         ← Single number input
│   ├── BetweenNumber.tsx       ← Min–Max number input pair
│   ├── Slider.tsx              ← Single value slider
│   ├── SliderRange.tsx         ← Range slider (min–max)
│   ├── DatePicker.tsx          ← Single date picker
│   ├── DateRange.tsx           ← Date range picker (from–to)
│   ├── RelativeDate.tsx        ← Relative date preset buttons (Today, Last 7 days, etc.)
│   └── index.ts                ← exports all components
└── index.ts                    ← public API: hooks, store, hoc, types
```

---

## 18 Filter Components — Quick Reference

| Component | Props Key | Emitted Value | Type |
|-----------|-----------|--------------|------|
| `Filter` | `filterKey` | `string` | Single select |
| `DependentFilter` | `filterKey`, `dependsOnKey` | `string` | Connected select |
| `TextDebounce` | `filterKey` | `string` | Text debounce |
| `TagInput` | `filterKey` | `string[]` | Multi-tag input |
| `Radio` | `filterKey` | `string` | RadioGroup |
| `SelectAsync` | `filterKey`, `fetchOptions` | `string` | Async select |
| `TreeSelect` | `filterKey`, `nodes` | `string` | Tree select |
| `Checkbox` | `filterKey` | `string[]` | Multi checkbox |
| `MultiSelectStatic` | `filterKey`, `options` | `string[]` | Multi select |
| `MultiSelectAsync` | `filterKey`, `fetchOptions` | `string[]` | Multi async |
| `Toggle` | `filterKey`, `valueOn`, `valueOff` | `boolean\|any` | Switch |
| `NumberInput` | `filterKey` | `number` | Number input |
| `BetweenNumber` | `filterKeyMin`, `filterKeyMax` | `number, number` | Min–Max input |
| `Slider` | `filterKey` | `number` | Single slider |
| `SliderRange` | `filterKeyMin`, `filterKeyMax` | `number, number` | Range slider |
| `DatePicker` | `filterKey` | `string (yyyy-MM-dd)` | Date picker |
| `DateRange` | `filterKeyFrom`, `filterKeyTo` | `string, string` | Date range |
| `RelativeDate` | `filterKeyFrom`, `filterKeyTo` | `string, string` | Preset date |

All components accept `config?: WidgetFilterConfig` prop for scope/targets.

If none of the 18 components fits the UI requirement, a new component may be added — see rules in [references/filter-rules.md](references/filter-rules.md).

---

## 6 Filter Types — Quick Reference

| # | Name | Component | scope | Target |
|---|------|-----------|-------|--------|
| 1 | URL Filter | `useUrlFilters()` | `all` | All widgets |
| 2 | Global → All | `Filter` | `all` | All widgets |
| 3 | Global → Partial | `Filter` | `partial` | Widgets in `targets[]` |
| 4 | Connect to Other Filter | `DependentFilter` + any component | `all`/`partial` | Per config |
| 5 | Use as Filter | `useFilterEmitter` inside widget | `partial` | Widgets in `targets[]` |
| 6 | Use as Filter (exclude self) | `useFilterEmitter` inside widget | `exclude-self` | All minus emitter |

---

## Step 1 — Create filter-map.ts

Every page that uses filters must have a `config/{page}.filter-map.ts`.

```ts
// src/pages/dashboard/config/dashboard.filter-map.ts
import { WidgetFilterMap } from '@/modules/dynamic-filter'

export const dashboardFilterMap: WidgetFilterMap = {

  // Type 2 — Global → All
  'filter-period': {
    scope: 'all',
  },

  // Type 3 — Global → Partial (specific widgets only)
  'filter-category': {
    scope: 'partial',
    targets: ['chart-revenue', 'table-orders'],
  },

  // Type 4 — Connected (options depend on filter-category)
  'filter-product': {
    scope: 'all',
  },

  // Type 5 — Use as Filter (table filters other charts)
  'table-orders': {
    useAsFilter: true,
    scope: 'partial',
    targets: ['chart-revenue', 'chart-trend'],
  },

  // Type 6 — Use as Filter (exclude self)
  'chart-region': {
    useAsFilter: true,
    scope: 'exclude-self',
    targets: ['chart-revenue', 'table-orders', 'chart-trend'],
  },
}
```

---

## Step 2 — Page Setup

```tsx
// src/pages/dashboard/DashboardPage.tsx
import { useEffect } from 'react'
import { useFilterStore, useUrlFilters } from '@/modules/dynamic-filter'
import { dashboardFilterMap } from './config/dashboard.filter-map'

export default function DashboardPage() {
  useUrlFilters()  // Type 1: sync URL params → store

  const setFilterMap = useFilterStore((s) => s.setFilterMap)
  useEffect(() => {
    setFilterMap(dashboardFilterMap)
    return () => setFilterMap({})  // cleanup on unmount
  }, [setFilterMap])

  return (/* ... */)
}
```

---

## Step 3 — Type 2 & 3: Filter (Global / Partial)

```tsx
import { Filter } from '@/modules/dynamic-filter/components'

// Type 2 — scope: "all" → all widgets
<Filter
  id="filter-period"
  filterKey="period"
  options={[
    { label: 'January 2026', value: '2026-01' },
    { label: 'February 2026', value: '2026-02' },
  ]}
  config={dashboardFilterMap['filter-period']}
/>

// Type 3 — scope: "partial" → targets only
<Filter
  id="filter-category"
  filterKey="category"
  options={[
    { label: 'All', value: 'all' },
    { label: 'Electronics', value: 'electronics' },
    { label: 'Fashion', value: 'fashion' },
  ]}
  config={dashboardFilterMap['filter-category']}
/>
```

---

## Step 4 — Type 4: Connect to Other Filter (dependsOnKey)

One filter is "connected" to another — its value depends on and auto-resets when the referenced filter changes. This works with **any filter component**, not just `DependentFilter`.

**Example — 3-level chain (Province → District → Sub-district):**

```tsx
import { Filter, DependentFilter } from '@/modules/dynamic-filter/components'

// Provider — does not depend on anything
<Filter
  id="filter-province"
  filterKey="province"
  options={PROVINCE_OPTIONS}
  config={dashboardFilterMap['filter-province']}
/>

// Consumer of province, provider for sub-district
<DependentFilter
  id="filter-district"
  filterKey="district"
  dependsOnKey="province"           // connected to filter-province
  options={DISTRICT_OPTIONS}        // each option has dependsOnValue
  config={dashboardFilterMap['filter-district']}
/>

// Consumer of district
<DependentFilter
  id="filter-subdistrict"
  filterKey="subdistrict"
  dependsOnKey="district"           // connected to filter-district
  options={SUBDISTRICT_OPTIONS}
  config={dashboardFilterMap['filter-subdistrict']}
/>
```

**Auto-reset cascade:** Province changes → District resets → Sub-district resets automatically.

> Chains longer than 2 levels are allowed when there is a clear data hierarchy.
> For non-`DependentFilter` components, read the parent value from the store and pass it into `fetchOptions`.

---

## Step 5 — Type 5 & 6: Use as Filter (inside a widget)

Non-filter widgets (charts, tables, maps) that emit filters when the user interacts with them.

```tsx
import { useFilterStore, useFilterEmitter } from '@/modules/dynamic-filter'
import { dashboardFilterMap } from './config/dashboard.filter-map'

function TableOrdersWidget() {
  const activeOrderId = useFilterStore((s) =>
    s.globalFilters.find((f) => f.key === 'orderId')?.value as string | undefined
  )
  const clearFilterKey = useFilterStore((s) => s.clearFilterKey)

  const { emit } = useFilterEmitter({
    emitterId: 'table-orders',
    scope: dashboardFilterMap['table-orders'].scope,
    targets: dashboardFilterMap['table-orders'].targets,
  })

  function handleRowClick(orderId: string) {
    if (activeOrderId === orderId) clearFilterKey('orderId')
    else emit('orderId', orderId)
  }

  return (
    <div>
      {MOCK_ORDERS.map((order) => (
        <button
          key={order.id}
          onClick={() => handleRowClick(order.id)}
          className={activeOrderId === order.id ? 'bg-blue-50' : ''}
        >
          {order.id} — {order.customer}
        </button>
      ))}
    </div>
  )
}
```

---

## Step 6 — Filter Receiver Widget

```tsx
import { useResolvedFilterParams } from '@/modules/dynamic-filter'

function ChartRevenueWidget() {
  const filters = useResolvedFilterParams('chart-revenue')
  // filters = { period: "2026-01", category: "electronics", orderId: "ORD-001" }

  // useQuery({ queryKey: ['revenue', filters], queryFn: () => fetchRevenue(filters) })

  return <div>chart with {JSON.stringify(filters)}</div>
}
```

**With HOC (optional):**

```tsx
import { withFilterSupport, WithFilterSupportProps } from '@/modules/dynamic-filter'

interface ChartProps extends WithFilterSupportProps {
  title: string
}

function ChartRevenue({ title, resolvedFilters }: ChartProps) {
  return <div>{title} — {JSON.stringify(resolvedFilters)}</div>
}

export const FilteredChartRevenue = withFilterSupport(ChartRevenue)

// Usage:
<FilteredChartRevenue widgetId="chart-revenue" title="Revenue" />
```

---

## Full Scenario Matrix

| Scenario | Emitter | Store | Receiver | Clear by |
|----------|---------|-------|----------|----------|
| URL load | `useUrlFilters()` | `urlFilters` | All widgets | Navigate away |
| Select Period | `Filter` scope `all` | `globalFilters` | All widgets | Select new value |
| Select Category | `Filter` scope `partial` | `globalFilters` | chart-revenue, table-orders | Select new value |
| Select Product | `DependentFilter` scope `all` | `globalFilters` | All widgets | Category changes → auto |
| Click Orders row | `useFilterEmitter` scope `partial` | `globalFilters` | chart-revenue, chart-trend | Click row again |
| Click Map region | `useFilterEmitter` scope `exclude-self` | `globalFilters` | All except map | Click region again |

---

## Hooks API Summary

```ts
// Consume filters in receiver widgets
useResolvedFilters(widgetId)        // → FilterState[]
useResolvedFilterParams(widgetId)   // → Record<string, unknown>

// Emit filters from a widget
useFilterEmitter({ emitterId, scope, targets })
  → { emit(key, value), emitMultiple(values), clear() }

// Sync URL → store (call at page level only)
useUrlFilters()

// Direct store actions
useFilterStore((s) => s.clearFilterKey(key))  // remove 1 key from all sources
useFilterStore((s) => s.reset(widgetId?))     // reset all or per widget
useFilterStore((s) => s.resolve(widgetId))    // same as useResolvedFilters
```

---

## Quick Rules

| Rule | Value |
|------|-------|
| Filter state | Zustand store — never `useState` |
| Read parent value | Directly from `globalFilters.find(key)` — never via `resolve()` |
| filter-map path | `src/pages/{page}/config/{page}.filter-map.ts` |
| filter-map register | Required in page component, cleanup on unmount |
| `scope: "partial"` | Must include `targets[]` |
| Toggle/deselect | Use `clearFilterKey(key)` — never dispatch empty |
| Active state (use-as-filter) | Read from store, not local state |
| URL filter | `useUrlFilters()` at page level only |
| Receiver widget | Always use `useResolvedFilterParams(widgetId)` |

> Full type specs: [references/filter-types.md](references/filter-types.md)
> Rules & checklist: [references/filter-rules.md](references/filter-rules.md)
