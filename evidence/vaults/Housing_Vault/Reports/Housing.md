# Housing Market

Stock accounting per town: total = owner-occupied pop + owner-occupied family + rental pop + rental family + vacant. Rent is per rented unit per day, moving with vacancy and income (see vespera/housing.py). Family rent is the housing component of already-recorded family spending, re-routed to the landlord, NOT a second deduction from family cash; pop rental income is aggregate (see module docstring). Mortgages are bank loans secured on a unit (down 20%, term 60 days, bank supply/demand rate, 7-day arrears grace, then foreclosure sale to the landlord at market price or bank write-off). Build materials are priced into project cost and recorded in a housing ledger, NOT drawn from the shared enterprise materials stock (see vespera/housing.py for the bisect that forced this simplification).

## Stock, vacancy, rent, condition by town (end)

- Ironbridge: total 3270 units, owner-pop 2400, owner-family 8, rental-pop 450, rental-family 8, vacant 404 (12.4%), rent $1.90/day (start $2.50), condition 0.82, housing factor 0.982, grievance note 0.0
- Lakeside: total 2443 units, owner-pop 1800, owner-family 0, rental-pop 338, rental-family 7, vacant 298 (12.2%), rent $1.90/day (start $2.50), condition 0.82, housing factor 0.982, grievance note 0.0
- Harrowfield: total 1635 units, owner-pop 1200, owner-family 0, rental-pop 225, rental-family 3, vacant 207 (12.7%), rent $1.88/day (start $2.50), condition 0.82, housing factor 0.982, grievance note 0.0

## Landlords (one company per town, by rule)

- Ironbridge Housing — Rental (`company_0001`): cash $31,040.44, revenue $74,129.15, taxes $12,299.12, rent collected in town $71,117.82, maintenance paid $12,550.60
- Lakeside Housing — Rental (`company_0002`): cash $19,413.39, revenue $52,310.97, taxes $9,017.10, rent collected in town $52,310.97, maintenance paid $9,372.40
- Harrowfield Housing — Rental (`company_0003`): cash $12,884.16, revenue $34,777.00, taxes $5,968.83, rent collected in town $34,777.00, maintenance paid $6,354.00

## Build projects

- housing_project_0001 (Ironbridge, standard, 20 units, started day 1, completed, cost $364.00)
- housing_project_0002 (Lakeside, standard, 20 units, started day 1, completed, cost $364.00)
- housing_project_0003 (Harrowfield, standard, 20 units, started day 1, completed, cost $364.00)
- housing_project_0004 (Ironbridge, standard, 20 units, started day 5, completed, cost $364.00)
- housing_project_0005 (Lakeside, standard, 20 units, started day 5, completed, cost $364.00)
- housing_project_0006 (Harrowfield, standard, 20 units, started day 5, completed, cost $364.00)
- housing_project_0007 (Ironbridge, standard, 20 units, started day 9, completed, cost $364.00)
- housing_project_0008 (Lakeside, standard, 20 units, started day 9, completed, cost $364.00)
- housing_project_0009 (Harrowfield, standard, 20 units, started day 9, completed, cost $364.00)
- housing_project_0010 (Ironbridge, standard, 20 units, started day 13, completed, cost $364.00)
- housing_project_0011 (Lakeside, standard, 20 units, started day 13, completed, cost $364.00)
- housing_project_0012 (Ironbridge, standard, 20 units, started day 17, completed, cost $364.00)
- housing_project_0013 (Ironbridge, standard, 20 units, started day 21, completed, cost $364.00)

## Housing units (family-owned / mortgaged only; aggregate stock is in the table above)

