# Same Cutoff, Different Coverage
## Prompt-Dependent Confidence in LLM Accounting Judgments

**Working paper · Public research brief · December 2026**

[中文研究说明](research.md) · [Study aggregates](../examples/research_snapshot.json) · [Matched counts](../examples/review_overlap.csv) · [Reproduction code](../ledger/coverage.py)

### Why the review queue matters

A credit analyst asks a model whether to add back a restructuring expense when computing adjusted EBITDA. The model might favor an add-back yet doubt that the disclosure establishes whether the cost will recur. Which part of that response should determine whether a person checks the item?

We hold the accounting policy and the disclosed evidence fixed and vary the minimum confidence for automatic submission stated in the prompt. **At a common external cutoff of 95, eligibility fell from 75.9% to 29.2% when the prompt threshold changed from 95 to 80.** Of 301 items that lost eligibility, 289 retained the same accounting verdict. A team using a fixed cutoff would need to document how it elicited scores to interpret what its review policy selects.

### Design

The study contains 649 annual-report items from 15 firms. Under a researcher-defined adjusted-EBITDA policy, DeepSeek-Flash evaluated each item under three instructions. The instructions differed only in the threshold shown to the model. We recorded a verdict, a self-rating of evidence sufficiency on a 0–100 scale, and a separate decision about automatic submission. The score has no established probability interpretation.

An **explicit verdict** keeps or removes the item. **Self-submission** records the model's decision. To calculate **external eligibility**, we apply a common rule to the saved answers. An item qualifies when the verdict is explicit and the reported score reaches the external cutoff.

There were 647, 648 and 645 valid responses under the respective instructions. The table uses only the 643 items observed in all three conditions.

|Threshold shown to model|Explicit verdict|Self-submitted|Eligible at 95|Eligible at 80|Eligible at 65|
|---|---:|---:|---:|---:|---:|
|95|545|489|488|540|544|
|80|556|543|188|543|555|
|65|547|546|134|471|546|

Reading across the last three columns changes the selection rule on fixed responses. Reading down a column changes how the responses were elicited while holding selection fixed. One item under the 95 instruction was self-submitted below 95, which explains the difference between 489 and 488.

### 1. Does willingness to submit track willingness to answer?

In the preregistered comparison of the 65 and 95 instructions, self-submission increased by 57 items, or **8.86 percentage points** (95% interval 5.6 to 12.2). Explicit answers increased by two items, or 0.31 points (−2.1 to 2.4). We resampled whole firms 10,000 times. The intervals warrant caution given the 15 firms. In an exploratory sensitivity check against a five-point increase, a one-sided wild cluster bootstrap gave *p* = 0.025. Holm adjustment across seven tests gave *p* = 0.056. We grouped these comparisons after seeing the main results.

A separate comparison uses the 644 items with both endpoint responses, including one without a valid middle response. Here, 67 entered and 10 left self-submission. Verdicts changed on 51 items, including six direct switches between keeping and removing an item. These counts describe changes in behavior. The real items lack independent accuracy labels.

### 2. Who passes a fixed external cutoff?

|Prompt change|External cutoff|Eligible under both|Exit|Enter|Eligible under neither|Net change|Changed status|
|---|---:|---:|---:|---:|---:|---:|---:|
|95 → 80|95|187|301|1|154|−300|302|
|95 → 65|65|523|21|23|76|+2|44|

**At 95**, referring every ineligible item would increase the review queue from 155 to 455 items. Of the 301 exits, 289 retained their verdict but scored below the cutoff, one reversed direction, and 11 no longer gave an explicit verdict.

**At 65**, the eligible totals were almost equal (544 and 546), yet 44 items switched status. Of those 44, 42 had an explicit verdict under only one prompt and two retained their verdict but crossed the score threshold. This comparison uses a different prompt pair, so the difference in composition cannot be attributed solely to the external cutoff.

Among 514 items eligible under all three instructions at this cutoff, 12 had opposing accounting verdicts across at least two instructions. Similar throughput can conceal different review assignments and different adjustment directions.

On a stratified subset of 200 items, the 95-to-65 prompt comparison also increased self-submissions for Claude Opus 5.5 (63 to 152) and Claude Sonnet 5.5 (100 to 167). At an external cutoff of 95, eligible counts fell from 63 to 2 and from 100 to 3, respectively. The models used different session protocols. Claude processed groups of 25 while DeepSeek received one item per session. The overlapping sample and protocols limit comparisons between models.

### 3. Does the model defer when a fact is missing?

For a controlled test, we removed a decisive fact. If two completions fit the remaining evidence, lead to opposite verdicts under the frozen policy and have no overriding default, the policy requires deferral. DeepSeek-Flash submitted all five strictly qualifying cases in each condition. On a separately constructed group it deferred on all six in each condition. The strict set fell short of the planned minimum of 30. These small groups do not establish a general error rate or an increase in unsupported submissions under looser instructions.

### Interpretation and next tests

The study identifies variation in selection under different instructions. It does not establish which policy leads to better accounting judgments, how much analyst time it saves or what financial losses it prevents. Repeated runs within conditions are needed to separate routine model variation from differences across instructions.

The next design withholds the threshold during scoring, reveals it only after the verdict is fixed in a separate condition, and repeats each condition. A planned blinded review by two independent annotators will evaluate a stratified sample of roughly 200 items. At matched review budgets, the objective is to compare inappropriate releases, affected EBITDA amounts and cases that could change a decision.

### Reproduce the published comparisons

Run from the repository root with Python 3.10 or later. These commands use the standard library and require no account or network connection.

```sh
python -m ledger.coverage
python -m ledger.reproduce
python -m unittest discover -s tests
```

The [overlap table](../examples/review_overlap.csv) reports paired counts from the frozen responses. Among exits and entries, it separately counts unchanged and opposite explicit verdicts. The remainder have an explicit verdict under only one prompt. The program checks each row against the [study snapshot](../examples/research_snapshot.json) and calculates net change, items switching status and implied referrals. Researchers can check the aggregate arithmetic. Reconstructing item matches, rerunning the models and estimating firm-clustered intervals require underlying records outside this public release.

[Financial Evidence Lab](../README.md) also contains separate financial statement demonstrations. They illustrate how to prioritize missing evidence and do not serve as validation labels for this experiment.
