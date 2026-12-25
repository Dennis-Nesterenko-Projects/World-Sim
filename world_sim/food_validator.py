"""Joined food validator (register 6151, food paid leg).

One production validator for food, per town per day, reading raw
records only: food day rows (food_chain), Phase 4 sale rows and
shadow rows and reimbursement/tax rows (market), family ledger
rows (household cash). It shares no helper with the cap, the
pricing, or the payment code -- a validator importing the thing
it checks agrees by construction (6136/6139 precedent).

Terms, exactly as ruled:
1. Physical identity per town-day from the named term list;
   an unknown or missing term fails loud, never dropped. The
   free direct draw (hh_direct) is an explicit unpaid term:
   one channel is paid while most eating stays free, and this
   validator is where that share stays visible.
2. Backing per buy row against the debitable shelf balance
   before the row (a later arrival cannot hide an overdraw),
   plus unbacked as the sum over town-days of the positive
   part of (buys - buys_draw), never netted across towns or
   days.
3. Cash per row: sale price recomputed from the row (clearing
   + handling for a store, clearing for a company), resale
   tax 0.0 exact or the recorded charge-time rates when the
   exemption is disabled, and for the final leg family debit
   == store credit + tax with the rate recomputed from the
   raw tier rates recorded at charge time.
4. Buyer split: distributor sales = store + household +
   company + residual (transport/contract sold_total writers,
   named, legacy household term), a store sale contributes
   nothing to household consumption until the paid shelf
   debit, and store stock in == paid shelf out + closing
   excess.
5. Food shadow by writer/phase; paid quantities carry zero
   shadow (Phase 4 shadow equals the household-shadow sales
   exact, so a paid unit booked beside a shadow row fails).

Unknown link, cash, buyer, or shadow kinds fail loud. The
all-goods shadow-by-good validator is filed to the validator
census by name; it is not built here.
"""

from __future__ import annotations

TOL = 1e-6

DAY_TERMS = {
    "day", "town", "link_on", "open", "production", "buys",
    "buys_draw", "shelf_before_buy", "flow_debit", "ft_in",
    "ft_in_hh", "ft_out_debit", "store_return", "paid_shelf",
    "store_excess", "hh_direct", "inst_filled",
    "settlement_out", "spoiled", "close", "need", "hh_draw",
    "fill_counted", "sales_total", "sale_store",
    "sale_household", "sale_company", "sale_residual",
    "dist_spoiled",
}
SALE_KINDS = {"distributor_sale", "household_shadow"}
BUYER_KINDS = {"store", "household", "company"}
SHADOW_WRITERS = {"phase4_household", "spot_household",
                  "closure_household"}
TAX_KINDS = {"retail_sales_tax"}


def _close(a, b):
    return abs(float(a) - float(b)) <= TOL + 1e-9 * max(
        abs(float(a)), abs(float(b)))


def unbacked_positive_part(day_rows):
    """Sum over town-days of positive (buys - buys_draw).

    Never netted: an overdraw in one town or day cannot be
    hidden by headroom in another (6151, B form binding)."""
    return float(sum(max(0.0, float(r["buys"])
                         - float(r["buys_draw"]))
                     for r in day_rows))


