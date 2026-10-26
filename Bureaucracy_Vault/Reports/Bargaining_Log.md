# Bargaining Log -- packages, breakdowns, unilateral actions

Run: 75 days, seed 20261024.

## Packages (agreed whole, enacted whole, package_id traceable)
- pkg_001 at country_valdris: package, agreed day 30, enacted day 39: safety_standard_floor 0.1 -> 0.2; staff_target 2.0 -> 3.0; subsidy_threshold 0.65 -> 0.55; base_tax_rate 0.05 -> 0.03.
- pkg_002 at state_central_province: package, agreed day 31, enacted day 36: building_code 0.1 -> 0.2; staff_target 2.0 -> 3.0.
- pkg_003 at county_northfield: package, agreed day 32, enacted day 37: road_policy 1.0 -> 1.2; sheriff_policy 1.0 -> 1.2; staff_target 2.0 -> 3.0.
- pkg_004 at county_southport: package, agreed day 33, enacted day 37: road_policy 1.0 -> 1.2; sheriff_policy 1.0 -> 1.2.
- pkg_005 at town_ironbridge: package, agreed day 34, enacted day 39: local_fee 0.01 -> 0.005; staff_target 2.0 -> 3.0.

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
