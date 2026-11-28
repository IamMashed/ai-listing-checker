// Bold the part of each word that matches the start of a query word, mirroring
// the backend's prefix matching (case- and accent-insensitive).

const fold = (s: string) =>
  s.normalize('NFKD').replace(/\p{M}/gu, '').toLowerCase()

export default function Highlight({ text, query }: { text: string; query: string }) {
  const terms = fold(query).match(/[\p{L}\p{N}_]+/gu) ?? []
  if (terms.length === 0) return <>{text}</>

  // Split into word and non-word runs, keeping both so the text is unchanged.
  const parts = text.match(/[\p{L}\p{N}_]+|[^\p{L}\p{N}_]+/gu) ?? [text]
  return (
    <>
      {parts.map((part, i) => {
        const folded = fold(part)
        const hit = terms
          .filter((t) => folded.startsWith(t))
          .reduce((best, t) => Math.max(best, t.length), 0)
        if (!hit) return <span key={i}>{part}</span>
        return (
          <span key={i}>
            <mark>{part.slice(0, hit)}</mark>
            {part.slice(hit)}
          </span>
        )
      })}
    </>
  )
}
