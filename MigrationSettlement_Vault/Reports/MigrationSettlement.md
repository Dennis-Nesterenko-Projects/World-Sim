# Migration + settlement backbone -- design, rules, and per-module reach

Full design is in the header of vespera/migration_settlement.py and in vespera/expansion.py (rank 1).

## Rank 1 decisions

- Replenishment source: origin-town vacant housing stock (day-1 vacancy + units freed by migration + units built by the housing layer into vacant).  Rate: 0.2% of vacant units per origin per day, capped at that origin's day-1 rental ceiling (15% of households).  This creates NO persons: rental_pop is a housing-stock category, and every migrant is still subtracted from origin-remaining population (with a new remaining-population guard so migration can never take more people than remain in an origin).
- Closure rule: settlement government treasury below -$5,000 for 30 consecutive days, and the settlement is not a county seat.  On closure, population returns to origins by net migrant share, enterprises close, negative treasury is written off (recorded), positive treasury is recorded as closed surplus (neither transferred to the backbone).
- Merger rule: population below 400 for 30 consecutive days while another operating settlement in the same county has population above 1,000.  Population, net migrant shares, treasury and operating enterprises move to the host; the host's treasury identity carries the transfer as gov_merged_total.
- Brake preserved: youngest operating settlement >= 1,000 AND >= 400 rental migrants available, growth-triggered starts only; held-not-empty preserved.  Replenishment does not weaken the brake: it only lets fuel rebuild so daily migration and held candidates can resume.

## Rank 2 per-module reach

- Courts: IN-RUN via this wrapper (settlement court + security hook + court register).  Base courts.py loops still iterate TOWNS only (dispute/court formation are backbone-registry keyed).
- Services: IN TESTS + gated in-run (backbone thresholds; 0 operating at 75 days).  Base services.py still iterates TOWNS only (hiring draws on backbone labour ledgers).
- Communication: IN-RUN via this wrapper (settlement telecom node + delay readout).  Base communication.py still iterates TOWNS only (node companies are registry companies, signals are town-keyed).
- Media: IN TESTS + viability-gated in-run (0 operating at 75 days).  Base media.py still iterates TOWNS only (audience from TOWN_POPULATION, advertisers from the registry, faction write town-keyed).
- Companies (utilities/waste): IN-RUN via this wrapper (settlement utilities + garbage uncollected as hauling demand index).  Base companies.py still iterates TOWNS only (utility companies are registry companies, staff from backbone labour pools, premises from backbone materials).
- Corruption: IN-RUN via this wrapper (settlement decisions with county authority, real sanctions and fine revenue).  Base corruption.py still iterates TOWNS only (authority governments are town/county ids, payers are registry companies, permits/utilities are backbone-only).
- Transport: IN-RUN via pre-existing expansion link enterprises (not duplicated here).  Base transport.py still iterates TOWNS only (companies are registry companies, travellers are town-keyed).
- Governments county coverage: IN-RUN as a read layer (settlement county/state/country mapping, county promotion at the unchanged 2,000 threshold, real treasury/grievance/trust reads).  Base governments.py county maps still cover only the 3 backbone towns (COUNTY_TOWNS is backbone geography).
- Already reaching settlements before this package (not duplicated): security forces, health, education, emergency, infrastructure, religion, safety net, environment, innovation, individualisation (all use places()).

## What was NOT built, stated plainly

- No town-agnostic refactor of backbone ledgers (cw.ledgers, gov county maps, registry town lookups remain backbone-only).
- No settlement population-decline mechanism, so closure/merger are forced-test-only in-run (0 at 75 days, and expected 0 until a decline mechanism exists).
- No settlement labour pool, so settlement facility staff are counts, not pool hires.
- No backbone corporate tax on settlement facilities, no backbone faction-influence write from settlement media, no backbone signal/tech-tree feed from settlement telecom.
- No second transport company for settlements (link enterprises already carry the traffic).
