# MapPlugin UI Contract — Slots, Overlays, and Styling

> This document is the **single source of truth** for all UI styling, layout, and theming decisions
> inside `src/modules/map-plugin/components/`. Read it before touching any slot or overlay component.

---

## 1. Core Styling Rule — When to Use What

| What | Use | Never |
|---|---|---|
| Static structural layout (flex, overflow, position type, fixed dimensions) | Tailwind classes | `style={{}}` |
| Dynamic/computed values (state-dependent width, props-driven top/left, animated maxHeight) | `style={{}}` inline — **only those properties** | Full `style={{}}` objects |
| Design system colors, borders, backgrounds | Tailwind tokens (`bg-background-primary`, `text-font-secondary`, etc.) | Hardcoded hex, `rgba(...)`, raw CSS colors |
| Dark overlay buttons **floating on the map** (layer toggle, side collapse strip) | `var(--primary-base)` / `rgba(10,20,40,...)` inline — map surface colors | Light theme tokens |

**Pattern: mix className + minimal style**

```tsx
// ✅ CORRECT — structural in className, only dynamic value inline
<div
  className="h-full bg-background-primary border-border-primary rounded-xl flex flex-col overflow-hidden shrink-0 shadow-md"
  style={{ width: open ? panelWidth : 0, transition: 'width 0.28s cubic-bezier(0.4,0,0.2,1)' }}
/>

// ✅ CORRECT — animated height (dynamic) stays inline
<div
  className="overflow-hidden w-full"
  style={{ maxHeight: collapsed ? 0 : 800, transition: 'max-height 0.4s cubic-bezier(0.4, 0, 0.2, 1)' }}
/>

// ❌ WRONG — all styles in style={{}}
<div style={{ overflow: 'hidden', width: '100%', background: 'var(--bg-primary)', border: '1px solid var(--border-primary)' }} />

// ❌ WRONG — hardcoded color
<div style={{ background: '#fff', borderBottom: '1px solid #e6e9f0' }} />
```

---

## 2. Fusion Light Theme — Token Reference

All UI chrome (panels, tabs, headers, buttons, cards) uses **Fusion light theme tokens**, NOT dark navy/glass-morphism.

| Purpose | CSS Var | Tailwind Class |
|---|---|---|
| Panel / card surface | `var(--bg-primary)` → `#ffffff` | `bg-background-primary` |
| Muted / secondary surface | `var(--bg-secondary)` → `#f5f7fa` | `bg-background-secondary` |
| Border | `var(--border-primary)` → `#e6e9f0` | `border-border-primary` |
| Primary text | `var(--font-primary)` → `#050505` | `text-font-primary` |
| Secondary / muted text | `var(--font-secondary)` → `#5b5d63` | `text-font-secondary` |
| Placeholder / dim text | `var(--font-placeholder)` → `#7a7c81` | `text-font-placeholder` |
| Disabled text | `var(--font-disabled)` → `#b0b2b8` | `text-font-disabled` |
| Primary accent | `var(--primary-base)` → `#0d5eba` | `bg-primary-base` / `text-primary-base` |
| Primary light tint | `var(--primary-light)` → `#e7eff8` | `bg-primary-light` |
| Error | `var(--error-base)` → `#d12727` | `text-error-base` |
| Success | `var(--success-base)` → `#167c30` | `text-success-base` |
| Warning | `var(--warning-base)` → `#e89f05` | `text-warning-base` |
| Info | `var(--info-base)` → `#0177ad` | `text-info-base` |

**Exception — overlay buttons on map canvas:**
Toggle buttons that float directly on the map (layer panel button, side panel collapse strip) use:
- `background: var(--primary-base)` with `hover:bg-primary-bold`
- OR `rgba(10,20,40,0.75)` for the map-surface toggle (dark context)

These are **not UI chrome** — they're overlaid on the map background and need sufficient contrast.

---

## 3. Z-Index Stack

All overlays live inside the canvas div (`position: relative`). Z-indices must respect this order:

| Layer | z-index | Tailwind | Component |
|---|---|---|---|
| Layer panel button + panel | 10 | `z-10` | `MapPluginShell` layer toggle |
| Side panel (floating mode) | 20 | `z-20` | `MapSideSlot` |
| Date filter + popup | 30 | `z-30` | `MapFloatingDateFilter` wrapper |
| Tooltip | 100 | `z-100` | `MapTooltip` |

