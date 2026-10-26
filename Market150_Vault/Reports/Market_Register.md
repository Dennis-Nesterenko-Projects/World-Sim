# Market register (day-end state, per town per good)

Supply/demand are daily flows (units/day). Backlog is
unfilled demand carried forward, not inventory. Clearing
is the day's computed price ($/unit); None means no
supply and no demand that day.

| Town | Good | Supply | Demand | Balance | Clearing | Backlog | Backlog mean age |
|---|---|---|---|---|---|---|---|
| Harrowfield | cloth | 54.9 | 60.0 | -5.1 | 15.11 | 4929.4 | 40.6 |
| Harrowfield | food | 266.1 | 600.0 | -333.9 | 7.89 | 76131.8 | 62.9 |
| Harrowfield | fuel | 0.0 | 180.0 | -180.0 | 10.0 | 27000.0 | 74.5 |
| Harrowfield | furniture | 31.9 | 30.0 | 1.9 | 16.59 | 2163.8 | 35.6 |
| Harrowfield | housing_material | 114.1 | 120.0 | -5.9 | 16.98 | 10884.5 | 44.9 |
| Harrowfield | lumber | 117.7 | 146.0 | -28.3 | 7.94 | 3473.9 | 12.1 |
| Harrowfield | medicine | 31.9 | 30.0 | 1.9 | 18.66 | 1835.9 | 30.1 |
| Harrowfield | metal | 0.0 | 116.8 | -116.8 | 16.0 | 8379.7 | 37.2 |
| Harrowfield | tools | 59.7 | 60.0 | -0.3 | 25.98 | 4085.9 | 33.5 |
| Ironbridge | cloth | 51.5 | 120.0 | -68.5 | 18.45 | 14058.8 | 58.1 |
| Ironbridge | food | 75.4 | 1200.0 | -1124.6 | 9.0 | 174233.8 | 72.1 |
| Ironbridge | fuel | 0.0 | 360.0 | -360.0 | 10.0 | 50612.3 | 69.8 |
| Ironbridge | furniture | 34.0 | 60.0 | -26.0 | 19.98 | 6346.3 | 52.4 |
| Ironbridge | housing_material | 146.1 | 240.0 | -93.9 | 19.64 | 23477.8 | 48.4 |
| Ironbridge | lumber | 86.2 | 180.1 | -94.0 | 9.05 | 8337.0 | 22.4 |
| Ironbridge | medicine | 43.3 | 60.0 | -16.7 | 21.08 | 5593.4 | 46.1 |
| Ironbridge | metal | 0.0 | 178.2 | -178.2 | 16.0 | 8661.8 | 23.0 |
| Ironbridge | tools | 105.2 | 120.0 | -14.8 | 27.35 | 9144.4 | 37.6 |
| Lakeside | cloth | 62.5 | 90.0 | -27.5 | 16.62 | 9140.7 | 50.3 |
| Lakeside | food | 221.2 | 900.0 | -678.8 | 8.47 | 123732.4 | 68.2 |
| Lakeside | fuel | 0.0 | 270.0 | -270.0 | 10.0 | 40381.1 | 74.3 |
| Lakeside | furniture | 43.0 | 45.0 | -2.0 | 16.91 | 4113.7 | 45.2 |
| Lakeside | housing_material | 160.1 | 180.0 | -19.9 | 17.44 | 18104.5 | 49.8 |
| Lakeside | lumber | 140.5 | 203.0 | -62.5 | 8.32 | 4005.1 | 9.5 |
| Lakeside | medicine | 43.9 | 45.0 | -1.1 | 18.83 | 3588.4 | 39.4 |
| Lakeside | metal | 0.0 | 170.3 | -170.3 | 16.0 | 9903.6 | 30.7 |
| Lakeside | tools | 90.3 | 90.0 | 0.3 | 25.86 | 7005.9 | 38.4 |

## Trailing-30 window at run end

| Town | Good | Unmet days | Surplus days | Mean unfilled | Mean demand |
|---|---|---|---|---|---|
| Ironbridge | food | 30 | 0 | 1121.4 | 1200.0 |
| Ironbridge | fuel | 30 | 0 | 335.1 | 360.0 |
| Ironbridge | medicine | 30 | 0 | 14.9 | 60.0 |
| Ironbridge | cloth | 30 | 0 | 66.4 | 120.0 |
| Ironbridge | furniture | 30 | 0 | 24.6 | 60.0 |
| Ironbridge | metal | 30 | 0 | 144.0 | 185.7 |
| Ironbridge | lumber | 30 | 0 | 97.9 | 187.7 |
| Ironbridge | tools | 30 | 0 | 10.4 | 120.0 |
| Ironbridge | housing_material | 30 | 0 | 87.8 | 240.0 |
| Lakeside | food | 30 | 0 | 689.4 | 900.0 |
| Lakeside | fuel | 30 | 0 | 266.4 | 270.0 |
| Lakeside | medicine | 30 | 0 | 1.2 | 45.0 |
| Lakeside | cloth | 30 | 0 | 27.7 | 90.0 |
| Lakeside | furniture | 30 | 0 | 2.2 | 45.0 |
| Lakeside | metal | 30 | 0 | 160.0 | 167.7 |
| Lakeside | lumber | 30 | 0 | 65.4 | 198.2 |
| Lakeside | tools | 17 | 13 | 0.4 | 90.0 |
| Lakeside | housing_material | 30 | 0 | 24.6 | 180.0 |
| Harrowfield | food | 30 | 0 | 341.9 | 600.0 |
| Harrowfield | fuel | 30 | 0 | 180.0 | 180.0 |
| Harrowfield | medicine | 0 | 30 | 0.0 | 30.0 |
| Harrowfield | cloth | 30 | 0 | 4.4 | 60.0 |
| Harrowfield | furniture | 0 | 30 | 0.0 | 30.0 |
| Harrowfield | metal | 30 | 0 | 115.2 | 118.2 |
| Harrowfield | lumber | 30 | 0 | 32.2 | 147.8 |
| Harrowfield | tools | 9 | 21 | 0.1 | 60.0 |
| Harrowfield | housing_material | 30 | 0 | 4.5 | 120.0 |
