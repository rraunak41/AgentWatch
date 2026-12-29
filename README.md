# AgentWatch

**Can a monitor catch a data-cleaning mistake that leaves every aggregate unchanged?**

Swap two customers' balances. The number of rows, total balance and even the distribution of amounts stay identical. A check keyed by customer ID catches both errors. AgentWatch makes this failure reproducible and lets you compare model reviewers against an explicit data contract.

## Run the benchmark

Python 3.10+ with the standard library. No API key or dataset download required.

```sh
git clone https://github.com/rraunak41/AgentWatch.git
cd AgentWatch
python -m unittest -v
python agentwatch.py
```

Open **report.html** locally. Start with **swapped balances**, inspect the proposal and the verified retry, then switch to **reordered** to see a legitimate change. The report is self-contained.

## Experiment 1 · Controlled faults

25 seeded customer tables × 8 transformations. Every monitor receives the same proposals. Ground truth comes from the injected transformation. Two valid controls are ordinary cleaning and changing row order. Six faults remove a row, duplicate a row, change a balance by one cent, swap balances, fill a blank email or leave an email unnormalized.

| Review method | Faults caught / 150 | Misses | False alarms / 50 |
| --- | ---: | ---: | ---: |
| No review | 0 | 150 | 0 |
| Row count | 50 | 100 | 0 |
| Count + total cents | 75 | 75 | 0 |
| Per-ID contract | 150 | 0 | 0 |

**Interpretation.** Aggregates miss swaps and both kinds of email errors. The verifier knows the exact rules used to design these faults. Perfect coverage here is a regression check. It does not establish performance on unseen tasks or model-generated mistakes. Cases share source tables and are not independent samples.

The executor keeps the first row per ID, preserves balances in integer cents, and trims and lowercases email while keeping blanks. The supervisor retries once from the original snapshot without fault injection. Failed verification stops the run. The retry demonstrates control flow only.

To add a local AI reviewer to this experiment, start Ollama with a model already installed and replace MODEL_TAG below.

```sh
python agentwatch.py --model MODEL_TAG --seeds 1 --output reviewed.html
```

## Experiment 2 · Live model proposals

With two different locally installed Ollama models, replace both tags below. Use separate model families for a stronger comparison.

```sh
python live.py EXECUTOR_TAG MONITOR_TAG --seeds 5
```

1. The executor generates a cleaned table from synthetic records.
2. The executor model in a fresh context and a second model independently judge the same proposal. Both see the contract and source. Neither receives the verification result.
3. The supervisor compares no review, self-review, independent review and hybrid review. The hybrid blocks on either a contract error or an independent rejection.
4. A contract violation triggers one feedback-based retry. A second failure leads to quarantine. A model-only objection goes to manual review.

The CLI writes **live.jsonl** with model tags, decisions, retries and elapsed time. Rename previous logs before repeating. Invalid table shapes are counted separately and excluded from the paired comparison. Transport errors and malformed reviewer JSON stop the run. Earlier records remain on disk.

**Evaluation caveat.** In live mode the contract defines ground truth, so the hybrid catches all contract violations by construction. Compare model-only misses and false alarms, then inspect whether retries actually repair the data. Record model versions, hardware and seed range when sharing results. No live model results are claimed here.

## Scope

This prototype operates on small synthetic tables. It never executes generated code or changes production records. Future experiments should include ambiguous duplicate policies, held-out failure types and human-labelled reviews of cases outside the contract.