- housing_unit_0014 (Ironbridge, small, owned, owner family_0020, price $289.67, mortgage mortgage_0015)
- housing_unit_0016 (Ironbridge, small, owned, owner family_0018, price $288.14, mortgage mortgage_0017)
- housing_unit_0018 (Ironbridge, large, owned, owner family_0001, price $523.98, mortgage mortgage_0019)
- housing_unit_0020 (Ironbridge, large, owned, owner family_0002, price $505.34, mortgage mortgage_0021)
- housing_unit_0022 (Ironbridge, standard, owned, owner family_0003, price $388.72, mortgage mortgage_0023)
- housing_unit_0024 (Ironbridge, small, owned, owner family_0023, price $265.26, mortgage mortgage_0025)
- housing_unit_0026 (Ironbridge, standard, owned, owner family_0005, price $375.11, mortgage mortgage_0027)
- housing_unit_0028 (Ironbridge, standard, owned, owner family_0008, price $375.11, mortgage mortgage_0029)

## Mortgages

- mortgage_0015 (Ironbridge, active, borrower family_0020, principal $231.74, balance $158.36, rate 3.00%, payment $3.98/day, paid $75.59, interest $2.20, arrears days 0, originated day 56)
- mortgage_0017 (Ironbridge, active, borrower family_0018, principal $230.51, balance $161.36, rate 5.59%, payment $4.06/day, paid $73.02, interest $3.87, arrears days 0, originated day 57)
- mortgage_0019 (Ironbridge, active, borrower family_0001, principal $419.18, balance $321.37, rate 6.36%, payment $7.43/day, paid $104.03, interest $6.22, arrears days 0, originated day 61)
- mortgage_0021 (Ironbridge, active, borrower family_0002, principal $404.27, balance $357.11, rate 6.37%, payment $7.17/day, paid $50.17, interest $3.00, arrears days 0, originated day 68)
- mortgage_0023 (Ironbridge, active, borrower family_0003, principal $310.98, balance $274.70, rate 7.63%, payment $5.58/day, paid $39.05, interest $2.77, arrears days 0, originated day 68)
- mortgage_0025 (Ironbridge, active, borrower family_0023, principal $212.21, balance $205.14, rate 6.94%, payment $3.78/day, paid $7.56, interest $0.49, arrears days 0, originated day 73)
- mortgage_0027 (Ironbridge, active, borrower family_0005, principal $300.09, balance $300.09, rate 6.93%, payment $5.35/day, paid $0.00, interest $0.00, arrears days 0, originated day 75)
- mortgage_0029 (Ironbridge, active, borrower family_0008, principal $300.09, balance $300.09, rate 7.49%, payment $5.38/day, paid $0.00, interest $0.00, arrears days 0, originated day 75)

## Families and housing

