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

## Five implementation sessions

### 1. Fixing ledger

Implement `FixingLedger.ingest`. Tape order is receipt order, with contiguous sequence numbers beginning at 1. Publication day is inclusive. Identical redelivery is idempotent even after later events. A reused ID with different content, sequence gap or decreasing receipt day is invalid. Validate before committing, so a corrected event can reuse a rejected sequence.

Each (asset, fixing day) has a mark and version. Official prints use version 1 and revisions use higher versions. A higher version may arrive first. Stale versions are ignored. A conflicting price for the current official version is invalid. A version-only change updates the mark without dirtying its numeric price. A fallback is version 0. If the slot is empty, freeze the latest effective price of the same asset on a strictly earlier fixing day, as known at receipt. Use the asset anchor if none exists. Later revisions to the source cannot rewrite that frozen value. An official print for the fallback slot supersedes it. Compare every prefix against the reference projection. The example tape exercises fallback, late print and revision over three days.

### 2. Compressed running-average lattice

Implement `lattice` using the same daily tree as the reference. With h = 1/365 and annual vol v, the up factor is u = exp(v sqrt(h)), down is 1/u, and the up probability is 1/(1+u). This zero-rate tree preserves the expected spot. For v = 0 all paths give the current spot. A gap of three calendar days takes three transitions even if only the last day fixes. The exhaustive reference is exact for this discrete pricing law up to floating-point roundoff.

Track spot node and accumulated weighted contribution. Compress only the average dimension at each node. Return PV, a dollar error bound and measured peak live states on a single time level. A cap of B bins permits at most (t+1)B states at day t. The 12-step fixture requires error at most $0.01 with 257 bins at $100 spot. Additional grids of 4 and 32 bins exercise coarse compression.

### 3. Error bound and conditional Greeks

Derive a bound for the actual merging or interpolation rule you implement. Use USD units throughout the proof or show the conversion from weighted sums. For example, a projection that perturbs each path contribution by at most e per step can propagate the accumulated perturbations through a 1-Lipschitz payoff. Include every projection, even on a non-fixing day if your method projects there. Include endpoints or account for clipping. A difference between successive grids alone cannot certify error. On the 257-bin fixture the reported bound must also be at most $1.00.

Implement delta per $1 spot and vega per 1.00 absolute annual vol. Hold historical prices fixed on both bump legs. Document bumps and behavior at zero vol, payoff kinks and the upper limit of the supported vol range. Compare the live-window result with the one-step analytic derivative and settled risk with literal zeros.

### 4. Conditioned scenario reconciliation

Use the supplied streaming Monte Carlo as a separate pricing route. Each scenario contains one full future path per active asset. Options on the same asset reuse that path. The three synthetic asset streams are independent. Prefix fixings are constants. Preserve each option's standard error and retain zero variance for settled cashflows.

Run `python3 -m settlementwindows.reconcile --bins 65` after implementing the lattice. Add `--rows` for the 600 per-option records. The report compares each price gap with a 95% pointwise normal half-width and the lattice bound. A separate simultaneous check uses each payoff's attainable range and a Hoeffding bound with a union bound over the book. This check allows for dependence across contracts and can be conservative. Inspect interval widths as well as misses. The run fails on a simultaneous miss. A particular 2,000-scenario sample can miss a confidence band even with a correct implementation.

### 5. Incremental repricing and replay

Implement `Portfolio` with an index from (asset, fixing day) to contract IDs. Cache quotes by ID. At a frozen valuation close, an incoming same-day revision should recompute exactly those contracts referencing a changed effective price, including settled contracts. A duplicate, stale or version-only event should produce zero valuation calls. The supplied milestone records the actual calls via the price callback and compares every cached quote to a fresh full reprice. A move to a new valuation day or a market shock needs an explicit rebuild in this starter.

Compare tape, effective state and sorted quote hashes on independent replays. Hash canonical records and encode float PVs with `float.hex()` for same-runtime comparison. Time initial build, incremental updates and full rebuilds separately on the 600-contract book, with wall time and number of contracts repriced. Run `python3 -m settlementwindows.replay_benchmark --size 600 --bins 65` after completing the portfolio. It compares actual valuation calls and every cached quote at four successive arrivals, then rebuilds from the tape. Report the Python version alongside the output.

## Run one milestone at a time

```bash
python3 -m unittest discover -s milestones -p 'test_01*.py' -v
python3 -m unittest discover -s milestones -p 'test_02*.py' -v
python3 -m unittest discover -s milestones -p 'test_03*.py' -v
python3 -m unittest discover -s milestones -p 'test_04*.py' -v
python3 -m unittest discover -s milestones -p 'test_05*.py' -v
```

## Hand calculation and desktop limits

A two-fixing SOL call has $100 strike and weights 1 and 3. The first print is $80. The market spot is $100 with one step left, and u is 1.25. The last price is $125 or $80. The averages are $113.75 and $80. Only the up branch pays, and it occurs with probability 4/9. The call is worth **$55/9**. If the final price actually prints at $120.01, the average is $110.0075 and the payoff is $10.0075, whatever happens to spot afterward.

Exact enumeration grows as 2 to the power of the number of pending calendar days. The reference refuses stochastic windows beyond 16 daily steps by default. Use it on short fixtures. For the full book, use a bounded grid and stream the 2,000 scenarios. The latter requires one path and per-option statistics in memory. The project needs no GPU, exchange credentials, services, or external data.
