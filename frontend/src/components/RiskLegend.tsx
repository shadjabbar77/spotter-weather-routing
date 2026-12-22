import type { RiskLevel } from '../types/routing'

import {
  RISK_COLORS,
  RISK_LABELS,
} from '../utils/formatting'

export default function RiskLegend() {
  return (
    <div className="risk-legend">
      {(Object.keys(RISK_COLORS) as RiskLevel[]).map(risk => (
        <span className="legend-label" key={risk}>
          <i style={{ background: RISK_COLORS[risk] }} />
          {RISK_LABELS[risk]}
        </span>
      ))}
    </div>
  )
}
