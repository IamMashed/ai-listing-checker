import type { Report as ReportData, ReportIssue, Severity } from '../api'

const SEVERITY_LABEL: Record<Severity, string> = {
  critical: 'Critical',
  important: 'Important',
  minor: 'Minor',
}

function scoreTone(score: number) {
  if (score >= 90) return 'good'
  if (score >= 70) return 'fair'
  if (score >= 40) return 'poor'
  return 'bad'
}

function ScoreBadge({ score, label }: { score: number; label: string }) {
  return (
    <div className={`score score-${scoreTone(score)}`} aria-label={`Score ${score} out of 100: ${label}`}>
      <span className="score-value">{score}</span>
      <span className="score-max">/100</span>
      <span className="score-label">{label}</span>
    </div>
  )
}

function summaryText(summary: ReportData['summary']) {
  const parts = (['critical', 'important', 'minor'] as Severity[])
    .filter((s) => summary[s] > 0)
    .map((s) => `${summary[s]} ${SEVERITY_LABEL[s].toLowerCase()}`)
  return parts.length ? `${parts.join(' · ')} to fix` : 'Nothing to fix'
}

function Issue({ issue }: { issue: ReportIssue }) {
  return (
    <li className={`issue issue-${issue.severity}`}>
      <div className="issue-head">
        <span className={`pill pill-${issue.severity}`}>{SEVERITY_LABEL[issue.severity]}</span>
        <h3>{issue.title}</h3>
      </div>
      <p className="issue-detail">{issue.detail}</p>
      <div className="issue-fix">
        <span className="issue-fix-label">How to fix</span>
        <p>{issue.fix}</p>
      </div>
    </li>
  )
}

// Where the listing's data is managed. Shown on every report: owners with a
// perfect listing still need to know where to keep it current.
function SourceCallout({ source, hasIssues }: { source: ReportData['source']; hasIssues: boolean }) {
  return (
    <div className="fix-callout">
      <p>
        Your listing comes from <strong>{source.label}</strong>
        {hasIssues
          ? ', so every fix below is made there. '
          : '. Keep it up to date there: '}
        {hasIssues ? 'Changes' : 'changes'} reach AI assistants with Overture's next monthly release.
      </p>
      {source.url && source.cta && (
        <a href={source.url} target="_blank" rel="noreferrer" className="button">
          {source.cta} ↗
        </a>
      )}
    </div>
  )
}

function RecordRow({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="record-row">
      <dt>{label}</dt>
      <dd>{value || <span className="missing">Missing</span>}</dd>
    </div>
  )
}

interface Props {
  report: ReportData
  onCompare: () => void
}

export default function Report({ report, onCompare }: Props) {
  const { place, record, source } = report
  return (
    <article className="report" aria-labelledby="report-title">
      <header className="report-head">
        <div>
          <h2 id="report-title">{place.name}</h2>
          <p className="report-meta">
            {place.address ?? 'No address listed'}
            {' · '}
            {place.category ?? <span className="missing-label">No category</span>}
          </p>
          <p className="report-summary">{summaryText(report.summary)}</p>
        </div>
        <ScoreBadge score={report.score} label={report.score_label} />
      </header>

      <div className="compare-cta">
        <button type="button" className="button" onClick={onCompare} disabled={!place.category}>
          Compare with nearby businesses →
        </button>
        {!place.category && (
          <span className="compare-cta-note">
            Needs a category: we compare you with businesses of the same kind.
          </span>
        )}
      </div>

      {report.issues.length === 0 && (
        <p className="all-good">
          Your listing is complete. AI assistants have everything they need to recommend you.
        </p>
      )}

      <SourceCallout source={source} hasIssues={report.issues.length > 0} />

      {report.issues.length > 0 && (
        <section>
          <h3 className="section-title">What to fix</h3>
          <ol className="issues">
            {report.issues.map((issue) => (
              <Issue key={issue.code} issue={issue} />
            ))}
          </ol>
        </section>
      )}

      {report.looks_good.length > 0 && (
        <section>
          <h3 className="section-title">Already right</h3>
          <ul className="good-list">
            {report.looks_good.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </section>
      )}

      <details className="record">
        <summary>What AI assistants read about you</summary>
        <dl>
          <RecordRow label="Name" value={record.name} />
          <RecordRow label="Category" value={record.category} />
          <RecordRow label="Address" value={record.address} />
          <RecordRow
            label="Website"
            value={
              record.website && (
                <a href={/^https?:\/\//.test(record.website) ? record.website : `https://${record.website}`}
                   target="_blank" rel="noreferrer">
                  {record.website}
                </a>
              )
            }
          />
          <RecordRow label="Phone" value={record.phone} />
          <RecordRow
            label="Social links"
            value={
              record.socials.length > 0 && (
                <ul className="socials">
                  {record.socials.map((url) => (
                    <li key={url}>
                      <a href={url} target="_blank" rel="noreferrer">{url.replace(/^https?:\/\/(www\.)?/, '')}</a>
                    </li>
                  ))}
                </ul>
              )
            }
          />
          <RecordRow label="Status" value={record.status} />
          <RecordRow
            label="Confidence"
            value={record.confidence != null && `${Math.round(record.confidence * 100)}%`}
          />
        </dl>
        <p className="record-source">
          This listing comes from <strong>{source.label}</strong>, one of the providers behind
          Overture Maps' open place data.
        </p>
      </details>
    </article>
  )
}
