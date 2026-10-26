# Market register (day-end state, per town per good)

Supply/demand are daily flows (units/day). Backlog is
unfilled demand carried forward, not inventory. Clearing
is the day's computed price ($/unit); None means no
supply and no demand that day.

| Town | Good | Supply | Demand | Balance | Clearing | Backlog | Backlog mean age |
|---|---|---|---|---|---|---|---|
| Harrowfield | cloth | 24.3 | 60.0 | -35.7 | 18.63 | 4219.1 | 34.7 |
| Harrowfield | food | 40.7 | 600.0 | -559.3 | 8.99 | 44550.9 | 36.6 |
| Harrowfield | fuel | 0.0 | 180.0 | -180.0 | 10.0 | 13500.0 | 37.0 |
| Harrowfield | furniture | 11.2 | 30.0 | -18.8 | 21.52 | 2069.7 | 34.0 |
| Harrowfield | housing_material | 29.6 | 120.0 | -90.4 | 22.53 | 8557.0 | 35.2 |
| Harrowfield | lumber | 26.0 | 40.8 | -14.8 | 8.51 | 434.5 | 5.2 |
| Harrowfield | medicine | 25.4 | 30.0 | -4.6 | 19.97 | 1978.3 | 32.5 |
| Harrowfield | metal | 0.0 | 53.3 | -53.3 | 16.0 | 773.8 | 8.6 |
| Harrowfield | tools | 38.4 | 60.0 | -21.6 | 30.28 | 3947.7 | 32.4 |
| Ironbridge | cloth | 25.7 | 120.0 | -94.3 | 19.91 | 8778.0 | 36.1 |
| Ironbridge | food | 43.3 | 1200.0 | -1156.7 | 9.08 | 89686.8 | 36.9 |
| Ironbridge | fuel | 30.2 | 360.0 | -329.8 | 7.44 | 26744.9 | 36.6 |
| Ironbridge | furniture | 24.1 | 60.0 | -35.9 | 21.3 | 4304.6 | 35.4 |
| Ironbridge | housing_material | 97.8 | 240.0 | -142.2 | 21.19 | 16101.8 | 33.0 |
| Ironbridge | lumber | 53.6 | 121.9 | -68.2 | 9.18 | 1519.6 | 7.5 |
| Ironbridge | medicine | 28.6 | 60.0 | -31.4 | 23.25 | 4249.2 | 34.9 |
| Ironbridge | metal | 73.6 | 128.9 | -55.2 | 9.94 | 887.7 | 3.1 |
| Ironbridge | tools | 80.0 | 120.0 | -40.0 | 29.88 | 7873.1 | 32.3 |
| Lakeside | cloth | 17.2 | 90.0 | -72.8 | 20.1 | 6579.6 | 36.1 |
| Lakeside | food | 40.0 | 900.0 | -860.0 | 9.06 | 67182.9 | 36.8 |
| Lakeside | fuel | 0.0 | 270.0 | -270.0 | 10.0 | 20250.0 | 37.0 |
| Lakeside | furniture | 9.6 | 45.0 | -35.4 | 22.78 | 3278.9 | 35.9 |
| Lakeside | housing_material | 38.6 | 180.0 | -141.4 | 22.76 | 13057.5 | 35.8 |
| Lakeside | lumber | 43.0 | 48.2 | -5.1 | 7.6 | 298.1 | 2.8 |
| Lakeside | medicine | 17.4 | 45.0 | -27.6 | 24.09 | 3227.2 | 35.4 |
| Lakeside | metal | 9.2 | 61.9 | -52.7 | 11.64 | 653.4 | 5.9 |
| Lakeside | tools | 42.6 | 90.0 | -47.4 | 32.36 | 6239.6 | 34.2 |

## Trailing-30 window at run end

| Town | Good | Unmet days | Surplus days | Mean unfilled | Mean demand |
|---|---|---|---|---|---|
| Ironbridge | food | 30 | 0 | 1189.6 | 1200.0 |
| Ironbridge | fuel | 30 | 0 | 351.5 | 360.0 |
| Ironbridge | medicine | 30 | 0 | 51.6 | 60.0 |
| Ironbridge | cloth | 30 | 0 | 112.6 | 120.0 |
| Ironbridge | furniture | 30 | 0 | 53.5 | 60.0 |
| Ironbridge | metal | 24 | 6 | 27.3 | 63.1 |
| Ironbridge | lumber | 30 | 0 | 46.0 | 64.2 |
| Ironbridge | tools | 30 | 0 | 85.7 | 120.0 |
| Ironbridge | housing_material | 30 | 0 | 182.4 | 240.0 |
| Lakeside | food | 30 | 0 | 889.4 | 900.0 |
| Lakeside | fuel | 30 | 0 | 270.0 | 270.0 |
| Lakeside | medicine | 30 | 0 | 40.1 | 45.0 |
| Lakeside | cloth | 30 | 0 | 84.3 | 90.0 |
| Lakeside | furniture | 30 | 0 | 41.8 | 45.0 |
| Lakeside | metal | 24 | 0 | 21.8 | 24.4 |
| Lakeside | lumber | 15 | 10 | 9.9 | 18.0 |
| Lakeside | tools | 30 | 0 | 73.0 | 90.0 |
| Lakeside | housing_material | 30 | 0 | 165.3 | 180.0 |
| Harrowfield | food | 30 | 0 | 585.0 | 600.0 |
| Harrowfield | fuel | 30 | 0 | 180.0 | 180.0 |
| Harrowfield | medicine | 30 | 0 | 20.9 | 30.0 |
| Harrowfield | cloth | 30 | 0 | 50.6 | 60.0 |
| Harrowfield | furniture | 30 | 0 | 24.0 | 30.0 |
| Harrowfield | metal | 26 | 0 | 25.8 | 25.8 |
| Harrowfield | lumber | 20 | 10 | 14.5 | 20.8 |
| Harrowfield | tools | 30 | 0 | 41.6 | 60.0 |
| Harrowfield | housing_material | 30 | 0 | 105.2 | 120.0 |
