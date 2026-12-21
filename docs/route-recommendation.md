# Route Recommendation Engine

## Source

Spotter Full Stack Developer Assessment,
Weather-Aware Truck Routing, page 2.

## Required Ranking Priorities

Routes are ranked lexicographically by:

1. Fewest Severe miles.
2. Fewest High miles.
3. Lowest average risk.
4. Shortest travel time.

No arbitrary weighted ranking formula is used.

## Risk Exposure

Risk exposure is measured using segment distances
in miles rather than checkpoint counts.

Each route summary includes:

- Total distance
- Travel duration
- Low miles
- Moderate miles
- High miles
- Severe miles
- No Travel miles
- Distance-weighted average risk

## Average Risk

Average risk equals the sum of segment distance
multiplied by numeric risk level, divided by
total route distance.

Risk values range from 0 (Low) to 4 (No Travel).

## Implementation Assumptions

The assessment does not explicitly specify how
No Travel routes should participate in ranking.

Routes containing No Travel segments are excluded
from recommendations but remain visible.

If every route contains No Travel conditions,
no route is recommended.

Distance-weighted average risk is used to account
for unequal segment lengths.

Route ID is used only as a deterministic final
tie-breaker when all four required criteria match.

The recommendation represents the assessment's
weather risk model, not a guarantee of road safety.
