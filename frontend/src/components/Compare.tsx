import type { ReactNode } from 'react'
import type { CompareColumn, Comparison } from '../api'

interface Props {
  data: Comparison
  onOpen: (placeId: string) => void
  onHover: (placeId: string | null) => void
}

type Mark = 'yes' | 'no' | 'warn' | 'unknown'

function Cell({ mark, children }: { mark: Mark; children: ReactNode }) {
  const icon = { yes: '✓', no: '✗', warn: '!', unknown: '–' }[mark]
  return (
    <span className={`check check-${mark}`}>
      <span className="check-icon" aria-hidden="true">{icon}</span>
      {children}
    </span>
  )
}

function tone(score: number) {
  if (score >= 90) return 'good'
  if (score >= 70) return 'fair'
  return 'poor'
}

function distanceText(m: number | undefined) {
  if (m === undefined) return null
  if (m < 15) return 'Same building'
  if (m < 1000) return `${m} m away`
  return `${(m / 1000).toFixed(1)} km away`
}

// Each row: a label and how to render one business's value.
const ROWS: { label: string; render: (c: CompareColumn) => ReactNode }[] = [
  {
    label: 'Score',
    render: (c) => (
      <span className={`compare-score score-${tone(c.score)}`}>
        <strong>{c.score}</strong>
        <small>{c.score_label}</small>
      </span>
    ),
  },
  {
    label: 'Open status',
    render: ({ checks: { status } }) =>
      status === 'open' ? <Cell mark="yes">Open</Cell>
        : status === 'closed' ? <Cell mark="no">Listed as closed</Cell>
          : status === 'temporarily_closed' ? <Cell mark="warn">Temporarily closed</Cell>
            : <Cell mark="unknown">Unknown</Cell>,
  },
  {
    label: 'Category',
    render: ({ checks }) =>
      checks.category ? <Cell mark="yes">{checks.category}</Cell> : <Cell mark="no">Missing</Cell>,
  },
  {
    label: 'Website',
    render: ({ checks: { website } }) =>
      !website ? <Cell mark="no">Missing</Cell>
        : website.platform ? <Cell mark="warn">{website.platform} page</Cell>
          : <Cell mark="yes">{website.domain}</Cell>,
  },
  {
    label: 'Phone',
    render: ({ checks }) => (checks.phone ? <Cell mark="yes">Listed</Cell> : <Cell mark="no">Missing</Cell>),
  },
  {
    label: 'Social links',
    render: ({ checks }) =>
      checks.socials > 0 ? <Cell mark="yes">{checks.socials}</Cell> : <Cell mark="no">None</Cell>,
  },
  {
    label: 'Confidence',
    render: ({ checks: { confidence } }) =>
      confidence == null ? <Cell mark="unknown">Unknown</Cell>
        : <Cell mark={confidence >= 0.5 ? 'yes' : 'no'}>{Math.round(confidence * 100)}%</Cell>,
  },
  {
    label: 'Listed once',
    render: ({ checks }) =>
      checks.single_listing ? <Cell mark="yes">Yes</Cell> : <Cell mark="warn">Duplicate</Cell>,
  },
  {
    label: 'Issues',
    render: ({ issues }) => {
      const parts = (['critical', 'important', 'minor'] as const)
        .filter((s) => issues[s] > 0)
        .map((s) => `${issues[s]} ${s}`)
      return parts.length ? <span className="issue-count">{parts.join(' · ')}</span> : <Cell mark="yes">None</Cell>
    },
  },
]

export default function Compare({ data, onOpen, onHover }: Props) {
  const columns = [data.target, ...data.competitors]
  if (data.competitors.length === 0) return null

  return (
    <div className="compare-table-wrap" onMouseLeave={() => onHover(null)}>
      <table className="compare-table">
        <caption className="visually-hidden">
          {data.target.name} compared with the {data.competitors.length} closest similar businesses
        </caption>
        <thead>
          <tr>
            <th scope="col" className="row-label" />
            {columns.map((c, i) => (
              <th
                key={c.id}
                scope="col"
                className={i === 0 ? 'col-target' : undefined}
                onMouseEnter={() => onHover(c.id)}
              >
                <span className={`col-badge${i === 0 ? ' col-badge-you' : ''}`}>{i === 0 ? 'You' : i}</span>
                {i === 0 ? (
                  <span className="col-name">{c.name}</span>
                ) : (
                  <button type="button" className="col-name col-link" onClick={() => onOpen(c.id)}
                          title={`Open the report for ${c.name}`}>
                    {c.name}
                  </button>
                )}
                <span className="col-meta">
                  {i === 0 ? c.address : distanceText(c.distance_m)}
                </span>
                {c.match === 'similar' && <span className="col-meta">{c.category}</span>}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {ROWS.map((row) => (
            <tr key={row.label}>
              <th scope="row" className="row-label">{row.label}</th>
              {columns.map((c, i) => (
                <td key={c.id} className={i === 0 ? 'col-target' : undefined} onMouseEnter={() => onHover(c.id)}>
                  {row.render(c)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
