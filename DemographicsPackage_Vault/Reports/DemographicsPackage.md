# Demographic package -- design, rules, and what is real vs ledger-only

Full design is in the header of vespera/demographics_package.py.

## Rank 3 decisions

- Fertile band: young_working (18-34) + prime_working (35-54). Rate: 24 births per 1,000 fertile-age persons per sim year, derived as crude 0.012 / initial fertile share 0.50, so day-1 births match the old model exactly and then move with the fertile share. Patching BIRTH_RATE_ANNUAL to 0 still suppresses births (the rate is derived from it).
- Labour: demographic supply is already a pre-step constraint via wiring (ledger population = supply / 0.45, construction formation labour-pool gate, education staff caps). This package does NOT add a second pre-step employment block (that would double-constrain the same pool and break backbone validation). It adds a labour gate on school expansion and a daily labour audit (claims/supply/shortage/utilisation/persistent streak). Integration allocation remains a post-step record, stated as such.
- Migration: settlement arrivals carry the origin towns' cohort mix (weighted by origin towns' initial populations, the same weights expansion uses for initial migrants). Backbone-town losses are unchanged (proportional scaling already means leavers carry that town's own mix). New settlements are seeded at the origin mix, including late-run settlements, not INITIAL_SHARES.
- Ageing deaths in-run: NOT run as deaths of named heads. Elderly deaths accumulate per town; every 5.0 cumulative elderly deaths since the last ageing retirement in that town triggers one ageing RETIREMENT (longest-serving head, outgoing head stays a member). The demographic death is counted once in cohort counts and never again as a family event. The old trigger_ageing_death mechanism is kept for its test only.

## Rank 4 decisions

- Pupil pipeline: unique enrolment per band from the never-enrolled pool (effective demand minus enrolled_cum). A pupil enrols in primary once and in secondary once, and never re-enrols. Primary completions and secondary graduations are reported separately; secondary graduates are the final graduates. Progression primary -> secondary happens by age in demographics (12 sim years), NOT by adding all primary graduates to secondary demand at once (that would teleport 0-11 children into secondary school on a compressed 30-day term). Primary graduates are reported as primary alumni awaiting secondary by age.
- Capacity expansion: 7 consecutive unplaced days, 5-day lag, +10% (min 20 places) at $50/place from school cash, teacher targets rescaled, capacity history recorded per school. Labour gate: no expansion if town school staff already meet the labour cap.
- Skill feed: measured only. It is reported in integration's graduate register (skilled workforce with feed) and in this package's totals. It is NOT written into the trades ledger's graduates_skilled_pool or trade stock, because that pool's identity is trade-school graduates + informal gains, and adding primary/secondary graduates there would double-count and break the trade-stock identity.

## Rank 5 decisions

- Succession triggers, in order: home company closed, court role removal, retirement backstop (180 days headship), kin alienation (all non-head kin < 0.50). No 45-day term trigger. Ageing retirement (package, see Rank 3) usually fires before the backstop in package runs.
- Founder drift: all non-head members drift, by person_id, not members[1:]. The founder drifts once they stop being head.
- Approval: inherited as 0.5 * outgoing holder approval + 0.5 * heir relationship, not reset to 0.60.
- Member churn: non-head kin < 0.30 leave, join another family in the same town (< 6 members, fewest first) at 0.60, or leave with no recipient.
- Dissolution/merger: only with <= 1 member (dissolve) or <= 2 members (merge), no office, no share holdings, no controls, and (for merger) same town and same non-empty faction as a larger family. Cash+deposit transfer with both books adjusted so identities reconcile. Families with holdings or an office are never dissolved or merged; a <= 1-member family in that state is dormant.
- Long-horizon succession rate: old ~80 per family over 3,600 days (3,600/45). New: at most 20 per family from the 180-day backstop alone, and far fewer in practice because ageing retirement resets head_since_day. Measured per family in the run and in tests.

## What was NOT built, stated plainly

- No pre-step employment block beyond wiring/construction/education caps (see Labour above).
- No write of school graduates into the trades ledger (see Skill feed above).
- No deletion of a family with share holdings or an office (see Dissolution/merger above).
- No named individual child, no named ageing death in runs, no population created by migration (expansion ledger still 27,000).
