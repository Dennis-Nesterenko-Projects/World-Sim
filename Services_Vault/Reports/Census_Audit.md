# Census / NAICS audit (reference checklist only)

Source: U.S. Census Bureau, 2022 NAICS Manual (20 sectors, 96 three-digit subsectors, 1,012 six-digit industries). Two-digit titles were verified against the Census 2022 sector list in a web search on 2026-10-24; three-digit titles are the standard NAICS three-digit structure for service-relevant sectors.  Six-digit codes are NOT listed and NOT imported as business types.

## Two-digit sectors
- 11 Agriculture, Forestry, Fishing and Hunting
- 21 Mining, Quarrying, and Oil and Gas Extraction
- 22 Utilities
- 23 Construction
- 31-33 Manufacturing
- 42 Wholesale Trade
- 44-45 Retail Trade
- 48-49 Transportation and Warehousing
- 51 Information
- 52 Finance and Insurance
- 53 Real Estate and Rental and Leasing
- 54 Professional, Scientific, and Technical Services
- 55 Management of Companies and Enterprises
- 56 Administrative and Support and Waste Management and Remediation Services
- 61 Educational Services
- 62 Health Care and Social Assistance
- 71 Arts, Entertainment, and Recreation
- 72 Accommodation and Food Services
- 81 Other Services (except Public Administration)
- 92 Public Administration

## Service-relevant three-digit subsectors (checklist)
- 441 Motor Vehicle and Parts Dealers
- 444 Building Material and Garden Equipment and Supplies Dealers
- 445 Food and Beverage Retailers
- 446 Health and Personal Care Retailers
- 448 Clothing, Clothing Accessories, Shoe, and Jewelry Retailers
- 451 Sporting Goods, Hobby, Musical Instrument, Book, and Miscellaneous Retailers
- 452 General Merchandise Retailers
- 453 Miscellaneous Store Retailers
- 454 Nonstore Retailers
- 481 Air Transportation
- 482 Rail Transportation
- 483 Water Transportation
- 484 Truck Transportation
- 485 Transit and Ground Passenger Transportation
- 488 Support Activities for Transportation
- 492 Couriers and Messengers
- 493 Warehousing and Storage
- 511 Publishing Industries
- 512 Motion Picture and Sound Recording Industries
- 515 Broadcasting
- 517 Telecommunications
- 518 Computing Infrastructure Providers, Data Processing, Web Hosting
- 519 Other Information Services
- 522 Credit Intermediation and Related Activities
- 523 Securities, Commodity Contracts, and Other Financial Investments
- 524 Insurance Carriers and Related Activities
- 531 Real Estate
- 532 Rental and Leasing Services
- 541 Professional, Scientific, and Technical Services
- 561 Administrative and Support Services
- 562 Waste Management and Remediation Services
- 611 Educational Services
- 621 Ambulatory Health Care Services
- 622 Hospitals
- 623 Nursing and Residential Care Facilities
- 624 Social Assistance
- 711 Performing Arts, Spectator Sports, and Related Industries
- 712 Museums, Historical Sites, and Similar Institutions
- 713 Amusement, Gambling, and Recreation Industries
- 721 Accommodation
- 722 Food Services and Drinking Places
- 811 Repair and Maintenance
- 812 Personal and Laundry Services
- 813 Religious, Grantmaking, Civic, Professional, and Similar Organizations
- 814 Private Households
- 921 Executive, Legislative, and Other General Government Support
- 922 Justice, Public Order, and Safety Activities
- 923 Administration of Human Resource Programs
- 924 Administration of Environmental Quality Programs
- 925 Administration of Housing Programs, Urban Planning, and Community Development
- 926 Administration of Economic Programs
- 928 National Security and International Affairs

