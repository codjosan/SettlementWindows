# SettlementWindows

Price a crypto option as its daily fixing window fills. A published price contributes a known weighted amount. Each future fixing still moves with the asset, and future fixings on the same asset share a price path. A later official revision can change a fully fixed payoff even when its spot delta and vega are both zero.

## Run the starter

Use Python 3.11+ from the extracted SettlementWindows directory. Everything runs offline using the standard library.

```bash
python3 -m unittest discover -s tests -v
python3 -m settlementwindows demo
python3 -m settlementwindows benchmark --scenarios 2000
```

The baseline contains 20 passing tests. With book seed 1729, the benchmark constructs 200 BTC, 200 ETH and 200 SOL options. At the close of day 6, 108 contracts are fully fixed. With path seed 2718 the sum of the 600 unit PV estimates rounds to 349974.854838 USD on CPython 3.12. Runtime is reported separately. These are synthetic prices. The book contains one unit of each contract.

## What's ready

| Module | Runnable today |
| --- | --- |
| contracts.py | Terms, payoff definitions, weighted state and exact rational settlement |
| ledger.py | Append-only tape, full-scan reference projection, canonical tape and state hashes |
| reference.py | Exhaustive short-window path price, including non-fixing days |
| simulation.py | Conditioned Monte Carlo, shared paths per asset, per-option mean and standard error |
| sample.py | Seeded book with equal and unequal weights, prints, late arrivals and revisions |
| engine.py | Public interfaces and fully fixed lattice/risk branches |
| reconcile.py | Full-book comparison command, ready to use once live-window lattice pricing is implemented |

The work to complete is indexed ledger ingestion, the compressed lattice and its bound, live-window Greeks, and the incremental portfolio. The milestone tests exercise these interfaces and initially raise `NotImplementedError`. The five sessions below can be built in order.

## Contract and clock conventions

USD per unit, one underlying asset per option, daily close observations, zero interest and carry, no discount or additional payment delay. The market quote is an independent input at the valuation close. Revising a historical fixing leaves that quote alone. A day is an integer on a synthetic 365-day clock.

For relative positive integer weights w and total W, store the known numerator F as an integer sum of cents times weight. An omitted weight vector means all ones. The final USD average is (F/100 + sum of future USD spot times weight) / W. Keep the original W when fixing dates pass. At valuation close, every scheduled day at or before the cutoff must have an effective price. An overdue missing price raises an error until a print or fallback arrives. Future tape arrivals cannot enter an earlier snapshot.

| Shape | Cash payoff on final USD average A |
| --- | --- |
| Call | max(A − K, 0) |
| Put | max(K − A, 0) |
| Capped call | min(max(A − K, 0), H − K) |
| Collar | max(K − A, 0) − max(A − H, 0), the signed option legs of a protective collar |

K and H above are in USD. Contract input strikes and ledger prices are integer cents. The collar excludes the underlying holding and its upside leg can produce a negative cashflow. All four payoffs have absolute slope at most one.


## Hand calculation and desktop limits

A two-fixing SOL call has $100 strike and weights 1 and 3. The first print is $80. The market spot is $100 with one step left, and u is 1.25. The last price is $125 or $80. The averages are $113.75 and $80. Only the up branch pays, and it occurs with probability 4/9. The call is worth **$55/9**. If the final price actually prints at $120.01, the average is $110.0075 and the payoff is $10.0075, whatever happens to spot afterward.

Exact enumeration grows as 2 to the power of the number of pending calendar days. The reference refuses stochastic windows beyond 16 daily steps by default. Use it on short fixtures. For the full book, use a bounded grid and stream the 2,000 scenarios. The latter requires one path and per-option statistics in memory. The project needs no GPU, exchange credentials, services, or external data.
