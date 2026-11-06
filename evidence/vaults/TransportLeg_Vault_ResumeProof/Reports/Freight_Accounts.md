# Freight accounts (per transfer class)

Layer cash and backbone cash are never summed. Each LegTransfer moves shipper Company cash to operator layer cash (freight, taxed) or buyer Company cash to shipper Company cash (buffer sale, taxed). Holding fees go untaxed to the town treasury.

| class | transfers | gross | tax | net |
|---|---|---|---|---|
| buffer_sale | 20 | $781.32 | $66.41 | $714.91 |
| freight:spot | 15 | $358.73 | $32.29 | $326.45 |

## Transfer records

- day 42: freight:spot shipment ship_0001: shipper company_0038 -> operator operator_0026: gross $25.50, tax $2.30, net $23.21
- day 43: freight:spot shipment ship_0002: shipper company_0038 -> operator operator_0027: gross $25.54, tax $2.30, net $23.24
- day 44: freight:spot shipment ship_0003: shipper company_0038 -> operator operator_0026: gross $25.55, tax $2.30, net $23.25
- day 45: freight:spot shipment ship_0004: shipper company_0038 -> operator operator_0026: gross $25.57, tax $2.30, net $23.27
- day 46: freight:spot shipment ship_0005: shipper company_0038 -> operator operator_0026: gross $25.63, tax $2.31, net $23.32
- day 46: buffer_sale shipment ship_0001: shipper company_0038 -> operator -: gross $18.17, tax $1.54, net $16.62
- day 46: buffer_sale shipment ship_0001: shipper company_0038 -> operator -: gross $32.07, tax $2.73, net $29.35
- day 47: freight:spot shipment ship_0006: shipper company_0071 -> operator operator_0026: gross $25.63, tax $2.31, net $23.33
- day 47: buffer_sale shipment ship_0002: shipper company_0038 -> operator -: gross $50.23, tax $4.27, net $45.96
- day 48: freight:spot shipment ship_0007: shipper company_0074 -> operator operator_0025: gross $25.63, tax $2.31, net $23.33
- day 48: buffer_sale shipment ship_0003: shipper company_0038 -> operator -: gross $22.38, tax $1.90, net $20.48
- day 48: buffer_sale shipment ship_0003: shipper company_0038 -> operator -: gross $27.85, tax $2.37, net $25.48
- day 49: freight:spot shipment ship_0009: shipper company_0075 -> operator operator_0027: gross $25.83, tax $2.32, net $23.50
- day 49: buffer_sale shipment ship_0004: shipper company_0038 -> operator -: gross $45.33, tax $3.85, net $41.47
- day 50: freight:spot shipment ship_0011: shipper company_0071 -> operator operator_0027: gross $25.83, tax $2.32, net $23.51
- day 50: buffer_sale shipment ship_0005: shipper company_0038 -> operator -: gross $40.94, tax $3.48, net $37.46
- day 51: freight:spot shipment ship_0013: shipper company_0071 -> operator operator_0025: gross $25.83, tax $2.33, net $23.51
- day 51: buffer_sale shipment ship_0006: shipper company_0071 -> operator -: gross $41.17, tax $3.50, net $37.67
- day 52: buffer_sale shipment ship_0007: shipper company_0074 -> operator -: gross $39.15, tax $3.33, net $35.83
- day 53: freight:spot shipment ship_0017: shipper company_0088 -> operator operator_0025: gross $17.76, tax $1.60, net $16.16
- day 53: freight:spot shipment ship_0015: shipper company_0075 -> operator operator_0025: gross $31.04, tax $2.79, net $28.24
- day 53: buffer_sale shipment ship_0009: shipper company_0075 -> operator -: gross $38.06, tax $3.24, net $34.83
- day 54: freight:spot shipment ship_0019: shipper company_0091 -> operator operator_0025: gross $17.79, tax $1.60, net $16.19
- day 54: buffer_sale shipment ship_0011: shipper company_0071 -> operator -: gross $3.11, tax $0.26, net $2.85
- day 54: buffer_sale shipment ship_0011: shipper company_0071 -> operator -: gross $34.87, tax $2.96, net $31.91
- day 55: freight:spot shipment ship_0021: shipper company_0088 -> operator operator_0026: gross $17.79, tax $1.60, net $16.19
- day 55: buffer_sale shipment ship_0013: shipper company_0071 -> operator -: gross $25.67, tax $2.18, net $23.49
- day 55: buffer_sale shipment ship_0013: shipper company_0071 -> operator -: gross $12.30, tax $1.05, net $11.25
- day 56: freight:spot shipment ship_0023: shipper company_0088 -> operator operator_0027: gross $17.80, tax $1.60, net $16.20
- day 56: buffer_sale shipment ship_0017: shipper company_0088 -> operator -: gross $70.00, tax $5.95, net $64.05
- day 57: buffer_sale shipment ship_0015: shipper company_0075 -> operator -: gross $70.00, tax $5.95, net $64.05
- day 57: buffer_sale shipment ship_0019: shipper company_0091 -> operator -: gross $30.95, tax $2.63, net $28.32
- day 57: buffer_sale shipment ship_0019: shipper company_0091 -> operator -: gross $39.05, tax $3.32, net $35.73
- day 58: buffer_sale shipment ship_0021: shipper company_0088 -> operator -: gross $70.00, tax $5.95, net $64.05
- day 59: buffer_sale shipment ship_0023: shipper company_0088 -> operator -: gross $70.00, tax $5.95, net $64.05