## Audit decisions (sector -> what this milestone does)
- 44-45 Retail Trade: partially covered by goods store + retail-adjacent services; differentiated store kinds are not separate service businesses yet, because the goods store already sells stocked goods and a retail service need would duplicate it
- 48-49 Transportation and Warehousing: blocked: no transport company system yet (transport is an abstract cost/capacity in the supply chain and a road factor in governments); a transport service business would have no vehicle/driver system to attach to
- 51 Information: blocked: no media/telecom system yet; information demand is not modelled as a per-capita service need in this milestone
- 52 Finance and Insurance: banks/credit already built as emergent institutions in the previous milestone; insurance (524) blocked: no loss-history model yet; bail bonds blocked: no courts/bail/prisons system
- 53 Real Estate and Rental and Leasing: blocked: no housing market yet (no household housing stock, rents, or mortgages), so brokerage/rental services have no asset to sell or rent
- 54 Professional, Scientific, and Technical Services: added_need: professional_services (accounting/bookkeeping for enterprises)
- 56 Administrative and Support Services: added_need: repair_services (811 is in 81, but repair is grouped here in practice) and personal_care via 812
- 61 Educational Services: academia already built (schools/university); added_need: library (public, 519/712-adjacent, funded by town government)
- 62 Health Care and Social Assistance: added_need: health_services (clinic visits, 621 ambulatory care); hospitals (622) blocked as a distinct service: inpatient care is not modelled, only clinic visits + medicine goods
- 71 Arts, Entertainment, and Recreation: added_need: entertainment_leisure (711/713)
- 72 Accommodation and Food Services: added_need: meals_out (722 food services); accommodation (721) blocked as a distinct service: no traveller/visitor population modelled yet
- 81 Other Services: added_need: personal_care (812) and repair_services (811)
- 92 Public Administration: governments already built at town/county/state/country; library is the new public service in this milestone, funded by town government
- 11/21/22/23/31-33/42/55: goods sectors, already covered by the emergent goods/construction/grid systems; not service needs, so not added here

## Service needs added (primitives, not business types)
- meals_out: customer population, per_capita 0.02, per_enterprise 0.0, base price $8, rate 20.0/worker/day, skilled 0.3, funding market, threshold 25.0, goods food 0.5/unit
- personal_care: customer population, per_capita 0.008, per_enterprise 0.0, base price $12, rate 8.0/worker/day, skilled 0.4, funding market, threshold 15.0, goods None 0.0/unit
- professional_services: customer enterprises, per_capita 0.0, per_enterprise 0.25, base price $25, rate 4.0/worker/day, skilled 0.85, funding market, threshold 5.0, goods None 0.0/unit
- health_services: customer population, per_capita 0.005, per_enterprise 0.0, base price $20, rate 6.0/worker/day, skilled 0.7, funding market, threshold 10.0, goods medicine 0.3/unit
- entertainment_leisure: customer population, per_capita 0.01, per_enterprise 0.0, base price $6, rate 15.0/worker/day, skilled 0.3, funding market, threshold 20.0, goods None 0.0/unit
- repair_services: customer population+enterprises, per_capita 0.004, per_enterprise 0.15, base price $18, rate 5.0/worker/day, skilled 0.6, funding market, threshold 10.0, goods metal 0.1/unit
- library: customer population, per_capita 0.02, per_enterprise 0.0, base price $0, rate 30.0/worker/day, skilled 0.7, funding public, threshold 25.0, goods None 0.0/unit

## Blocked categories, with reasons (not built)
- Bail bonds (52/92): no courts, bail, or prisons system yet.
- Insurance (524): no loss-history model yet (future institution kind).
- Hospitals as inpatient services (622): inpatient care not modelled; clinic visits + medicine goods only.
- Real-estate brokerage (531): no housing market (no household housing stock, rents, mortgages).
- Accommodation (721): no traveller/visitor population modelled yet.
- Transportation services (48-49): no vehicle/driver company system yet.
- Information services (51): no media/telecom demand modelled yet.
- Six-digit NAICS industries generally: not imported, to avoid predetermined business types and decoration.
