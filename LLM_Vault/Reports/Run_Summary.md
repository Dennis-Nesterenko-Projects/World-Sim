# LLM seam run summary (20 days)

Product: Meridian Field Lantern. Spring Maker halted days 5-6. Assembly quota 55 lanterns/day at baseline.

## The seam (vespera/agents/llm_seam.py)

- ONE actor: Director Selma Vance, Assembly Plant Director (actor_director_assembly). One decision type: director_decision.
- Available actions only: concede, negotiate, refuse, replace, deploy_police, deploy_military.
- Context allow-list: actor, own node (assembly inventory only), own company cash, assembly workforce, demanding/displaced group, its demand, displaced summary, security threat level only. No other node's inventory, no other company's cash, no global chain state.
- Bounds: at most 3 effects; quota [35, 55] (negotiate [45, 55]); wage multiplier [1.00, 1.30] (negotiate [1.00, 1.15]); rehire/replace count [0, 45]; deployment police $5,000 / military $20,000, budget-checked; refuse = no effects; effects must use target_value, must be in-scope, and must be allowed for the action.
- Any violation is rejected IN FULL and the rule-based fallback is used instead; no rejected effect is applied.

## Seam decisions in this run

- Day 11: SEAM DECISION: actor Director Selma Vance, Assembly Plant Director; gateway MockGateway(pragmatic), model_id mock_pragmatic (scripted stand-in, NOT a model); model adapter configured: False (no endpoint/credential/transport, fail-closed, no external call); action negotiate; validation errors: none; effects applied: {'quota': 48.0, 'wage_multiplier': 1.12, 'rehire_count': 20.0}; rehired 20 displaced workers; new quota 48, wage multiplier 1.12; context keys: ['actor', 'company', 'constraints', 'demand', 'displaced', 'group', 'own_node', 'security', 'workforce']; packet contains no node_steel/node_store/co_steel (allow-list only)
- Day 16: GARBAGE TEST DECISION (not a real decision): gateway GarbageGateway, model_id garbage_test; rejected: True; errors: ['too many expected effects: 4 > 3', 'effect 0: wage_multiplier 2.5 outside [1.0, 1.3] for concede', 'effect 1: quota 10.0 outside [35.0, 55.0] for concede', 'effect 2: rehire_count 99.0 outside [0, 45.0]', "effect 3: entity node_steel is outside the actor's scope", "effect 3: ('node_steel', 'production', 'quota') is not allowed for action concede"]; fallback applied: refuse with effects []; NO garbage effect was applied to state.

## Conflict arc (pre-seam, rule-based)

- Day 7: Group formed: Assembly Labourers — Quota Push, Shortage — Ironbridge
- Day 7: Demand made: total $15,405
- Day 7: Demand decided (pre-seam): refuse
- Day 9: Escalated to STRIKE
- Day 10: After strike: replace
- Day 10: Replacement: hired 32 of 45, vacant 13, cost $14,400

## Security arc

- Day 10: Insurgent FORMED by threshold rule: Displaced Assembly Labourers — Quota Push, Shortage — Ironbridge — Displaced — Ironbridge (10 members, capability 10.4, effective 14.2)
- Day 11: Abstract disruption by insurgent: effective capability 14.2 > patrol 9.0; assembly output multiplier x0.75 today (simulation effect only, no method detail)
- Day 11: Response decided for tomorrow: ARREST by Ironbridge Police
- Day 12: ARREST by Ironbridge Police: capability 12.0 -> 6.9, resentment +0.06, town +0.06, loyalty ->0.88, cost $5,000
- Day 12: Abstract disruption by insurgent: effective capability 9.4 > patrol 8.8; assembly output multiplier x0.75 today (simulation effect only, no method detail)
- Day 12: Response decided for tomorrow: MILITARY by Valdris Army Detachment
- Day 13: MILITARY by Valdris Army Detachment: capability 8.4 -> 2.7, resentment +0.14, town +0.14, loyalty ->0.92, cost $20,000
- Day 13: Lone actor FORMED after suppression: Lone actor — Ironbridge — displaced, quota push, shortage
- Day 14: Abstract disruption by lone_actor: effective capability 12.8 > patrol 8.8; assembly output multiplier x0.90 today (simulation effect only, no method detail)
- Day 14: Response decided for tomorrow: ARREST by Ironbridge Police
- Day 15: ARREST by Ironbridge Police: capability 12.8 -> 8.3, resentment +0.05, town +0.05, loyalty ->0.86, cost $5,000
- Day 15: Lone actor detained/removed

