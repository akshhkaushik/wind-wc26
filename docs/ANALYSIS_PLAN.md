# Analysis plan (draft, pre-registration style)

## Question
Which *process statistics* change when a team attacks with, against or across the
wind? Not who wins.

## Unit
Team-half (regulation time). Each team attacks one direction in half 1 and the
opposite direction in half 2, so a team's two halves give a within-match contrast
that holds opponent, venue and roughly team strength constant.

## Metrics (hypotheses, not assumed effects)
Primary (airborne actions, physically wind-sensitive):
- long-pass completion rate AND long-pass attempt share (attempts are a choice;
  wind may change which passes are tried, so always report both)
- pass-length distribution (median / share over 30 yd)
- cross completion rate
- goalkeeper distribution length and completion
- long-shot share of shots, shot accuracy
- corner / free-kick delivery outcomes
Secondary / exploratory: aerial duel win rate, receptions in final third, etc.
Ground-game metrics (short-pass completion, carries) are *weak* controls only:
wind correlates with rain and temperature, and weather changes tactics, so a
ground-metric shift does not prove confounding and a null does not prove its absence.

## Wind exposure coding (only after pitch axis + ends are verified)
For each team-half, from hourly wind at the stadium during that half:
- headwind component = speed x cos(wind_from_deg - attack_bearing_deg), km/h
- crosswind component = speed x sin(...), km/h
- also keep raw speed; test both continuous and categorical (with / across / against)
Wind varies within a half: record hourly values and the half's mean, flag halves
where direction shifted by more than a set threshold.

## Inference discipline
- Events within a match and team are correlated: the effective sample is much
  smaller than the event count. Aggregate to team-half rates first; use
  cluster-robust standard errors by match (and team), or mixed models.
- Pre-declare the primary metric set before looking at outcomes. Everything else
  is exploratory; control the false discovery rate across the secondary set.
- Report effect sizes with confidence intervals, not bare p-values.
- Roofed venues (Dallas, Atlanta, Houston reported climate-controlled; SoFi a
  fixed canopy with open sides) are NOT a wind-exposure zero. A closed roof is
  reporting about venue operation, and even a closed roof does not prove zero
  air movement at pitch level. Treat roof status as an exposure stratum with
  unknown within-stratum exposure, per-match roof state unverified; do not
  assign zero and do not quote a fixed count of "indoor" matches.
- Confounds to carry: temperature, humidity, precipitation (already in
  `weather_hourly`), altitude (Mexico City, Guadalajara), score state, stage.

## Failure mode to avoid
The cited UCL study tested 31 indicators and reported the scattered significant
ones. With ~10 metrics x 3 wind categories on 104 matches, uncontrolled fishing
would manufacture findings. The pre-declared primary set exists to prevent that.
