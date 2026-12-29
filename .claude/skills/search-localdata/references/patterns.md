# Search Localdata — Patterns

## Pattern 1: useSearch Hook (standard)

```ts
// src/hooks/use-search.ts
import Fuse, { IFuseOptions } from 'fuse.js'
import { useMemo, useState } from 'react'

export function useSearch<T>(list: T[], options: IFuseOptions<T>) {
  const [query, setQuery] = useState('')

  const fuse = useMemo(() => new Fuse(list, options), [list, options])

  const results = useMemo(() => {
    if (!query.trim()) return list
    return fuse.search(query).map(r => r.item)
  }, [fuse, query, list])

  return { query, setQuery, results }
}
```

**Usage:**

```tsx
const { query, setQuery, results } = useSearch(PRODUCTS, {
  keys: ['name', 'description'],
  threshold: 0.3,
  ignoreLocation: true,
})
```

---

## Pattern 2: useSearch with Score + Highlight Support

```ts
import Fuse, { IFuseOptions, FuseResult } from 'fuse.js'
import { useMemo, useState } from 'react'

export function useSearch<T>(list: T[], options: IFuseOptions<T>) {
  const [query, setQuery] = useState('')

  const fuse = useMemo(
    () => new Fuse(list, { includeScore: true, includeMatches: true, ...options }),
    [list, options]
  )

  const results: FuseResult<T>[] = useMemo(() => {
    if (!query.trim()) return list.map((item, i) => ({ item, refIndex: i }))
    return fuse.search(query)
  }, [fuse, query, list])

  return { query, setQuery, results }
}
```

---

## Pattern 3: Multi-field Weighted Search

```ts
const options: IFuseOptions<Product> = {
  keys: [
    { name: 'name', weight: 3 },
    { name: 'category', weight: 2 },
    { name: 'description', weight: 1 },
  ],
  threshold: 0.3,
  ignoreLocation: true,
  minMatchCharLength: 2,
}
```

---

## Pattern 4: Highlight Match Characters

```tsx
function highlightMatch(text: string, indices: readonly [number, number][]): string {
  let result = ''
  let lastIndex = 0
  for (const [start, end] of indices) {
    result += text.slice(lastIndex, start)
    result += `<mark>${text.slice(start, end + 1)}</mark>`
    lastIndex = end + 1
  }
  result += text.slice(lastIndex)
  return result
}

// In component:
const match = result.matches?.find(m => m.key === 'name')
if (match?.indices) {
  const highlighted = highlightMatch(item.name, match.indices)
  return <span dangerouslySetInnerHTML={{ __html: highlighted }} />
}
```

---

## Pattern 5: SearchInput Component

```tsx
// src/components/ui/SearchInput.tsx
import { Search, X } from 'lucide-react'

interface SearchInputProps {
  value: string
  onChange: (value: string) => void
  placeholder?: string
  className?: string
}

export function SearchInput({ value, onChange, placeholder = 'Search...', className }: SearchInputProps) {
  return (
    <div className={cn('relative flex items-center', className)}>
      <Search className="absolute left-3 h-4 w-4 text-muted-foreground" />
      <input
        type="text"
        value={value}
        onChange={e => onChange(e.target.value)}
        placeholder={placeholder}
        className="w-full pl-9 pr-8 py-2 text-sm rounded-md border border-input bg-background focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      />
      {value && (
        <button onClick={() => onChange('')} className="absolute right-3 text-muted-foreground hover:text-foreground">
          <X className="h-4 w-4" />
        </button>
      )}
    </div>
  )
}
```

---

## Pattern 6: Debounced Search (for large lists)

```ts
import { useEffect, useState, useRef } from 'react'

export function useDebouncedSearch<T>(list: T[], options: IFuseOptions<T>, delay = 200) {
  const [query, setQuery] = useState('')
  const [debouncedQuery, setDebouncedQuery] = useState('')

  useEffect(() => {
    const timer = setTimeout(() => setDebouncedQuery(query), delay)
    return () => clearTimeout(timer)
  }, [query, delay])

  const fuse = useMemo(() => new Fuse(list, options), [list, options])

  const results = useMemo(() => {
    if (!debouncedQuery.trim()) return list
    return fuse.search(debouncedQuery).map(r => r.item)
  }, [fuse, debouncedQuery, list])

  return { query, setQuery, results, isDebouncing: query !== debouncedQuery }
}
```

---

## Recommended Options by Use Case

| Use Case | `threshold` | `ignoreLocation` | `keys` |
|----------|-------------|-----------------|--------|
| Short labels / names | `0.3` | `true` | `['name']` |
| Long descriptions | `0.4` | `true` | weighted |
| Exact-ish search | `0.2` | `false` | — |
| Broad/forgiving | `0.5` | `true` | — |
