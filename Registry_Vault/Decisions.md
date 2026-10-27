# Country-registry build — decisions and deviations (D8 step 10)

Base: `5fb3661` (transport leg, D8 step 9). Spec:
`~/workspace/your_files/vespera-design-country-registry.md` (733 lines).
Merged code governs over the design where they conflict. Every
deviation below names its reason. Nothing here changes the
completed 10-year run.

## Phase 1 — Valdris-only refactor (GATED, 0 diffs)

- No `(country, town)` re-keying, per the brief: globally unique
  town names and county ids enforced at `add_country` (raising on
  collision); bare town keys keep working; country attribution is
  a lookup (`vespera/country_registry.py`).
- Central-bank / exchange "one instance per country" could not be
  stacked wrappers (that would double-step the chain). Implemented
  as per-country components inside the single wrapper
  (`cb_by_country` / `dif_by_country` / `exchanges_by_country`,
  legacy attrs as Valdris aliases).
- `route_permit` national branch kept the legacy
  `country_valdris` default only for applications naming no towns
  (phase 1, Valdris-only identical). Cross-country refusal and
  country scoping landed in phase 2.
- Gate result (re-run after ALL phase-2 edits, final vault
  `Registry_Vault_Gate4/`; `Gate3` passed identically before the
  legacy-rule fixes in (13)): 0 diffs vs the freshly re-run
  pre-refactor baseline (`/tmp/reg_pre2.json`, ephemeral probe),
  ops 148, capital $34,585.93, demographics 27,018.79, settlements
  1/964.0, bail 44/15, prison 4 = 4, validate passed gaps [].

## Phase 2 — Aldenmark entry + smoke run

Second entry: `vespera/aldenmark_gen.py`,
`generate_aldenmark_entry(seed=20261024)`, deterministic md5-stream
draws (never `hash()`, never set iteration). Towns Aldenmark City
10,252.56 + Eastmarch 9,115.28 = 19,367.84 (~19k, D2); 1 province,
1 county; 1995 tech; same 7 goods / 9 transforms; generator-drawn
resources (neither town vector equals any Valdris town vector);
route Aldenmark City–Eastmarch 87.0 km, abstract 2.0. Holders
syllable-generated with collision redraw. Treasury starts, tax
rates, gov split = shared structural values (same as Valdris).
Flag: `TransportLegWorld(countries=[...])`, default Valdris-only
legacy; smoke run via `run_registry.py --aldenmark` (vault
`Registry_Vault_Smoke/`, ZERO scenario events).

### Deviations and limitations (each with its reason)

1. **Exchange buyer filter first broke the Valdris-only gate —
   FIXED.** The phase-2 domestic-only filter excluded buyers
   whose town no registry entry claims (settlement-town companies
   and town-less region companies), and the trade rotation
   `(day + full_idx) % len(eligible)` then picked different
   buyers, shifting money flows (first gate re-run: 23 diffs,
   capital +$1,417.30, bail posted 15 → 18). Fix, not tuning:
   `_town_country()` resolves registry town → settlement map
   (published on cw by ExpansionWorld every step) → `""` legacy
   region companies map to Valdris (they predate the registry and
   traded as Valdris-economy entities) → anything else stays
   unattributed and excluded. Gate re-run after the fix: 0 diffs.
2. **Single global wage signal, not per-country bands.** Clearing
   iterates union construction ledgers (all 5 towns feed the one
   pool-weighted signal); blended wages publish per town
   (daily publish fixed to append cw towns missing from
   `places()`, which lists backbone towns + settlements only —
   Aldenmark towns previously fell back to a world mean). The
   design §4 phrase "country-scoped ledger iteration" is met as
   "every country's ledgers are iterated, none dropped", not as
   separate per-country bands. Per-country bands are future work.