- Adler family — Harrowfield (Harrowfield, tier high, formed day 2): housing status renting, unit none, rent paid $150.11, mortgage down $0.00, mortgage paid $0.00, sale proceeds $0.00
- Berg family — Ironbridge (Ironbridge, tier high, formed day 2): housing status renting, unit none, rent paid $151.51, mortgage down $0.00, mortgage paid $0.00, sale proceeds $0.00
- Fernandez family — Harrowfield (Harrowfield, tier high, formed day 2): housing status renting, unit none, rent paid $150.11, mortgage down $0.00, mortgage paid $0.00, sale proceeds $0.00
- Fontaine family — Lakeside (Lakeside, tier high, formed day 2): housing status renting, unit none, rent paid $151.04, mortgage down $0.00, mortgage paid $0.00, sale proceeds $0.00
- Haddad family — Ironbridge (Ironbridge, tier high, formed day 2): housing status renting, unit none, rent paid $151.51, mortgage down $0.00, mortgage paid $0.00, sale proceeds $0.00
- Halvorsen family — Ironbridge (Ironbridge, tier high, formed day 2): housing status renting, unit none, rent paid $151.51, mortgage down $0.00, mortgage paid $0.00, sale proceeds $0.00
- Keller family — Ironbridge (Ironbridge, tier high, formed day 2): housing status owned, unit housing_unit_0026, rent paid $151.51, mortgage down $75.02, mortgage paid $0.00, sale proceeds $0.00
- Lindqvist family — Ironbridge (Ironbridge, tier high, formed day 2): housing status renting, unit none, rent paid $151.51, mortgage down $0.00, mortgage paid $0.00, sale proceeds $0.00
- Marsh family — Ironbridge (Ironbridge, tier elite, formed day 2): housing status owned, unit housing_unit_0020, rent paid $139.23, mortgage down $101.07, mortgage paid $50.17, sale proceeds $0.00
- Nair family — Lakeside (Lakeside, tier high, formed day 2): housing status renting, unit none, rent paid $151.04, mortgage down $0.00, mortgage paid $0.00, sale proceeds $0.00
- Okonkwo family — Ironbridge (Ironbridge, tier high, formed day 2): housing status renting, unit none, rent paid $151.51, mortgage down $0.00, mortgage paid $0.00, sale proceeds $0.00
- Ortiz family — Harrowfield (Harrowfield, tier high, formed day 2): housing status renting, unit none, rent paid $150.11, mortgage down $0.00, mortgage paid $0.00, sale proceeds $0.00
- Reyes family — Ironbridge (Ironbridge, tier high, formed day 2): housing status renting, unit none, rent paid $151.51, mortgage down $0.00, mortgage paid $0.00, sale proceeds $0.00
- Shortage family II — Ironbridge (Ironbridge, tier medium, formed day 30): housing status renting, unit none, rent paid $88.37, mortgage down $0.00, mortgage paid $0.00, sale proceeds $0.00
- Shortage family II — Lakeside (Lakeside, tier medium, formed day 65): housing status renting, unit none, rent paid $19.48, mortgage down $0.00, mortgage paid $0.00, sale proceeds $0.00
- Shortage family III — Ironbridge (Ironbridge, tier medium, formed day 32): housing status owned, unit housing_unit_0014, rent paid $49.88, mortgage down $57.93, mortgage paid $75.59, sale proceeds $0.00
- Shortage family III — Lakeside (Lakeside, tier medium, formed day 73): housing status renting, unit none, rent paid $5.22, mortgage down $0.00, mortgage paid $0.00, sale proceeds $0.00
- Shortage family IV — Ironbridge (Ironbridge, tier medium, formed day 70): housing status owned, unit housing_unit_0024, rent paid $7.03, mortgage down $53.05, mortgage paid $7.56, sale proceeds $0.00
- Shortage family IV — Lakeside (Lakeside, tier medium, formed day 75): housing status renting, unit none, rent paid $1.73, mortgage down $0.00, mortgage paid $0.00, sale proceeds $0.00
- Shortage family V — Ironbridge (Ironbridge, tier medium, formed day 72): housing status renting, unit none, rent paid $6.97, mortgage down $0.00, mortgage paid $0.00, sale proceeds $0.00
- Shortage family — Ironbridge (Ironbridge, tier medium, formed day 26): housing status owned, unit housing_unit_0016, rent paid $64.61, mortgage down $57.63, mortgage paid $73.02, sale proceeds $0.00
- Shortage family — Lakeside (Lakeside, tier medium, formed day 60): housing status renting, unit none, rent paid $28.65, mortgage down $0.00, mortgage paid $0.00, sale proceeds $0.00
- Tanaka family — Lakeside (Lakeside, tier high, formed day 2): housing status renting, unit none, rent paid $151.04, mortgage down $0.00, mortgage paid $0.00, sale proceeds $0.00
- Thorne family — Ironbridge (Ironbridge, tier high, formed day 2): housing status owned, unit housing_unit_0028, rent paid $151.51, mortgage down $75.02, mortgage paid $0.00, sale proceeds $0.00
- Voss family — Ironbridge (Ironbridge, tier elite, formed day 2): housing status owned, unit housing_unit_0018, rent paid $126.56, mortgage down $104.80, mortgage paid $104.03, sale proceeds $0.00
- Whitfield family — Ironbridge (Ironbridge, tier high, formed day 2): housing status owned, unit housing_unit_0022, rent paid $139.23, mortgage down $77.74, mortgage paid $39.05, sale proceeds $0.00