| Day | Assembly output | Store stock | Store price | Insurgent size | Lone |
|----:|----------------:|------------:|------------:|---------------:|-----:|
| 1 | 55 | 70 | $110 | (see daily reports) | (see daily reports) |
| 2 | 55 | 26 | $124 | (see daily reports) | (see daily reports) |
| 3 | 55 | 46 | $110 | (see daily reports) | (see daily reports) |
| 4 | 55 | 56 | $110 | (see daily reports) | (see daily reports) |
| 5 | 55 | 50 | $110 | (see daily reports) | (see daily reports) |
| 6 | 25 | 50 | $110 | (see daily reports) | (see daily reports) |
| 7 | 0 | 50 | $110 | (see daily reports) | (see daily reports) |
| 8 | 37 | 50 | $110 | (see daily reports) | (see daily reports) |
| 9 | 35 | 50 | $110 | (see daily reports) | (see daily reports) |
| 10 | 2 | 17 | $144 | (see daily reports) | (see daily reports) |
| 11 | 24 | 16 | $145 | (see daily reports) | (see daily reports) |
| 12 | 40 | 15 | $149 | (see daily reports) | (see daily reports) |
| 13 | 55 | 0 | $197 | (see daily reports) | (see daily reports) |
| 14 | 50 | 0 | $187 | (see daily reports) | (see daily reports) |
| 15 | 55 | 7 | $165 | (see daily reports) | (see daily reports) |
| 16 | 55 | 21 | $135 | (see daily reports) | (see daily reports) |
| 17 | 55 | 26 | $123 | (see daily reports) | (see daily reports) |
| 18 | 55 | 31 | $110 | (see daily reports) | (see daily reports) |
| 19 | 55 | 36 | $110 | (see daily reports) | (see daily reports) |
| 20 | 55 | 41 | $110 | (see daily reports) | (see daily reports) |

## End state (day 20)

- Assembly output day 20: 55 vs quota 48 (baseline quota 55)
- Assembly company cash day 20: $469,102
- Store stock day 20: 41, price $110
- Displaced group: Displaced Assembly Labourers — Quota Push, Shortage — Ironbridge, 25 members, grievance 0.24, resentment 0.82, effective grievance 0.65
- Town grievance index: 0.38
- Insurgent: Displaced Assembly Labourers — Quota Push, Shortage — Ironbridge — Displaced — Ironbridge, size 3.3, acts 2
- Lone actor: none active, acts 1
- Police loyalty 0.86, budget $90,000; Army loyalty 0.92, budget $480,000

## Comparison with the stubborn-manager baseline

In the demands/security runs, the same crisis with a stubborn manager (0.95) who never negotiates after replacement ends with output 41 vs quota 55, displaced resentment 0.80 and town grievance 0.40 at day 24 (security run). The seam run above differs only by the day-11 negotiated rehire (and its wage/quota effects) plus the same security responses; compare its day-20 output, displaced size/resentment, and town grievance with those baseline figures. Any difference is the seam decision's consequence, not a scripted outcome, because production, inventory, transport, and security after day 11 are all computed by the same chain/conflict/security rules.

Entities in vault at setup: 46 (plus emergent/displaced/radical groups written only after they form). Entity notes rewritten across the run (changed only): 397 vs 920 for a full rewrite every day.

Not built in this milestone: NO real LLM call (the gateway in this run is a scripted mock stand-in, model_id mock_pragmatic; the model-adapter slot is unconfigured and fails closed); NO provider or key was chosen, supplied, or embedded; NO voting system; NO full official/HOA behaviour (political spillover is scores only); NO benefit for displaced workers. Disruptive acts are abstract simulation effects only (output multiplier for a day); no real-world method detail is modelled or described.

How Dennis would plug in a real cheap model later: choose a model/provider, supply its endpoint and credential through Muse's secure credential flow (never in chat, never in a file in this repo), pass ModelAdapterConfig(endpoint=..., credential_ref='secure-vault:<id>') plus a transport callable owned by the calling application, and keep validate_seam_response in front of every response. A model that returns garbage or out-of-bounds effects will be rejected in full and fall back to the rule-based decision, exactly as the day-16 garbage test demonstrates.
