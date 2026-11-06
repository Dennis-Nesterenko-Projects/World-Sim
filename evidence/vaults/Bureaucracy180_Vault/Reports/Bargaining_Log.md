# Bargaining Log -- packages, breakdowns, unilateral actions

Run: 180 days, seed 20261024.

## Packages (agreed whole, enacted whole, package_id traceable)
- pkg_001 at country_valdris: package, agreed day 30, enacted day 39: safety_standard_floor 0.1 -> 0.2; staff_target 2.0 -> 3.0; subsidy_threshold 0.65 -> 0.55; base_tax_rate 0.05 -> 0.03.
- pkg_002 at state_central_province: package, agreed day 31, enacted day 36: building_code 0.1 -> 0.2; staff_target 2.0 -> 3.0.
- pkg_003 at county_northfield: package, agreed day 32, enacted day 37: road_policy 1.0 -> 1.2; sheriff_policy 1.0 -> 1.2; staff_target 2.0 -> 3.0.
- pkg_004 at county_southport: package, agreed day 33, enacted day 37: road_policy 1.0 -> 1.2; sheriff_policy 1.0 -> 1.2.
- pkg_005 at town_ironbridge: package, agreed day 34, enacted day 39: local_fee 0.01 -> 0.005; staff_target 2.0 -> 3.0.
- pkg_006 at country_valdris: UNILATERAL, agreed day 150, enacted day 152: safety_standard_floor 0.2 -> 0.3.
- pkg_007 at state_central_province: UNILATERAL, agreed day 151, enacted day 153: building_code 0.2 -> 0.3.

## Rounds that produced no package
- Day 35 at town_lakeside: round skipped, authority frozen (D16: a frozen holder signs nothing).
- Day 36 at town_harrowfield: round skipped, authority frozen (D16: a frozen holder signs nothing).
- Day 60 at country_valdris: round_no_pair -- candidates but no cross-policy pair; no cost, next round in 30 days.
- Day 61 at state_central_province: round_no_pair -- candidates but no cross-policy pair; no cost, next round in 30 days.
- Day 62 at county_northfield: round skipped, authority frozen (D16: a frozen holder signs nothing).
- Day 63 at county_southport: round skipped, authority frozen (D16: a frozen holder signs nothing).
- Day 64 at town_ironbridge: round skipped, authority frozen (D16: a frozen holder signs nothing).
- Day 65 at town_lakeside: round skipped, authority frozen (D16: a frozen holder signs nothing).
- Day 66 at town_harrowfield: round skipped, authority frozen (D16: a frozen holder signs nothing).
- Day 90 at country_valdris: round_no_pair -- candidates but no cross-policy pair; no cost, next round in 30 days.
- Day 91 at state_central_province: round_no_pair -- candidates but no cross-policy pair; no cost, next round in 30 days.
- Day 92 at county_northfield: round skipped, authority frozen (D16: a frozen holder signs nothing).
- Day 93 at county_southport: round skipped, authority frozen (D16: a frozen holder signs nothing).
- Day 94 at town_ironbridge: round skipped, authority frozen (D16: a frozen holder signs nothing).
- Day 95 at town_lakeside: round skipped, authority frozen (D16: a frozen holder signs nothing).
- Day 96 at town_harrowfield: round skipped, authority frozen (D16: a frozen holder signs nothing).
- Day 120 at country_valdris: round_no_pair -- candidates but no cross-policy pair; no cost, next round in 30 days.
- Day 121 at state_central_province: round_no_pair -- candidates but no cross-policy pair; no cost, next round in 30 days.
- Day 122 at county_northfield: round skipped, authority frozen (D16: a frozen holder signs nothing).
- Day 123 at county_southport: round skipped, authority frozen (D16: a frozen holder signs nothing).
- Day 124 at town_ironbridge: round skipped, authority frozen (D16: a frozen holder signs nothing).
- Day 125 at town_lakeside: round skipped, authority frozen (D16: a frozen holder signs nothing).
- Day 126 at town_harrowfield: round skipped, authority frozen (D16: a frozen holder signs nothing).
- Day 150 at country_valdris: BREAKDOWN -- holder approval -0.02, largest loser faction_industrial influence +0.005; next round in 60 days.
- Day 151 at state_central_province: BREAKDOWN -- holder approval -0.02, largest loser faction_industrial influence +0.005; next round in 60 days.
- Day 152 at county_northfield: round skipped, authority frozen (D16: a frozen holder signs nothing).
- Day 153 at county_southport: round skipped, authority frozen (D16: a frozen holder signs nothing).
- Day 154 at town_ironbridge: BREAKDOWN -- holder approval -0.02, largest loser faction_industrial influence +0.005; next round in 60 days.
- Day 155 at town_lakeside: round skipped, authority frozen (D16: a frozen holder signs nothing).
- Day 156 at town_harrowfield: round skipped, authority frozen (D16: a frozen holder signs nothing).

## Policy changes (package_id links each change to its deal)
- Day 4: state env_standard 0.1 -> 0.25 (package None; trigger: Green Accord influence 0.22 >= 0.2).
- Day 36: state building_code 0.1 -> 0.2 (package pkg_002; trigger: package pkg_002 enacted).
- Day 37: county road_policy 1.0 -> 1.2 (package pkg_003; trigger: package pkg_003 enacted).
- Day 37: county sheriff_policy 1.0 -> 1.2 (package pkg_003; trigger: package pkg_003 enacted).
- Day 37: county road_policy 1.0 -> 1.2 (package pkg_004; trigger: package pkg_004 enacted).
- Day 37: county sheriff_policy 1.0 -> 1.2 (package pkg_004; trigger: package pkg_004 enacted).
- Day 39: country safety_standard_floor 0.1 -> 0.2 (package pkg_001; trigger: package pkg_001 enacted).
- Day 39: country subsidy_threshold 0.65 -> 0.55 (package pkg_001; trigger: package pkg_001 enacted).
- Day 39: country base_tax_rate 0.05 -> 0.03 (package pkg_001; trigger: package pkg_001 enacted).
- Day 39: town local_fee 0.01 -> 0.005 (package pkg_005; trigger: package pkg_005 enacted).
- Day 94: state env_standard 0.25 -> 0.4 (package None; trigger: Green Accord influence 1.00 >= 0.35).
- Day 152: country safety_standard_floor 0.2 -> 0.3 (package pkg_006; trigger: package pkg_006 enacted (unilateral)).
- Day 153: state building_code 0.2 -> 0.3 (package pkg_007; trigger: package pkg_007 enacted (unilateral)).
