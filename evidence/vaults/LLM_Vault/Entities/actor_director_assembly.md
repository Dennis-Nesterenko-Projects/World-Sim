# Director Selma Vance, Assembly Plant Director

- Entity: `actor_director_assembly`
- Role: Assembly Plant director (the seam's ONE actor)
- Node: [[node_assembly]]; company: [[co_assembly]]
- Available actions only: concede, negotiate, refuse, replace, deploy_police, deploy_military
- Context allow-list: own node, own company cash, assembly workforce, demanding/displaced group, its demand, and a security threat level only. No other node's inventory, no other company's cash, no global chain state.
- Bounds: at most 3 effects; quota [35, 55] (negotiate [45, 55]); wage multiplier [1.00, 1.30] (negotiate [1.00, 1.15]); rehire/replace count [0, 45]; deployment police $5,000 / military $20,000, budget-checked; refuse = no effects.
