import { useEffect, useId, useState } from 'react'
import { searchPlaces, type SearchResult } from '../api'
import Highlight from './Highlight'

const DEBOUNCE_MS = 120

type Status = 'idle' | 'loading' | 'done' | 'error'

interface Props {
  onSelect: (place: SearchResult) => void
}

/**
 * Type-ahead search following the WAI-ARIA combobox pattern: arrow keys move
 * through suggestions, Enter picks one, Escape closes the list.
 */
export default function SearchBox({ onSelect }: Props) {
  const [query, setQuery] = useState('')
  // Responses keyed by normalized query; doubles as a cache for backspacing.
  const [responses, setResponses] = useState<Record<string, SearchResult[]>>({})
  const [lastKey, setLastKey] = useState('')
  const [failedKey, setFailedKey] = useState<string | null>(null)
  const [open, setOpen] = useState(false)
  const [active, setActive] = useState(-1)
  const listId = useId()

  const trimmed = query.trim()
  const key = trimmed.toLowerCase()
  const answered = key ? responses[key] : []
  const status: Status = !key
    ? 'idle'
    : answered !== undefined
      ? 'done'
      : failedKey === key
        ? 'error'
        : 'loading'
  // While a new query is in flight, keep showing the previous suggestions
  // instead of flashing an empty list.
  const results = answered ?? responses[lastKey] ?? []

  useEffect(() => {
    if (!key || responses[key] !== undefined) return
    const controller = new AbortController()
    const timer = setTimeout(async () => {
      try {
        const found = await searchPlaces(key, controller.signal)
        setResponses((prev) => ({ ...prev, [key]: found }))
        setLastKey(key)
      } catch (err) {
        if (controller.signal.aborted) return // superseded by a newer keystroke
        console.error(err)
        setFailedKey(key)
      }
    }, DEBOUNCE_MS)
    return () => {
      clearTimeout(timer)
      controller.abort()
    }
  }, [key, responses])

  function choose(place: SearchResult) {
    setQuery(place.name)
    setOpen(false)
    setActive(-1)
    onSelect(place)
  }

  function onKeyDown(e: React.KeyboardEvent<HTMLInputElement>) {
    if (e.key === 'ArrowDown') {
      e.preventDefault()
      setOpen(true)
      setActive((i) => (results.length ? (i + 1) % results.length : -1))
    } else if (e.key === 'ArrowUp') {
      e.preventDefault()
      setActive((i) => (results.length ? (i <= 0 ? results.length - 1 : i - 1) : -1))
    } else if (e.key === 'Enter') {
      const pick = results[active >= 0 ? active : 0]
      if (open && pick) {
        e.preventDefault()
        choose(pick)
      }
    } else if (e.key === 'Escape') {
      if (open) setOpen(false)
      else setQuery('')
    }
  }

  const showList = open && trimmed.length > 0
  const optionId = (i: number) => `${listId}-opt-${i}`

  return (
    <div className="search">
      <label htmlFor={`${listId}-input`} className="visually-hidden">
        Business name or address
      </label>
      <div className="search-field">
        <svg className="search-icon" viewBox="0 0 24 24" aria-hidden="true">
          <circle cx="11" cy="11" r="7" />
          <path d="M20 20l-4-4" />
        </svg>
        <input
          id={`${listId}-input`}
          type="text"
          role="combobox"
          aria-expanded={showList}
          aria-controls={listId}
          aria-autocomplete="list"
          aria-activedescendant={showList && active >= 0 ? optionId(active) : undefined}
          placeholder="Your business name or address, e.g. 1829 Clement St"
          autoComplete="off"
          spellCheck={false}
          autoFocus
          value={query}
          onChange={(e) => {
            setQuery(e.target.value)
            setActive(-1)
            setOpen(true)
          }}
          onFocus={() => setOpen(true)}
          onBlur={() => setOpen(false)}
          onKeyDown={onKeyDown}
        />
        {status === 'loading' && <span className="spinner" aria-hidden="true" />}
      </div>

      {showList && (
        <ul id={listId} role="listbox" className="suggestions" aria-label="Matching businesses">
          {results.map((place, i) => (
            <li
              key={place.id}
              id={optionId(i)}
              role="option"
              aria-selected={i === active}
              className={i === active ? 'active' : undefined}
              // mousedown, not click: keeps the input from blurring first.
              onMouseDown={(e) => {
                e.preventDefault()
                choose(place)
              }}
              onMouseEnter={() => setActive(i)}
            >
              <div className="suggestion-name">
                <span>
                  <Highlight text={place.name} query={trimmed} />
                </span>
                {place.status === 'permanently_closed' && (
                  <span className="badge badge-closed">Listed as closed</span>
                )}
                {!place.category && <span className="badge badge-warn">No category</span>}
              </div>
              <div className="suggestion-meta">
                {place.address ? <Highlight text={place.address} query={trimmed} /> : 'No address listed'}
                {place.category && <> · {place.category}</>}
              </div>
            </li>
          ))}
          {status === 'done' && results.length === 0 && (
            <li className="suggestion-empty" role="presentation">
              No San Francisco business matches “{trimmed}”. Try the street number and name, e.g. “1829 Clement”.
            </li>
          )}
          {status === 'error' && (
            <li className="suggestion-empty suggestion-error" role="presentation">
              Search is unavailable right now. Please try again in a moment.
            </li>
          )}
        </ul>
      )}
    </div>
  )
}
