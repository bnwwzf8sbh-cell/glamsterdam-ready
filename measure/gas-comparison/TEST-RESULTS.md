# Test results

Run locally on 30 Dec 2026.

Command: `python3 -m unittest discover -s tests -v` ([tests/test_results.py](tests/test_results.py)). It checks the recorded run [results/gas-20261230T131417Z.json](results/gas-20261230T131417Z.json).

| Test | Result |
| --- | --- |
| test_phases_on_correct_side_of_fork (all 33 pre receipts before amsterdamTime, all 33 post after) | ok |
| test_every_tx_succeeded (66/66 status 1) | ok |
| test_same_suite_both_phases | ok |
| test_gas_used_within_limit | ok |
| test_markdown_matches_json | ok |

**5/5 passed.** The measurement itself is `python3 -m gascompare.run` against the live testnet: 66 transactions, 0 re-broadcasts. See the README for the table.
