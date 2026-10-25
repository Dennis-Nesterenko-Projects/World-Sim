# Integration

One worker, one dollar, one death, one graduate, counted once.  Underlying layers are never rewritten: labour allocation, the money ledger, the death register, and the graduate pipeline are integrated records computed from the layers' own records after each backbone step. The one real backbone write is fire damage into housing condition, bounded (0.00001 per damage unit, 0.05 cumulative cap per town, 0.10 floor).  Money and debt transfers into family books and backbone treasuries stay ledger-only for a stated reason: both backbone identities are exact, and crediting a layer flow into either would break them unless the backbone were re-run with the new income.

## Unified labour

- Supply total: 12084.3; claims total: 4481.8; allocated total: 4481.8; shortage total: 0.0; shortage days total: 0; remaining total: 7602.5
- Military (national): claim 150.0, allocated 150.0, shortage 0.0 (from the country remainder)
- Labour backbone_employed: claims 3265.8, allocated 3265.8
- Labour security: claims 100.0, allocated 100.0
- Labour emergency: claims 172.0, allocated 172.0
- Labour health: claims 47.0, allocated 47.0
- Labour education: claims 325.0, allocated 325.0
- Labour infrastructure: claims 370.0, allocated 370.0
- Labour religion: claims 183.0, allocated 183.0
- Labour innovation: claims 11.0, allocated 11.0
- Labour individual_landlord: claims 8.0, allocated 8.0
- Harrowfield: supply 2430.4, claims 790.8, allocated 790.8, shortage 0.0, shortage days 0
- Ironbridge: supply 5036.1, claims 2255.2, allocated 2255.2, shortage 0.0, shortage days 0
- Lakeside: supply 3733.3, claims 988.8, allocated 988.8, shortage 0.0, shortage days 0
- Northfield County New Town 2: supply 394.0, claims 208.4, allocated 208.4, shortage 0.0, shortage days 0
- Southport County New Town 1: supply 490.5, claims 238.6, allocated 238.6, shortage 0.0, shortage days 0
- Allocation order (documented): backbone employed, security, emergency, health, education, infrastructure, religion, innovation, individual landlords.  Before integration each layer capped only by the town supply, so distinctness was unproven; after integration workers are assigned sequentially, so an allocated worker is in exactly one layer.
- Double-counted workers before vs after: before, the uncoordinated headcount (sum of all layer claims plus backbone employed, plus military) could exceed supply and the excess would have to be double-counted to honour every claim; after, allocated headcount never exceeds supply.  In this run claims total 4481.8 against supply 12084.3, so the in-run double-count is 0 — shortage allocation is proved in tests with injected claims above supply, not from a run shortage.

## Unified money

- Fund pension: in $317,363.11, out $285,104.59, balance $52,258.52, max daily identity discrepancy $0.00
- Fund unemployment: in $90,675.17, out $3,286.40, balance $97,388.77, max daily identity discrepancy $0.00
- Fund welfare: in $97,150.00, out $19,229.72, balance $102,920.28, max daily identity discrepancy $0.00
- Fund debt: in $4,863.13, out $2,050.87, balance $2,812.33, max daily identity discrepancy $0.06
- Fund landlord: in $1,020.30, out $425.75, balance $5,794.55, max daily identity discrepancy $0.00
- Licensing royalties total (income to labs, counted once): $592.50
- Benefit payments total (pension + unemployment + welfare): $307,620.70 — household income in the integrated ledger, NOT credited to backbone family books (that would break family book reconciliation; the transfer rule is: family cash would rise by this amount per town, government treasuries would fall by the same amount)
- Distinct transfers counted once (benefit payments + landlord rent + royalties + debt issued): $314,096.64
- Duplicate records eliminated: tenant rent $1,020.30 (the same flow as landlord rent, recorded on both sides in individualisation; counted once here, never added)

## Unified deaths

- Register total (all-cause): 48.7 = disease 11.7 + emergency 26.8 + other 10.2; attribution excess 18.4 (layer deaths above the all-cause envelope, reported not added)
- Naive total before integration (all-cause + disease + emergency, summed): 105.6; double-counted eliminated: 56.9
- Harrowfield: all-cause 10.4 = disease 2.6 + emergency 7.8 + other 0.0; excess 4.2
- Ironbridge: all-cause 21.0 = disease 4.0 + emergency 11.0 + other 6.0; excess 0.0
- Lakeside: all-cause 15.7 = disease 3.5 + emergency 8.0 + other 4.2; excess 0.0
- Northfield County New Town 2: all-cause 0.6 = disease 0.6 + emergency 0.0 + other 0.0; excess 8.1
- Southport County New Town 1: all-cause 1.1 = disease 1.1 + emergency 0.0 + other 0.0; excess 6.1
- Cause classification (documented, not a medical claim): disease = health outbreak deaths attributed within all-cause; emergency = emergency medical incident deaths attributed within all-cause (each incident counted once, by id); other = all-cause remainder.  Population accounting still uses demographics deaths only.

