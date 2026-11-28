import type { Comparison } from './api'

/** One-sentence takeaway shown above the comparison table. */
export function comparisonSummary(data: Comparison): string {
  const { target, competitors, average_score, score_if_critical_fixed } = data
  if (data.reason === 'no_category') {
    return "We can't find competitors because your listing has no category, which is also why AI assistants can't recommend you for a type of business."
  }
  if (data.reason === 'none_nearby') {
    return 'There are no similar businesses within 5 km to compare with.'
  }
  const n = competitors.length
  let text = `You score ${target.score}. The ${n === 1 ? 'closest similar business scores' : `${n} closest similar businesses average`} ${average_score}.`
  if (score_if_critical_fixed !== null) {
    const k = target.issues.critical
    text += ` Fixing your ${k === 1 ? 'critical issue' : `${k} critical issues`} would take you to ${score_if_critical_fixed}.`
  }
  return text
}
