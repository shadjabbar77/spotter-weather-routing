# Route Checkpoints and Arrival Times

## Assessment Requirement

Sample weather every 10, 25, or 50 miles using
the estimated truck arrival time at each checkpoint.

## Implementation

- Decode the routing provider's road geometry.
- Calculate cumulative geographic distances.
- Normalize distances to provider-reported leg totals.
- Generate checkpoints at the selected mile interval.
- Include both origin and destination.
- Preserve the final partial segment.
- Estimate elapsed travel time using leg durations.
- Normalize timestamps to UTC for weather lookup.

## Assumptions and Limitations

Checkpoint positions are interpolated between
adjacent road geometry points.

Arrival times are estimated proportionally within
each route leg. They do not represent exact
future traffic conditions.

The destination arrival time matches the
routing provider's total estimated duration.

All timestamps must be timezone-aware.

Supported sampling intervals are exactly
10, 25, and 50 miles.