## Unified graduates

- Graduates injected into the integrated workforce register: 8442.8 (skill-weighted 6545.4, skill index 0.775)
- Backbone trade-skilled stock: 254.9; skilled workforce without feed: 254.9; with feed: 8697.8
- Workforce skill without feed: 1.000 (trade stock only, skill 1.0 by definition); with feed: 0.782 (skill-weighted average of trade stock at 1.0 and school graduates at their skill index)
- Harrowfield: injected 1848.0, skill-weighted 1518.2, trade stock 26.0
- Ironbridge: injected 3696.0, skill-weighted 2734.9, trade stock 201.9
- Lakeside: injected 2772.0, skill-weighted 2178.0, trade stock 27.0
- Northfield County New Town 2: injected 51.4, skill-weighted 47.0, trade stock 0.0
- Southport County New Town 1: injected 75.5, skill-weighted 67.3, trade stock 0.0
- The register does NOT write into the trades ledger students path: trade-school intake is still drawn from the non-labour population through the existing path, and writing school graduates into it as well would count the same graduate twice.

## Additional connections

- Fire -> housing (REAL backbone write, bounded): damage total 5110.0; applied to housing condition 0.0316 (cap 0.05 per town, floor 0.10); unapplied 1950.0 (settlement damage, no housing stock)
- Harrowfield: fire damage 1050.0, applied 0.0105, unapplied 0.0
- Ironbridge: fire damage 1100.0, applied 0.0110, unapplied 0.0
- Lakeside: fire damage 1010.0, applied 0.0101, unapplied 0.0
- Northfield County New Town 2: fire damage 890.0, applied 0.0000, unapplied 890.0
- Southport County New Town 1: fire damage 1060.0, applied 0.0000, unapplied 1060.0
- Pollution -> disease risk (LEDGER INDEX, not a case write): risk total 321.618 per 1,000 (base 319.260, pollution-attributable 2.358)
- Harrowfield: disease risk 25.169 per 1,000 (base 24.579)
- Ironbridge: disease risk 19.069 per 1,000 (base 17.795)
- Lakeside: disease risk 17.141 per 1,000 (base 16.647)
- Northfield County New Town 2: disease risk 161.088 per 1,000 (base 161.088)
- Southport County New Town 1: disease risk 99.150 per 1,000 (base 99.150)
- Debt -> treasuries (INTEGRATED TREASURY LEDGER, not a backbone write): backbone treasuries total $312,716.30; integrated cash total $315,528.63 (backbone + principal); integrated net total $312,714.76 (= backbone - interest due)
- Government of Valdris (country): backbone $163,371.10, principal $0.00, interest due $0.00, integrated cash $163,371.10, integrated net $163,371.10
- Northfield County (county): backbone $37,999.20, principal $0.00, interest due $0.00, integrated cash $37,999.20, integrated net $37,999.20
- Southport County (county): backbone $11,862.44, principal $0.00, interest due $0.00, integrated cash $11,862.44, integrated net $11,862.44
- Central Province (state): backbone $67,132.66, principal $0.00, interest due $0.00, integrated cash $67,132.66, integrated net $67,132.66
- Harrowfield Town Council (town): backbone $2,270.68, principal $25.34, interest due $0.00, integrated cash $2,296.02, integrated net $2,270.68
- Ironbridge Town Council (town): backbone $32,753.54, principal $0.00, interest due $0.00, integrated cash $32,753.54, integrated net $32,753.54
- Lakeside Town Council (town): backbone $-2,673.33, principal $2,786.99, interest due $1.54, integrated cash $113.66, integrated net $-2,674.87
- Settlement grievance (PROXY INDEX, not a read): backbone towns use the governments-layer grievance read; settlements use 0.50 + welfare-recipient share + unplaced-child share, clamped [0, 1], because no backbone settlement grievance exists to read.
- Harrowfield: integrated grievance 0.955
- Ironbridge: integrated grievance 0.836
- Lakeside: integrated grievance 0.955
- Northfield County New Town 2: integrated grievance 0.701
- Southport County New Town 1: integrated grievance 0.726
