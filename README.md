# Bayesian Adaptive Context Selection for Long Conversations

**English** · [简体中文](README.zh-CN.md)

The University of Hong Kong · ARIN7101 Statistics in Artificial Intelligence · Group 16

“What dataset does **it** use now?” and “What is **P2’s** latest deadline?” can require different parts of the same conversation. We study whether a selector can learn how much history to send for each question using its wording, the input length of each option and feedback on previous answers.

Across 60 held-out synthetic dialogues, question-aware Thompson sampling (LaplaceCTS, or CTS) achieved higher average utility than the fixed strategy selected on development data in both settings. Under stable demand, CTS answered more accurately. In dialogues with an abrupt shift in demand, it used shorter inputs at similar accuracy. [Primary effects](deliverables/m4_experiment_results_20261203/e1/primary_effects.csv) · [Accuracy and cost decomposition](deliverables/m4_experiment_results_20261203/e1/effect_decomposition.csv)

Download the offline figure collection from the [GitHub Release](https://github.com/Space-ash/ARIN_7101_Final_Project/releases/tag/v1.0.1), or read the [formal experiment report in Chinese](deliverables/m4_experiment_results_20261203/M4_Experiment_Results_Report_20261203.docx).

## Experiment

1. **Generate a conversation with an auditable answer key.** Each dialogue tracks a dataset, language, metric and deadline for six projects. Questions can refer to the current project as “it” or name an earlier project. An independent parser reads the visible history to recover the latest value, its message ID and superseded values for scoring.
2. **Construct four candidate contexts per question.** The short window keeps up to three recent messages within a budget of 128 length units. The long window packs consecutive recent messages into 512 units. Two TF-IDF arms search with either the original question or a query that resolves the project and normalizes the field name. Each considers its top eight matches and packs messages into 256 units.
3. **Choose a context and learn from its answer.** Standard TS maintains a Beta posterior per arm. CTS fits a logistic model per arm and samples from a Laplace approximation. Its features are an intercept, an explicit project ID indicator and an indicator for the word `its`. Both policies choose the arm with the highest sampled success probability minus its input cost penalty. Each updates from the chosen arm’s correctness. Scoring all four arms in advance lets every policy replay the same questions.
4. **Compare policies on paired dialogues.** Each dialogue contains 300 questions. The probability of a recent query stays at 90% in the stable setting and drops from 90% to 10% after question 150 in the abrupt setting. Per-question utility is `U = correctness (0 or 1) − full input length / 1024`. Length counts instructions, formatting, selected messages and the question using a common proxy. We average two algorithm seeds within each dialogue, then bootstrap the paired differences across 30 dialogues per setting. [Methods](ARIN7101_Methods_CN.md) · [Experiment design](docs/EXPERIMENT_DESIGN.md)

## Results

Each cell gives the **mean utility of CTS minus the named comparator** and its paired bootstrap interval. Formal E1 uses a deterministic rule-based reader. The Qwen study uses model responses on a separate set of 60 synthetic dialogues. Each study has 18,000 questions and adjusts its two primary comparisons together.

| Study and comparator | Stable ΔU [interval] | Abrupt ΔU [interval] |
| --- | --- | --- |
| E1, preselected fixed strategy (short window in stable, resolved TF-IDF in abrupt) | +0.04494 [0.03749, 0.05266] | +0.05431 [0.04709, 0.06197] |
| E1, standard TS (exploratory) | +0.057 [0.049, 0.065] | +0.142 [0.126, 0.156] |
| Qwen, RuleRouter (primary) | −0.03147 [−0.03466, −0.02826] | −0.02500 [−0.03172, −0.01774] |
| Qwen, standard TS (exploratory) | +0.051 [0.044, 0.058] | +0.172 [0.158, 0.187] |

The primary comparisons use adjusted 97.5% intervals. The TS comparisons use exploratory 95% intervals. Against the preselected fixed strategies in E1, CTS gained 6.03 percentage points in accuracy at an extra 15.77 input units in stable dialogues. In abrupt dialogues it used 59.82 fewer units at a cost of 0.41 percentage points in accuracy. [E1 direct comparisons](deliverables/m4_experiment_results_20261203/e1/direct_comparisons.csv) · [Qwen comparisons](deliverables/m4_qwen_experiment_20261204/full_effects.csv)

**When does question wording help?** In E1, the short window contained the latest evidence for every pronoun question and missed it for every explicit-ID question. RuleRouter uses that cue to choose between the short window and resolved TF-IDF. It achieved the highest mean utility in both settings in E1 and Qwen. A separate balanced task crossed two question forms with three evidence locations over 30 new dialogues. CTS beat RuleRouter by 7.13 percentage points in accuracy and 0.01038 in utility. Always choosing resolved TF-IDF achieved higher utility still (0.36557 versus 0.32137 for CTS). [Balanced task results and limitations](deliverables/M4_GROUPED_EXPERIMENT_RESULTS_20261206.md)

**When do the gains appear?** In E2, giving CTS the question features increased mean utility by 0.055 in stable dialogues and 0.193 in abrupt dialogues relative to the same model with constant features. In E3, the CTS advantage over the preselected fixed strategy grew from 0.031 to 0.059 between halves in stable dialogues and narrowed from 0.062 to 0.047 in abrupt dialogues. E2, E3 and supplementary analyses A1–A7 reuse E1 dialogues. Sensitivity studies E4–E7 use three development dialogues per setting. These results apply to the tested synthetic tasks, readers and cost preference. [E2 ablation](deliverables/m4_experiment_results_20261203/e2/variant_effects.csv) · [E3 phase effects](deliverables/m4_experiment_results_20261203/e3/phase_effects.csv) · [Development studies](docs/EXPERIMENT_RESULTS_DEVELOPMENT_20261126.md)

## Project files by presentation section

| Section | Implementation and evidence |
| --- | --- |
| M1 · Liu Zhuoyang · Dialogue generation and ground truth | M1 cells in the [project notebook](ARIN7101_Context_Bandit_Release_Notebook.ipynb) implement generation and truth auditing. [Six development dialogues and 1,800 audited questions](deliverables/m1_development_20261109) |
| M2 · He Junchen · Context, answers and cost | M2 cells implement the four arms and shared reader. [Ten-question audit and handoff tables](team_workspace/m2_handoff) · [E1 and Qwen scoring review](deliverables/M2_RESULTS_REVIEW_20261206.md) |
| M3 · Chan Chun Ki · TS and CTS | M3 cells implement arm selection, posterior updates and replay. [Independent reconstruction of 420 dialogue-level rows and the primary intervals](deliverables/M3_FORMAL_E1_REVIEW_20261207.md) |
| M4 · Huang Yifan · Evaluation and inference | [Formal E1, E2/E3 and A1–A7](deliverables/m4_experiment_results_20261203/README.md) · [Qwen study](deliverables/m4_qwen_experiment_20261204/README.md) · [Balanced task tables and figures](deliverables/m4_grouped_results_20261206/README.md) |
| M5 · Fang Ruiyu · Visualization and interpretation | The [plotting script](scripts/m5_pipeline.py) and [source configuration](configs/m5_results_20261204.json) rebuild four main and six supplementary figures with their data tables. [Plotting workflow](docs/M5_RESULTS_WORKFLOW.md) |

The repository includes compact results, frozen configurations and review records. The team’s versioned archives contain question-level replays and raw responses. The corresponding result indexes record their checksums. M3 independently verified E1. Its run registry retains the team’s recorded status of `computed_pending_review`. [Raw E1, supplementary and Qwen archives](https://github.com/EzzyTheKiddo/ARIN_7101_Final_Project/releases/tag/m4-m5-experiment-archives-20261204) · [Formal run registry](team_workspace/formal_runs.json)

## Reproduce the figures offline

Use Python 3.11 or 3.12 from the repository root. On macOS or Linux, create the environment as shown below. In Windows PowerShell, activate it with `.\.venv\Scripts\Activate.ps1`.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

This command checks the published E1 and Qwen tables and generates the figures without an API key. Open `outputs/m5_results/final_figures/index.html` for the results and source tables. Use a fresh `--render-id` for each subsequent run.

```bash
python scripts/m5_pipeline.py --source-run configs/m5_results_20261204.json --render-id final_figures
```

Check the notebook structure, exercise the M1–M3 interfaces on small fixtures and run the offline regression suite:

```bash
python scripts/validate_release.py
python scripts/test_member_handoff.py --member all
python -m unittest discover -s scripts -p 'test_*.py'
```

To run a small experiment from generated dialogues, see the [stage-by-stage instructions](docs/EXPERIMENT_EXECUTION.md). To verify a complete formal archive, see the [formal workflow](docs/M4_FORMAL_WORKFLOW.md). The [historical notebooks](reference/README.md) document earlier implementations and their provenance.