def validate_food(market, food, ledger=None):
    """Return a list of gap strings; empty means clean."""
    gaps = []
    if food is None or market is None:
        return gaps
    day_rows = getattr(food, "food_day_rows", None) or []
    if not day_rows:
        return gaps
    sale_rows = getattr(market, "food_sale_rows", None) or []
    shadow_rows = getattr(market, "food_shadow_rows", None) or []
    tax_rows = getattr(market, "food_final_tax_rows", None) or []
    reimb_rows = getattr(market, "food_reimbursement_rows", None) or []
    buy_rows = [r for r in (getattr(
        market, "distributor_settlements", None) or [])
        if r.get("good") == "food"]

    sales_by = {}
    for r in sale_rows:
        if r.get("kind") not in SALE_KINDS:
            gaps.append(f"food validator: unknown sale kind "
                        f"{r.get('kind')!r} day {r.get('day')}")
            continue
        if r.get("buyer_kind") not in BUYER_KINDS:
            gaps.append(f"food validator: unknown buyer kind "
                        f"{r.get('buyer_kind')!r} day {r.get('day')}")
            continue
        sales_by.setdefault((int(r["day"]), r["town"]), []).append(r)
        # 3. Price recomputed from the row; handling carries the
        # road factor as code has it, nobody asserts a flat fee.
        want_price = float(r["clearing"]) + (
            float(r["handling"]) if r["buyer_kind"] == "store"
            else 0.0)
        if not _close(r["price"], want_price):
            gaps.append(f"food validator: sale price {r['price']} "
                        f"!= clearing+handling {want_price} "
                        f"day {r['day']} {r['town']}")
        if r["buyer_kind"] == "household":
            if float(r["paid"]) != 0.0 or float(r["tax"]) != 0.0:
                gaps.append(f"food validator: household shadow "
                            f"sale carries cash day {r['day']}")
        else:
            if float(r["paid"]) > float(r["qty"]) * float(r["price"]) + TOL:
                gaps.append(f"food validator: paid exceeds qty x "
                            f"price day {r['day']} {r['town']}")
            rates = sum(float(v) for v in
                        (r.get("tier_rates") or {}).values())
            tax = float(r["tax"])
            # Resale-exempt 0.0 exact, or exactly the recorded
            # charge-time rates when the exemption is disabled
            # (all-off). Anything between is a leak.
            if tax != 0.0 and not _close(tax, float(r["paid"]) * rates):
                gaps.append(f"food validator: distributor_sale tax "
                            f"{tax} neither 0.0 nor paid x rates "
                            f"day {r['day']} {r['town']}")
        if float(r["qty"]) > float(r["item_before"]) + TOL:
            gaps.append(f"food validator: sale exceeds item "
                        f"day {r['day']} {r['town']}")

    shadow_by = {}
    for r in shadow_rows:
        if r.get("writer") not in SHADOW_WRITERS:
            gaps.append(f"food validator: unknown shadow writer "
                        f"{r.get('writer')!r} day {r.get('day')}")
            continue
        shadow_by.setdefault((int(r["day"]), r["town"],
                              r["writer"]), 0.0)
        shadow_by[(int(r["day"]), r["town"], r["writer"])] += float(r["qty"])

    buys_by = {}
    for r in buy_rows:
        buys_by.setdefault((int(r["day"]), r["town"]), []).append(r)

    for r in day_rows:
        day, town = int(r["day"]), r["town"]
        if set(r) != DAY_TERMS:
            gaps.append(f"food validator: day terms {sorted(set(r) ^ DAY_TERMS)} "
                        f"day {day} {town}")
            continue
        # 1. Physical identity, free draw explicit. ft_in is the
        # read-only transport-leg arrival term (declared
        # pre-code; the leg is outside this lane's closed set).
        want = (float(r["open"]) + float(r["production"])
                - float(r["buys_draw"]) - float(r["flow_debit"])
                + float(r["ft_in"]) - float(r["ft_in_hh"])
                - float(r["ft_out_debit"]) + float(r["store_return"])
                - float(r["paid_shelf"]) - float(r["hh_direct"])
                - float(r["inst_filled"]) - float(r["settlement_out"])
                - float(r["spoiled"]))
        if not _close(r["close"], want):
            gaps.append(f"food validator: physical identity day "
                        f"{day} {town}: close {r['close']} != {want}")
        # 2. Backing before the row.
        balance = float(r["shelf_before_buy"])
        for b in buys_by.get((day, town), []):
            qty = float(b["qty"])
            if qty > balance + TOL and float(r["buys"]) > float(r["buys_draw"]) + TOL:
                gaps.append(f"food validator: buy row {qty} exceeds "
                            f"debitable {balance} day {day} {town}")
            balance -= qty
        if float(r["buys"]) - float(r["buys_draw"]) > TOL:
            gaps.append(f"food validator: unbacked "
                        f"{float(r['buys']) - float(r['buys_draw'])} "
                        f"day {day} {town}")
        # 4. Buyer split.
        split = (float(r["sale_store"]) + float(r["sale_household"])
                 + float(r["sale_company"]) + float(r["sale_residual"]))
        if not _close(split, r["sales_total"]):
            gaps.append(f"food validator: buyer split {split} != "
                        f"sales {r['sales_total']} day {day} {town}")
        rows = sales_by.get((day, town), [])
        for kind, key in (("store", "sale_store"),
                          ("household", "sale_household"),
                          ("company", "sale_company")):
            got = sum(float(x["qty"]) for x in rows
                      if x["buyer_kind"] == kind)
            if not _close(got, r[key]):
                gaps.append(f"food validator: {kind} rows {got} != "
                            f"day row {r[key]} day {day} {town}")
        if r["link_on"]:
            if not _close(r["store_return"], r["sale_store"]):
                gaps.append(f"food validator: store return != store "
                            f"sales day {day} {town}")
            if not _close(float(r["paid_shelf"])
                          + float(r["store_excess"]), r["sale_store"]):
                gaps.append(f"food validator: store in != paid shelf "
                            f"+ closing day {day} {town}")
            want_fill = (float(r["flow_debit"]) + float(r["paid_shelf"])
                         + float(r["sale_household"])
                         + float(r["sale_residual"]))
            if not _close(r["fill_counted"], want_fill):
                gaps.append(f"food validator: store sale counted as "
                            f"consumption before shelf debit day "
                            f"{day} {town}: fill {r['fill_counted']} "
                            f"!= {want_fill}")
            if float(r["sale_household"]) > TOL:
                gaps.append(f"food validator: Phase 4 household "
                            f"food fill with link on day {day} {town}")
        if not _close(r["hh_draw"], float(r["fill_counted"])
                      + float(r["hh_direct"])):
            gaps.append(f"food validator: consumption split day "
                        f"{day} {town}")
        # 5. Paid quantities carry zero shadow.
        p4 = shadow_by.get((day, town, "phase4_household"), 0.0)
        if not _close(p4, r["sale_household"]):
            gaps.append(f"food validator: Phase 4 shadow {p4} != "
                        f"household sales {r['sale_household']} "
                        f"(shadow on paid qty?) day {day} {town}")
        if r["link_on"] and shadow_by.get(
                (day, town, "closure_household"), 0.0) > TOL:
            gaps.append(f"food validator: closure household shadow "
                        f"with link on day {day} {town}")

    # 3 (final leg). Family debit = store credit + tax; tax is
    # the recorded charge-time rates on the funded distributor
    # base only, never on spot (already withheld) and never on
    # the unfunded portion.
    for r in tax_rows:
        if r.get("kind") not in TAX_KINDS:
            gaps.append(f"food validator: unknown tax kind "
                        f"{r.get('kind')!r} day {r.get('day')}")
    for r in reimb_rows:
        day, town = int(r["day"]), r["town"]
        # H3: households pay checkout, family debit dies
        # (0 exact, household_debit carries paid). Legacy
        # rows carry family_debit only.
        if "household_debit" in r:
            debit = float(r["household_debit"])
            if float(r.get("family_debit", 0.0)) != 0.0:
                gaps.append(f"food validator: family debit "
                            f"nonzero on household row "
                            f"day {day} {town}")
        else:
            debit = float(r["family_debit"])
        if not _close(debit, float(r["store_credit"])
                      + float(r["tax_credit"])):
            gaps.append(f"food validator: debit != store + "
                        f"tax day {day} {town}")
        rates = sum(float(v) for v in
                    (r.get("tier_rates") or {}).values())
        if not _close(r["rate"], rates):
            gaps.append(f"food validator: rate != raw tier rates "
                        f"day {day} {town}")
        if not _close(r["tax_credit"],
                      float(r["funded_dist_base"]) * rates):
            gaps.append(f"food validator: final tax "
                        f"{r['tax_credit']} != funded distributor "
                        f"base x rates day {day} {town}")
        if not _close(r["due"], float(r["base"]) + float(r["tax_due"])):
            gaps.append(f"food validator: due != base + tax_due "
                        f"day {day} {town}")
        if not _close(r["tax_due"],
                      float(r["dist_base"]) * rates):
            gaps.append(f"food validator: tax_due on whole diff "
                        f"(spot double-taxed?) day {day} {town}")
        if debit > float(r["due"]) + TOL:
            gaps.append(f"food validator: families overpaid day "
                        f"{day} {town}")
        if not _close(float(r["base"]) - float(r["store_credit"]),
                      r["base_shortfall"]):
            gaps.append(f"food validator: base shortfall day "
                        f"{day} {town}")
        credits = sum(float(v) for v in
                      (r.get("tier_credits") or {}).values())
        skipped = sum(float(v) for v in
                      (r.get("tier_skipped") or {}).values())
        if not _close(credits + skipped, r["tax_credit"]):
            gaps.append(f"food validator: tier split != tax day "
                        f"{day} {town}")
    # Ledger family tax rows (good=food) reconcile to the tax
    # rows; a dropped or doubled ledger leg fails here.
    if ledger is not None and tax_rows:
        led = {}
        for r in getattr(ledger, "debit_rows", None) or []:
            if (r.get("edge") == "family_to_government_tax"
                    and r.get("good") == "food"):
                k = (int(r["day"]), str(r["town"]))
                led[k] = led.get(k, 0.0) + float(r["amount"])
        want = {}
        for r in tax_rows:
            k = (int(r["day"]), str(r["town"]))
            want[k] = want.get(k, 0.0) + float(r["tax"])
        for k in set(led) | set(want):
            if not _close(led.get(k, 0.0), want.get(k, 0.0)):
                gaps.append(f"food validator: ledger food tax "
                            f"{led.get(k, 0.0)} != tax rows "
                            f"{want.get(k, 0.0)} {k}")
    return gaps