> **Why date filter must be z-30:** The `DatePickerPopup` has `zIndex: 200` **within** the date filter's stacking context. If the date filter container itself has `z-index < 20` (side panel), the entire panel including its children is hidden behind the panel. The container's z-index is the deciding level.

> **Alternate/simpler pattern — portal past the stack instead of out-z-indexing it.** If the date
> picker's *popover* (not the closed trigger) is rendered via `createPortal` straight into
> `document.body` with its own high z-index, it escapes the map's internal stacking context entirely —
> only the closed trigger/pill needs a z-index high enough to sit above the map's other overlays. This
> avoids having to keep a whole z-index ladder in sync as more floating panels are added. Whichever
> approach a given codebase uses, don't mix them on the same control — decide once whether the popover
> lives inside the stacking context (needs a carefully-ordered z-index) or portals out of it (only the
> trigger needs a z-index).

---

## 4. MapPluginShell — Layout Contract

```tsx
// Root shell — fills the hosting page/card 100%
<div className="map-plugin-shell relative w-full h-full flex flex-col overflow-hidden">

  {/* Canvas area — fills remaining height after sticky/bottom slots */}
  <div className="relative flex-1 min-h-0">

    {/* Mapbox container — fills canvas area 100% */}
    <div ref={containerRef} className="w-full h-full" />

    {/* Layer toggle — top-left overlay */}
    <div className="absolute top-2.5 left-2.5 z-10 flex flex-col gap-1.5 items-start">
      <button
        className="w-8 h-8 flex items-center justify-center text-white border-0 rounded-md cursor-pointer text-base shrink-0 shadow-md transition-colors"
        style={{ background: panelOpen ? 'var(--primary-bold)' : 'var(--primary-base)' }}
      />
      {panelOpen && <MapLayerPanel />}
    </div>

    {/* Date filter — top-right, z-30 so popup renders above side panel */}
    <div className="absolute top-2.5 right-2.5 z-30">
      <MapFloatingDateFilter />
    </div>

    {/* Side slot — floating right panel */}
    <MapSideSlot topOffset={62} />  {/* 62 = 10px margin + 44px filter height + 8px gap */}

  </div>  {/* end canvas */}

  {/* Bottom slot — document flow, below canvas */}
  <MapBottomSlot />

  {/* Sticky slot — document flow, always at very bottom */}
  <MapStickySlot />

</div>
```

**`topOffset` calculation for `MapSideSlot`:**
- `showdateFilter !== false` → `topOffset = 62` (10px + ~44px filter + 8px gap)
- `showdateFilter === false` → `topOffset = 0`

**`ResizeObserver` — mandatory:**
Add to `MapPluginShell` to trigger `map.resize()` on container dimension changes (bottom slot collapse/expand, sidebar toggle):

```tsx
useEffect(() => {
  if (!containerRef.current) return
  const ro = new ResizeObserver(() => { mapRef.current?.resize() })
  ro.observe(containerRef.current)
  return () => ro.disconnect()
}, [])
```

---

## 4a. Date filter control — recommended shape

Where a map exposes its own date-range filter, prefer these conventions:

- **Never fall back to a raw `<input type="date">`** for the trigger — it renders in the browser's
  locale-dependent format (often `mm/dd/yyyy`), which is both off-brand and frequently the wrong date
  order for the target locale. Build (or reuse) a proper pill/button trigger showing the committed
  range in an explicit, locale-correct format.
- **Reuse the app's shared date-range picker component** for the popover/calendar — don't hand-roll a
  second calendar implementation just because it's triggered from a map. Consistency with the rest of
  the app's filter UI (same quick-range tabs, same calendar grid) matters more than map-specific styling.
- **Seed the control with a sensible default range on mount** (e.g. "today," or whatever the page's
  default query window is) rather than leaving it visually empty — an empty-looking date trigger reads
  as "no data loaded yet" even when the map already fetched with an implicit default range.
