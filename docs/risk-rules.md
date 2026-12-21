# Weather Risk Classification

## Source

Spotter Full Stack Developer Assessment,
Weather-Aware Truck Routing, pages 1–2.

## Risk Levels

| Level | Numeric value |
|-------|---------------|
| Low | 0 |
| Moderate | 1 |
| High | 2 |
| Severe | 3 |
| No Travel | 4 |

## Load Rules

- Wind >= 55 mph: No Travel for any load.
- Wind >= 45 and < 55 mph with load > 30,000 lb:
  No Travel.
- Wind >= 35 and < 45 mph with load > 40,000 lb:
  Severe.

## Implementation Assumptions

The assessment contains overlapping precipitation
threshold boundaries. At shared boundaries, the
higher risk classification is applied.

Wind ranges are treated as continuous intervals.

The overall checkpoint risk is the maximum of
the wind, rain, and snow risk classifications.

Rain above 1.00 in/hr and snow above 3.00 in/hr
are classified as No Travel.

Missing, negative, or non-finite measurements
are rejected rather than treated as Low risk.

Numeric risk levels are used to calculate average
risk during route comparison.

This assessment model is not a substitute for
official road closures or professional driving
safety guidance.