## Housing events

- day 1: housing build started in Ironbridge: 20 units, 3 days, cost $364.00
- day 1: housing build started in Lakeside: 20 units, 3 days, cost $364.00
- day 1: housing build started in Harrowfield: 20 units, 3 days, cost $364.00
- day 2: Voss family — Ironbridge rents a unit in Ironbridge (rent $2.36/day)
- day 2: Marsh family — Ironbridge rents a unit in Ironbridge (rent $2.36/day)
- day 2: Whitfield family — Ironbridge rents a unit in Ironbridge (rent $2.36/day)
- day 2: Fontaine family — Lakeside rents a unit in Lakeside (rent $2.36/day)
- day 2: Keller family — Ironbridge rents a unit in Ironbridge (rent $2.36/day)
- day 2: Nair family — Lakeside rents a unit in Lakeside (rent $2.36/day)
- day 2: Ortiz family — Harrowfield rents a unit in Harrowfield (rent $2.36/day)
- day 2: Thorne family — Ironbridge rents a unit in Ironbridge (rent $2.36/day)
- day 2: Lindqvist family — Ironbridge rents a unit in Ironbridge (rent $2.36/day)
- day 2: Reyes family — Ironbridge rents a unit in Ironbridge (rent $2.36/day)
- day 2: Okonkwo family — Ironbridge rents a unit in Ironbridge (rent $2.36/day)
- day 2: Berg family — Ironbridge rents a unit in Ironbridge (rent $2.36/day)
- day 2: Halvorsen family — Ironbridge rents a unit in Ironbridge (rent $2.36/day)
- day 2: Tanaka family — Lakeside rents a unit in Lakeside (rent $2.36/day)
- day 2: Fernandez family — Harrowfield rents a unit in Harrowfield (rent $2.36/day)
- day 2: Haddad family — Ironbridge rents a unit in Ironbridge (rent $2.36/day)
- day 2: Adler family — Harrowfield rents a unit in Harrowfield (rent $2.36/day)
- day 4: HOUSING BUILT: 20 standard units in Ironbridge (project housing_project_0001, cost $364.00, vacancy now 9.7%)
- day 4: HOUSING BUILT: 20 standard units in Lakeside (project housing_project_0002, cost $364.00, vacancy now 10.2%)
- day 4: HOUSING BUILT: 20 standard units in Harrowfield (project housing_project_0003, cost $364.00, vacancy now 10.5%)
- day 5: housing build started in Ironbridge: 20 units, 3 days, cost $364.00
- day 5: housing build started in Lakeside: 20 units, 3 days, cost $364.00
- day 5: housing build started in Harrowfield: 20 units, 3 days, cost $364.00
- day 8: HOUSING BUILT: 20 standard units in Ironbridge (project housing_project_0004, cost $364.00, vacancy now 10.3%)
- day 8: HOUSING BUILT: 20 standard units in Lakeside (project housing_project_0005, cost $364.00, vacancy now 10.9%)
- day 8: HOUSING BUILT: 20 standard units in Harrowfield (project housing_project_0006, cost $364.00, vacancy now 11.6%)
- day 9: housing build started in Ironbridge: 20 units, 3 days, cost $364.00
- day 9: housing build started in Lakeside: 20 units, 3 days, cost $364.00
- day 9: housing build started in Harrowfield: 20 units, 3 days, cost $364.00
- day 12: HOUSING BUILT: 20 standard units in Ironbridge (project housing_project_0007, cost $364.00, vacancy now 10.9%)
- day 12: HOUSING BUILT: 20 standard units in Lakeside (project housing_project_0008, cost $364.00, vacancy now 11.7%)
- day 12: HOUSING BUILT: 20 standard units in Harrowfield (project housing_project_0009, cost $364.00, vacancy now 12.7%)
- day 13: housing build started in Ironbridge: 20 units, 3 days, cost $364.00
- day 13: housing build started in Lakeside: 20 units, 3 days, cost $364.00
- day 16: HOUSING BUILT: 20 standard units in Ironbridge (project housing_project_0010, cost $364.00, vacancy now 11.4%)
- day 16: HOUSING BUILT: 20 standard units in Lakeside (project housing_project_0011, cost $364.00, vacancy now 12.4%)
- day 17: housing build started in Ironbridge: 20 units, 3 days, cost $364.00
- day 20: HOUSING BUILT: 20 standard units in Ironbridge (project housing_project_0012, cost $364.00, vacancy now 12.0%)
- day 21: housing build started in Ironbridge: 20 units, 3 days, cost $364.00
- day 24: HOUSING BUILT: 20 standard units in Ironbridge (project housing_project_0013, cost $364.00, vacancy now 12.5%)
- day 26: Shortage family — Ironbridge rents a unit in Ironbridge (rent $2.16/day)
- day 30: Shortage family II — Ironbridge rents a unit in Ironbridge (rent $2.13/day)
- day 32: Shortage family III — Ironbridge rents a unit in Ironbridge (rent $2.11/day)
- day 56: MORTGAGE: Shortage family III — Ironbridge buys a small unit in Ironbridge for $289.67 (down $57.93, loan $231.74 at 3.00% from Credit — Ironbridge — Capital Shortage, payment $3.98/day over 60 days)
- day 57: MORTGAGE: Shortage family — Ironbridge buys a small unit in Ironbridge for $288.14 (down $57.63, loan $230.51 at 5.59% from Credit — Ironbridge — Capital Shortage, payment $4.06/day over 60 days)
- day 60: Shortage family — Lakeside rents a unit in Lakeside (rent $1.85/day)
- day 61: MORTGAGE: Voss family — Ironbridge buys a large unit in Ironbridge for $523.98 (down $104.80, loan $419.18 at 6.36% from Credit — Ironbridge — Capital Shortage, payment $7.43/day over 60 days)
- day 65: Shortage family II — Lakeside rents a unit in Lakeside (rent $1.81/day)
- day 68: MORTGAGE: Marsh family — Ironbridge buys a large unit in Ironbridge for $505.34 (down $101.07, loan $404.27 at 6.37% from Credit — Ironbridge — Capital Shortage, payment $7.17/day over 60 days)
- day 68: MORTGAGE: Whitfield family — Ironbridge buys a standard unit in Ironbridge for $388.72 (down $77.74, loan $310.98 at 7.63% from Credit — Ironbridge — Capital Shortage, payment $5.58/day over 60 days)
- day 70: Shortage family IV — Ironbridge rents a unit in Ironbridge (rent $1.77/day)
- day 71: HOUSING INHERITED: housing_unit_0016 in Ironbridge passes to new head Shortage kin 1 of Shortage family — Ironbridge (family-level ownership, control passes, unit owner unchanged)
- day 72: Shortage family V — Ironbridge rents a unit in Ironbridge (rent $1.75/day)
- day 73: MORTGAGE: Shortage family IV — Ironbridge buys a small unit in Ironbridge for $265.26 (down $53.05, loan $212.21 at 6.94% from Credit — Ironbridge — Capital Shortage, payment $3.78/day over 60 days)
- day 73: Shortage family III — Lakeside rents a unit in Lakeside (rent $1.75/day)
- day 75: MORTGAGE: Keller family — Ironbridge buys a standard unit in Ironbridge for $375.11 (down $75.02, loan $300.09 at 6.93% from Credit — Ironbridge — Capital Shortage, payment $5.35/day over 60 days)
- day 75: MORTGAGE: Thorne family — Ironbridge buys a standard unit in Ironbridge for $375.11 (down $75.02, loan $300.09 at 7.49% from Credit — Ironbridge — Capital Shortage, payment $5.38/day over 60 days)
- day 75: Shortage family IV — Lakeside rents a unit in Lakeside (rent $1.73/day)
