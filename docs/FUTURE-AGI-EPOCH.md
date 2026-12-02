# Future AGI Run Epoch

The Lab validates a proposed Run Epoch configuration and checks the evidence
before a candidate goes to human review. Future AGI runs the optimization and
holds the candidate. The Lab CLI operates on local JSON, makes no network
requests, and requires no credentials.

## Reproduce locally

```bash
python -m pip install -e .
evals-lab-epoch plan --plan examples/epoch-plan.json --output reports/epoch-plan.json
evals-lab-epoch review --plan examples/epoch-plan.json \
  --evidence examples/epoch-evidence.json --output reports/epoch-review.json
python -m unittest discover -s tests -p test_epoch.py -v
```

Both example commands exit 0. The fixture has 12 selected failures, four
held back from the locked test split, and two protected scenarios. The
candidate, check results, spend, and timing are fabricated. Exit 2 means
a plan or result was blocked. Exit 1 means the input could not be processed.

## Operate against a real environment

1. Connect the agent source to a Future AGI Environment as a GitHub repository
   or code upload. Use the exact source commit for GitHub. Run the environment
   and open **Debug failures** on the finished run. Select known failures to
   fix and passing cases to protect.
2. Copy `examples/epoch-plan.json` into `reports/` and fill it from that run.
   Set `locked_test_cases` to the test split's scenario IDs, or `null` for
   an unlocked run. Set `observed_models` to the measured baseline models
   and include them all in `models`. Set explicit caps in credits and minutes
   and choose a maximum cost in USD per conversation. Run the `plan` command.
3. In **Run Epoch**, apply the exact reviewed settings. Allow **Instructions**
   changes only, keep the specified file locks, and verify the credits and
   time caps in the launch summary. Record the actual settings as
   `launched_settings` in the evidence file. For an unlocked split the
   provider chooses the holdout. With three to eleven selected failures the provider generates
   variations and may require unsaved edits to be resolved first.
4. On **Review an epoch**, export and retain the original JSON privately.
   Populate a local copy of `examples/epoch-evidence.json` with values from
   the actual run and candidate, including the `plan_sha256` from step 2.
   Record the IDs used as `target_scenarios` and `held_back_scenarios`, and put
   the IDs of selected protected scenarios with measured outcomes in
   `protected_checked`. Use `variation_parents` to map each generated scenario
   used in either split to its original ID. Use `{}` when no variations were
   used. Use `unknown` when a provider check lacks telemetry.
   Run the `review` command against the original plan and this evidence.
5. If eligible, inspect the candidate diff, the per-scenario results and any
   custom evaluation regressions in Future AGI. Confirm the correct target
   branch before selecting **Ship**. Follow the repository's PR review process.

## Evidence and limitations

The Lab requires a finished, diagnosed run, at least three selected failures,
and protected scenarios. It accepts a candidate for human review only with
four or more held-back scenarios, all seven provider checks passing, full
coverage of the selected protected cases, zero regressions on them, matching
launch settings, and spend and elapsed time within the plan. The original
selected failures must be covered and the same scenario family cannot appear
in both target and holdout. These are Lab review criteria. Future AGI
can surface results with limited validation or target-only evidence.

The evidence file uses the Lab's versioned schema. The public REST reference
did not document Epoch launch or result endpoints when this integration was
written. The CLI reads manually normalized evidence, so a passing report
depends on correct transcription and comparable runs. The plan digest ties
evidence to the local plan. The comparison against `launched_settings` checks
for drift in the recorded settings. Provider checks for cost and models depend
on measured model calls.
Use supported SDK calls or TraceAI instrumentation where required. Keep raw
exports, credentials, and real scenario identifiers out of commits.

- [Run Epoch configuration](https://docs.futureagi.com/docs/environments/guides/run-epoch)
- [Review an epoch](https://docs.futureagi.com/docs/environments/guides/review-an-epoch)
- [Future AGI REST API reference](https://docs.futureagi.com/docs/api/)