3. **Growth settlements form in Valdris only.** The growth flag is
   world-global (`towns_capital._growth_ready` reads global
   demographics totals), so growth-triggered candidates keep
   Valdris origins. Per-country growth flags + per-country growth
   settlements are future work. Consequence, measured: Aldenmark
   settlements 0 in 75 days (evidenced zero with cause), and the
   global flag makes Aldenmark births/deaths shift Valdris
   settlement timing (two-country run: 2 Valdris settlements,
   1192 + 496, vs 1 at 964 Valdris-only). Pressure-triggered
   candidates ARE same-country filtered (origins filtered to the
   dominant town's country; county/state from the registry).
4. **Aldenmark exchange charters nowhere in 75 days (evidenced
   zero with cause).** Charter requires town trust ≥ 0.50;
   Aldenmark City trust is 0.05 (trust builds via faction
   influence; Aldenmark has no factions by D3, none at start).
   No threshold was lowered to force formation — that would be
   tuning. Aldenmark listings/trades still occur (2/7) because the
   trading round runs pre-charter, as in Valdris. The charter
   trust gate for faction-less countries is a design decision for
   the border-core build (faction emergence raising trust, or a
   faction-less charter path).
5. **Aldenmark banks 0 operating in 75 days (evidenced zero).**
   Same structural cause family as (4): bank formation needs
   operating courts, charter permits, and trust/influence
   conditions Valdris meets by day 56 and Aldenmark has not met
   by day 75. No condition was relaxed.
6. **Construction materials + capital are SHARED GLOBAL pools —
   smoke criterion NOT fully met (honest partial).** 
   `UnifiedConstructionWorld.materials_stock` and `.capital` are
   pre-existing single globals, NOT in the brief's per-country
   list (treasuries, central bank, exchange, labour, markets,
   queues, cohorts, tax rates, tariff slot). In two-country mode
   Aldenmark sites consume Valdris-produced materials and global
   capital with no trade mechanism, and Valdris completions fall
   148 → 27 (two-country ops 43 = Valdris 27 + Aldenmark 16;
   construction started/opened/stalled 164/70/5872 vs Valdris-only
   183/160/2780; sites remaining 96 vs 24). Per-country
   construction pools are queued work for the next build; they
   need a seed-split rule (full seed per country vs split by
   population or other), which is a design decision, not
   something to invent silently here. All brief-listed channels
   show zero leakage (see smoke report).
7. **Migrant-pool scoping statement.** Migrant pools are per-town
   by construction (`migrants_by_origin` keyed by town, fuel drawn
   per origin town's rental stock and remaining population, never
   from a global person pool). The reported
   `_available_rental_migrants` total is a world total over union
   towns (reporting only). Because formation is Valdris-only for
   growth (3) and same-country filtered for pressure, no migrant
   ever crosses countries in this build. Per-country pool
   reporting is future work.
8. **Wage-signal cross-effect (documented, not fixed).** The single
   global wage signal (2) and the global growth flag (3) mean
   Aldenmark labour/demographics shift Valdris wages and
   settlement timing. This is shared-signal influence, not money
   leakage (no treasury, tax, fee, trade, shipment, staff, or
   cohort money crosses countries — all those identities hold per
   country at $0.00 / gaps []).
9. **Bargaining rounds advance but do not bargain for
   non-Valdris governments.** Factions exist only for Valdris (D3:
   Aldenmark factions emergent, none at start), so
   `_bargaining_round` early-returns for non-Valdris governments
   (round day advances; queues still execute via
   `_decide_routed`). Each new government still gets its own
   0% un-bargainable `tariff_schedule` slot.
10. **Route-permit national applications naming no towns keep the
    legacy `country_valdris` default.** Documented in phase 1 and
    kept: attributing an unattributed national application to a
    country would be guessing. Border core must attribute them.
11. **Duplicate `towns_in_order` removed.** `country_registry.py`
    carried two defs of the same method (the later, documented one
    governed). Removed the dead earlier def and added
    `entries_in_order()` (used by the demographics partition and
    the smoke runner). No behavior change: the removed def was
    already overridden.
13. **Valdris legacy attrs stay authoritative for Valdris
    (found by 2 suite failures, fixed, gate re-proved).** The
    per-country dicts initially shadowed the plain attrs, so two
    old tests failed: `CentralBankWorld.policy_rate_value`
    assigned directly no longer priced CB loans (interest came
    out at the 0.03 baseline instead of the assigned 0.06), and
    `GovernmentsWorld.subsidy_active` assigned directly no longer
    moved grievance (0.855 instead of base + 0.055). Fix: for
    Valdris, `_policy_for` reads `policy_rate_value` and
    `town_grievance` reads `subsidy_active` /
    `state_service_factor`; other countries read their dicts.
    Live-run writers (`_update_policy` Valdris branch,
    `_fiscal_step_country` sync) write both, so live runs agree
    either way — proved by Gate4 still passing 0 diffs.
14. **Region-level companies are not a country.** Four pre-existing
    town-less companies (Meridian Cardboard Supply, Meridian
    Spring Works, Meridian Packaging Company, Meridian
    Distribution) report under `region_companies` in smoke
    evidence, never as unclaimed and never as a country.

## Smoke acceptance (vault `Registry_Vault_Smoke/`)

- Joint validate passed, gaps [] (includes per-country staff
  partition, per-country demographics + expansion conservation,
  per-country central-bank ledger partition).
- Per-country gov identity gaps $0.000000 (both countries).
- Cross-country shipments 0; unclaimed-town entities none.
- Formation per country: Valdris 110 companies / 20 families /
  1 bank / 7 listings / 225 trades / 2 settlements / 54
  shipments; Aldenmark 31 companies / 5 families / 0 banks (5) /
  2 listings / 7 trades / 0 settlements (3) / 0 shipments.
- Policy rates: Valdris 0.12, Aldenmark 0.0335… (partitioned inputs
  working). CB reserves Valdris $20,000.29 / Aldenmark $20,000.00;
  DIF Valdris $2.88 / Aldenmark $0.00. Construction capital
  (global pool) $84,401.50; operations Valdris 27 / Aldenmark 16.
- Determinism: PYTHONHASHSEED 0 vs 42 identical (two-country
  figures). Checkpoint/resume: day-30 checkpoint → resume to 75,
  0 diffs (vault `Registry_Vault_Smoke_ResumeProof/`). This
  resolves design §7 "checkpoint v1 with a registry object": the
  registry pickles and resumes exactly.
- Trade volume, tariffs, FX, migration: explicitly NOT smoke
  criteria (not built). No FX, customs, tariffs, crossings,
  migration, diplomacy, smuggling, conflict, preset country list,
  step-order change, new goods/resources/transforms, or
  retroactive change to the 10-year run was built.

## Design §7 ungrounded items — disposition

- Settlement registry exposability: RESOLVED via the cw
  `settlement_country` map (see 1).
- Trio-scale route-demand volumes: still open (needs trio scale).
- Aldenmark names/resources/populations: generator outputs,
  recorded in `Registry_Vault_Smoke/smoke.json` inputs (entry
  values) — measured, not invented.
- Checkpoint v1 with a registry object: RESOLVED (resume proof,
  0 diffs).
- Cross-country float summation order: no cross-country float sum
  exists (all identities partitioned); global checks sum union
  towns in registry order.
- GT pilot profile ↔ entry mapping: still open (pilot work).
- `set_policy_rate` readers: per-country (`country="valdris"`
  default); CB resets every registered country's rate to baseline
  at init.
- Second distance system readers: partially resolved — vehicles
  registry lookup unifies leg freight km and vehicle road km for
  registry towns; non-registry pairs still use the md5 fallback by
  design.
- Company-id uniqueness across countries: company ids come from
  one shared registry counter (`company_####` sequence), so no
  cross-country collision is possible; town attribution is
  separate from identity.
- Migrant-pool scoping: see (7).
