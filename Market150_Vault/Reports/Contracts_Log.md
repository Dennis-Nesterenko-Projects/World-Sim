# Contracts log

Contracts are between Company-cash holders only, formed
from measured delivery history (see Decisions.md).
Identity: contracted = delivered + outstanding + breached
+ released; released is volume forfeited at termination
or clean expiry, so the three-term form holds exactly for
every LIVE contract.

Note on renewed contracts: a live contract that has
renegotiated shows CURRENT-TERM figures only -- at
renewal, delivered, outstanding, breached, released,
and breaches reset to the new term's price and volume.

| ID | Buyer | Seller | Town | Good | Status | Price | Volume | Delivered | Outstanding | Breached | Released | Breaches | Renegotiations |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| contract_0002 | Harrowfield Lumber+Metal-to-Housing Material Works #1 | Harrowfield Timber-to-Lumber Works #7 | Harrowfield | lumber | live | 8.83 | 63.5 | 22.2 | 41.3 | 0.0 | 0.0 | 0 | 1 |
| contract_0003 | Harrowfield Lumber+Metal-to-Housing Material Works #1 | Harrowfield Timber-to-Lumber Works #6 | Harrowfield | lumber | live | 8.79 | 60.2 | 20.1 | 40.2 | 0.0 | 0.0 | 0 | 1 |
| contract_0004 | Lakeside Lumber+Metal-to-Housing Material Works #1 | Lakeside Timber-to-Lumber Works #5 | Lakeside | lumber | live | 8.73 | 67.7 | 21.4 | 46.2 | 0.0 | 0.0 | 0 | 1 |
| contract_0005 | Lakeside Metal-to-Tools Works #1 | Lakeside Iron Ore+Coal-to-Metal Works #1 | Lakeside | metal | declined | 14.88 | 60.0 | 60.0 | 0.0 | 0.0 | 0.0 | 0 | 0 |
| contract_0006 | Ironbridge Lumber+Metal-to-Housing Material Works #2 | Ironbridge Timber-to-Lumber Works #4 | Ironbridge | lumber | live | 9.03 | 162.1 | 43.2 | 118.9 | 0.0 | 0.0 | 0 | 1 |
| contract_0007 | Ironbridge Lumber+Metal-to-Housing Material Works #1 | Ironbridge Timber-to-Lumber Works #5 | Ironbridge | lumber | live | 9.04 | 120.8 | 26.2 | 94.6 | 0.0 | 0.0 | 0 | 1 |
| contract_0008 | Harrowfield Lumber+Metal-to-Housing Material Works #3 | Harrowfield Timber-to-Lumber Works #11 | Harrowfield | lumber | live | 8.63 | 51.1 | 38.3 | 12.8 | 0.0 | 0.0 | 0 | 0 |
| contract_0009 | Harrowfield Lumber-to-Furniture Works #1 | Harrowfield Timber-to-Lumber Works #11 | Harrowfield | lumber | live | 8.63 | 23.2 | 17.4 | 5.8 | 0.0 | 0.0 | 0 | 0 |
| contract_0010 | Lakeside Lumber+Metal-to-Housing Material Works #2 | Lakeside Iron Ore+Coal-to-Metal Works #2 | Lakeside | metal | terminated | 11.65 | 43.8 | 19.7 | 0.0 | 2.2 | 21.9 | 3 | 0 |
| contract_0011 | Harrowfield Lumber+Metal-to-Housing Material Works #2 | Harrowfield Timber-to-Lumber Works #10 | Harrowfield | lumber | live | 8.89 | 50.1 | 32.6 | 17.5 | 0.0 | 0.0 | 0 | 0 |
| contract_0012 | Harrowfield Lumber+Metal-to-Housing Material Works #2 | Harrowfield Timber-to-Lumber Works #9 | Harrowfield | lumber | live | 9.03 | 59.5 | 32.8 | 26.8 | 0.0 | 0.0 | 0 | 0 |
| contract_0013 | Harrowfield Lumber+Metal-to-Housing Material Works #5 | Harrowfield Timber-to-Lumber Works #11 | Harrowfield | lumber | live | 9.04 | 55.5 | 28.7 | 26.8 | 0.0 | 0.0 | 0 | 0 |
| contract_0014 | Harrowfield Lumber-to-Furniture Works #3 | Harrowfield Timber-to-Lumber Works #11 | Harrowfield | lumber | live | 9.04 | 46.2 | 23.1 | 23.1 | 0.0 | 0.0 | 0 | 0 |
| contract_0015 | Harrowfield Lumber+Metal-to-Housing Material Works #3 | Harrowfield Timber-to-Lumber Works #8 | Harrowfield | lumber | live | 9.04 | 53.9 | 26.0 | 27.8 | 0.0 | 0.0 | 0 | 0 |
| contract_0016 | Harrowfield Lumber-to-Furniture Works #2 | Harrowfield Timber-to-Lumber Works #7 | Harrowfield | lumber | live | 9.04 | 40.7 | 19.7 | 21.0 | 0.0 | 0.0 | 0 | 0 |
| contract_0017 | Harrowfield Lumber-to-Furniture Works #4 | Harrowfield Timber-to-Lumber Works #11 | Harrowfield | lumber | live | 9.04 | 23.0 | 11.1 | 11.9 | 0.0 | 0.0 | 0 | 0 |
| contract_0018 | Harrowfield Lumber+Metal-to-Housing Material Works #4 | Harrowfield Timber-to-Lumber Works #10 | Harrowfield | lumber | live | 8.91 | 51.7 | 19.8 | 31.9 | 0.0 | 0.0 | 0 | 0 |
| contract_0019 | Lakeside Metal-to-Tools Works #1 | Lakeside Iron Ore+Coal-to-Metal Works #1 | Lakeside | metal | terminated | 11.75 | 93.7 | 0.0 | 0.0 | 4.7 | 89.0 | 3 | 0 |
| contract_0020 | Lakeside Metal-to-Tools Works #5 | Lakeside Iron Ore+Coal-to-Metal Works #2 | Lakeside | metal | terminated | 12.04 | 54.6 | 0.0 | 0.0 | 2.7 | 51.8 | 3 | 0 |
| contract_0021 | Lakeside Metal-to-Tools Works #1 | Lakeside Iron Ore+Coal-to-Metal Works #1 | Lakeside | metal | terminated | 12.18 | 87.7 | 0.0 | 0.0 | 4.4 | 83.3 | 3 | 0 |
| contract_0022 | Lakeside Lumber+Metal-to-Housing Material Works #2 | Lakeside Iron Ore+Coal-to-Metal Works #2 | Lakeside | metal | terminated | 12.18 | 87.2 | 0.0 | 0.0 | 4.4 | 82.8 | 3 | 0 |
| contract_0023 | Lakeside Metal-to-Tools Works #5 | Lakeside Iron Ore+Coal-to-Metal Works #2 | Lakeside | metal | terminated | 12.47 | 51.4 | 0.0 | 0.0 | 2.6 | 48.8 | 3 | 0 |
| contract_0024 | Lakeside Metal-to-Tools Works #1 | Lakeside Iron Ore+Coal-to-Metal Works #1 | Lakeside | metal | terminated | 12.61 | 74.4 | 0.0 | 0.0 | 3.7 | 70.6 | 3 | 0 |
| contract_0025 | Lakeside Lumber+Metal-to-Housing Material Works #2 | Lakeside Iron Ore+Coal-to-Metal Works #2 | Lakeside | metal | terminated | 12.61 | 78.7 | 0.0 | 0.0 | 3.9 | 74.8 | 3 | 0 |
| contract_0026 | Lakeside Metal-to-Tools Works #1 | Lakeside Iron Ore+Coal-to-Metal Works #1 | Lakeside | metal | terminated | 13.04 | 63.2 | 0.0 | 0.0 | 3.2 | 60.0 | 3 | 0 |
| contract_0027 | Lakeside Lumber+Metal-to-Housing Material Works #2 | Lakeside Iron Ore+Coal-to-Metal Works #2 | Lakeside | metal | terminated | 13.04 | 68.6 | 0.0 | 0.0 | 3.4 | 65.1 | 3 | 0 |
| contract_0028 | Lakeside Metal-to-Tools Works #1 | Lakeside Iron Ore+Coal-to-Metal Works #1 | Lakeside | metal | terminated | 13.47 | 48.2 | 0.0 | 0.0 | 2.4 | 45.8 | 3 | 0 |
| contract_0029 | Lakeside Lumber+Metal-to-Housing Material Works #2 | Lakeside Iron Ore+Coal-to-Metal Works #2 | Lakeside | metal | terminated | 13.47 | 63.2 | 0.0 | 0.0 | 3.2 | 60.0 | 3 | 0 |
| contract_0030 | Lakeside Metal-to-Tools Works #1 | Lakeside Iron Ore+Coal-to-Metal Works #1 | Lakeside | metal | terminated | 13.89 | 40.8 | 0.0 | 0.0 | 2.0 | 38.7 | 3 | 0 |
| contract_0031 | Lakeside Lumber+Metal-to-Housing Material Works #2 | Lakeside Iron Ore+Coal-to-Metal Works #2 | Lakeside | metal | terminated | 13.89 | 50.4 | 0.0 | 0.0 | 2.5 | 47.9 | 3 | 0 |
| contract_0032 | Lakeside Metal-to-Tools Works #1 | Lakeside Iron Ore+Coal-to-Metal Works #1 | Lakeside | metal | live | 14.32 | 26.6 | 0.0 | 26.6 | 0.0 | 0.0 | 0 | 0 |
| contract_0033 | Lakeside Lumber+Metal-to-Housing Material Works #2 | Lakeside Iron Ore+Coal-to-Metal Works #2 | Lakeside | metal | live | 14.32 | 46.0 | 0.0 | 46.0 | 0.0 | 0.0 | 0 | 0 |