- **Anchor the popover toward the side it should grow.** If the calendar can expand from a compact
  quick-tab row into a much wider view (e.g. an "advanced" tab revealing preset rail + dual month
  grids), anchor the popover by the edge it should stay pinned to (commonly `right`, when the trigger
  sits at the map's right edge) so the expansion grows away from the trigger rather than covering it or
  drifting off-screen.
- **Isolate any value-shape mismatch behind one small conversion helper**, reused on both the read and
  write side, rather than hand-rolling ad hoc string parsing at each call site — e.g. if the map's own
  store keeps dates in one string format and the shared picker communicates in another (epoch ms, ISO,
  etc.), write (or reuse) a single pair of `to<Format>`/`from<Format>` helpers and use them everywhere
  that boundary is crossed.

---

## 5. MapSideSlot — Right Panel Contract

```tsx
// Floating mode wrapper — `top` is dynamic from props, rest is Tailwind
<div
  className="absolute right-2.5 bottom-2.5 z-20 flex items-stretch flex-row-reverse"
  style={{ top: topOffset }}
>
  {/* Panel — width is dynamic (open toggle), border/shadow conditional */}
  <div
    className="h-full bg-background-primary border-border-primary rounded-xl flex flex-col overflow-hidden shrink-0"
    style={{
      width: open ? panelWidth : 0,           // dynamic
      border: open ? '1px solid var(--border-primary)' : 'none',  // conditional
      boxShadow: open ? '0 4px 20px rgba(0,0,0,0.10)' : 'none',  // conditional
      transition: 'width 0.28s cubic-bezier(0.4,0,0.2,1)',
    }}
  >
    {/* Tab bar — Swiper */}
    <div className="border-b border-border-primary shrink-0 overflow-hidden bg-background-secondary">
      <Swiper modules={[FreeMode, Mousewheel]} freeMode grabCursor simulateTouch
              mousewheel={{ forceToAxis: true, sensitivity: 1 }} slidesPerView="auto"
              style={{ padding: '0 4px' }}>
        {widgets.map((w) => {
          const active = activeTab === w.widgetId
          return (
            <SwiperSlide key={w.widgetId} style={{ width: 'auto' }}>
              <button
                className="cursor-pointer whitespace-nowrap bg-transparent border-0 select-none transition-[color,border-color] duration-200"
                style={{
                  padding: '9px 13px', fontSize: 12,
                  fontWeight: active ? 600 : 400,
                  color: active ? 'var(--primary-base)' : 'var(--font-secondary)',
                  borderBottom: active ? '2px solid var(--primary-base)' : '2px solid transparent',
                }}
              >
                {w.name}
              </button>
            </SwiperSlide>
          )
        })}
      </Swiper>
    </div>

    {/* Widget content */}
    <div className="flex-1 min-h-0 relative overflow-hidden">
      {widgets.map((w) => (
        <div key={w.widgetId} className="flex-col h-full overflow-hidden"
             style={{ display: activeTab === w.widgetId ? 'flex' : 'none' }}>
          <MapWidgetHost ... />
        </div>
      ))}
    </div>
  </div>

  {/* Collapse toggle — floating on map, uses primary color */}
  <div className="flex items-center self-center shrink-0">
    <button className="flex items-center justify-center w-5 h-14 bg-primary-base hover:bg-primary-bold text-white border-0 rounded-l-md cursor-pointer shrink-0 shadow-md transition-colors duration-150">
      <i className={`ph ph-caret-${open ? 'right' : 'left'}`} style={{ fontSize: 12, lineHeight: 1 }} />
    </button>
  </div>
</div>
```

**Default panel width:** `470px` — fixed, do not derive from widget config `width`.

**Tab state — fontWeight/color/borderBottom stay inline** because they are state-driven active/inactive variants not expressible cleanly as Tailwind conditionals without `cn()`.

---

## 6. MapBottomSlot — Bottom Panel Contract

```tsx
// Wrapper — in document flow below canvas
<div className="w-full relative shrink-0">

  {/* Tab above panel — absolute, pointer-events isolated */}
  <div className="absolute -top-5 inset-x-0 flex justify-center z-1 pointer-events-none">
    <button
      onClick={() => setCollapsed((c) => !c)}
      className="pointer-events-auto bg-background-primary border border-border-primary border-b-0 rounded-t-md text-font-secondary w-12 h-5 flex items-center justify-center cursor-pointer text-[10px] leading-none hover:bg-background-secondary transition-colors"
    >
      <i className={`ph ph-caret-${collapsed ? 'up' : 'down'}`} />
    </button>
  </div>

  {/* Animated content — maxHeight is the only dynamic value */}
  <div
    className="overflow-hidden w-full"
    style={{ maxHeight: collapsed ? 0 : 800, transition: 'max-height 0.4s cubic-bezier(0.4, 0, 0.2, 1)' }}
  >
    <div className="flex gap-2 px-2 py-1.5 overflow-x-auto bg-background-primary border-t border-border-primary">
      {widgets.map((w) => (
        <div key={w.widgetId} className="shrink-0"
             style={{ width: w.width ?? 'auto', height: w.height ?? 'auto' }}>
          <MapWidgetHost ... />
        </div>
      ))}
    </div>
  </div>
</div>
```

---

## 7. MapStickySlot — Contract

```tsx
// Pure document flow, zero inline styles
<div className="w-full shrink-0">
  {widgets.map((w) => <MapWidgetHost key={w.widgetId} ... />)}
</div>
```

---

## 8. MapTooltip — Contract

```tsx
// Position is dynamic (from click event coords) — only those stay inline
<div
  className="map-tooltip-portal absolute z-100 pointer-events-none"
  style={{
    left: tooltipPosition.x + 12,
    top: tooltipPosition.y - 8,
    maxWidth: tooltip.width ?? 280,
  }}
>
  ...
</div>
```

---

## 9. MapPluginWidget — Contract

```tsx
// Error state uses design token
<div className="p-6 text-error-base text-p14">
  Map config not found for referenceId: {referenceId}
</div>

// Wrapper
<div className={`w-full h-full relative overflow-hidden ${className ?? ''}`}>
  <MapPluginShell ... />
</div>
```

---

## 10. Widget Content Components — Token Rules

Components rendered inside `MapSideSlot`, `MapBottomSlot`, `MapStickySlot`:

### ✅ Mandatory

| Rule | Reason |
|---|---|
| All panel backgrounds use `var(--bg-primary)` / `bg-background-primary` | Light theme — panel is on white surface |
| Tab bars use `var(--bg-secondary)` / `bg-background-secondary` | Secondary surface for tab headers |
| Borders use `var(--border-primary)` / `border-border-primary` | Consistent border token |
| Text uses `var(--font-primary/secondary/placeholder/disabled)` | Semantic text tokens |
| Accent colors passed as CSS var strings: `"var(--primary-base)"`, `"var(--error-base)"` | Never pass raw hex as props |
| Sentiment / status colors map to semantic tokens: positive → `var(--success-base)`, negative → `var(--error-base)`, neutral → `var(--font-disabled)` | Data-viz colors must trace to design system |
| Skeleton states use `var(--border-primary)` / `var(--bg-secondary)` | Matches surface tokens |
| Error states use `var(--error-base)` / `text-error-base` | Consistent error color |

### ❌ Forbidden

| Pattern | Reason |
|---|---|
| `rgba(10,20,40,...)` or `#1e293b` in panel/widget chrome | Dark-theme colors; panel is now light |
| `rgba(255,255,255,...)` for text/border in widget content | White-on-white; wrong on light panel |
| `color: '#111827'`, `'#6b7280'`, `'#9ca3af'` | Tailwind default palette, not Fusion tokens |
| `background: '#fff'` or `'#f8fafc'` | Use `var(--bg-primary)` / `var(--bg-secondary)` |
| Raw hex in `accentColor` prop: `accentColor="#3b82f6"` | Must be `accentColor="var(--primary-base)"` |
| `onMouseEnter`/`onMouseLeave` JS handlers for hover color | Use Tailwind `hover:` classes instead |

---

## 11. Pre-Implementation Checklist for Any MapPlugin UI Change

- [ ] Static layout → Tailwind; dynamic values only → `style={{}}`
- [ ] All panel chrome colors → Fusion light theme tokens (no dark/navy)
- [ ] Overlay buttons on map canvas → primary token or semi-transparent dark (acceptable for map contrast)
- [ ] z-index stack respected: layer=10, side=20, date=30, tooltip=100
- [ ] `topOffset` for `MapSideSlot` = `62` when date filter is shown, `0` when hidden
- [ ] `ResizeObserver` on `containerRef` triggers `map.resize()` — do not remove
- [ ] `accentColor` props passed as `"var(--*)"` strings, never raw hex
- [ ] Hover states via Tailwind `hover:` classes — no `onMouseEnter`/`onMouseLeave` handlers
- [ ] Widget content skeleton uses `bg-background-secondary` / `border-border-primary`
- [ ] Error states use `text-error-base` / `var(--error-base)`
