# Zippto Night Owl: final report

## Verdict
**Keep night delivery, but do not run it as it is.** The CFO is right that nights lose money today (about ₹6.3 lakh over 8 weeks). The data does not show that free delivery builds a lasting habit.

## Evidence
| Measure (since 28 Sep) | Night | Day |
|---|---|---|
| Average order value (₹) | 475.08 | 575.30 |
| On-time % | 80.31 | 66.58 |
| Contribution per order (₹) | -21.52 | 97.17 |
| Refund rate (% of GMV) | 2.72 | 1.81 |

- Night is 16.89% of orders. Night repeat rate is 85.72%.
- Stores average 32.7 night orders per store-night. Break-even at the current fee mix is about 47.2.
- By city, per night order: Hyderabad -₹52.14, Gurugram -₹50.65, Mumbai -₹9.41, Bengaluru -₹1.77.

## The free-delivery experiment
- Groups were balanced before launch (3.414 vs 3.408 orders per user).
- Night orders per assigned user: 0.747 free vs 0.650 control, **+14.9%** over 8 weeks.
- **The lift faded** by week: 36.6%, 27.2%, 12.0%, 14.4%, 10.2%, 12.5%, 7.5%, 0.0%.
- Contribution per assigned user (before store cost) was **₹7.47 lower** with free delivery (95% range ₹1.16 to ₹13.77 lower).
- No clear change in day orders (+0.033 per user, range -0.026 to +0.091).

![Weekly](../outputs/weekly_night_orders.png)
![City margin](../outputs/night_cm_by_city.png)

## Recommendations
1. **End free night delivery**, keeping a 10% free-delivery holdout for 4 more weeks to confirm the fade. The extra orders do not pay for the waived ₹25.
2. **Test 2 night stores instead of 4 in Gurugram and Hyderabad.** This saves ₹2.58 lakh per city per 8 weeks. It only works if most orders move to the remaining stores, and on-time % must be watched.
3. **Cut night refunds.** Review the reasons behind them (the data has no reason field) and start recording one.
4. **Set a gate.** After 8 more weeks, keep a city only if night contribution after store cost is zero or better.

Estimated effect of 1 and 2 together: night moves from -₹6.3 lakh to roughly +₹1.5 lakh per 8 weeks. This is a scenario, not a measurement. It assumes control-group ordering and margin, and that no orders are lost when stores close. It excludes refunds.

## Assumptions and limits
- Margin follows `cost_sheet.json`, which does not deduct refunds. If refunds are deducted in full, night contribution is **-₹34.44** per order, and the scenario above would no longer be profitable.
- Refunds are assigned to the period and city of the original order.
- Duplicate count (3,702) covers all raw rows, including refund and test rows.
- There were no empty store-nights; the store-cost formula would include them anyway.
- Only 8 weeks of night data. The experiment tests the fee, not night delivery itself (every user had night access), so it cannot prove night orders are fully new demand.
- A high repeat rate alone does not prove a habit: there is no comparison group without night delivery.
