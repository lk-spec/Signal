# Evaluating retrieval

Run `python evaluate_studio.py` to regenerate both result files. Use the Evaluation page to compare each question, returned IDs and expected texts. The development fixture was used while iterating on earlier versions. The second fixture was written after the ranking rules were implemented and informed the default engine choice. Both use synthetic examples and AI-authored relevance labels. Neither is a blinded human study.

| Fixture | Method | Recall@3 | Top 1 | Abstention |
|---|---|---:|---:|---:|
| Development | Keyword | 69.4% | 72.2% | 100% |
| Development | Neural | 100% | 94.4% | 100% |
| Development | Hybrid | 97.2% | 94.4% | 100% |
| Paraphrases | Keyword | 7.7% | 7.7% | 75% |
| Paraphrases | Neural | 92.3% | 92.3% | 100% |
| Paraphrases | Hybrid | 92.3% | 80.8% | 75% |

The development set has 20 documents and 22 questions. The challenge set has 30 documents and 34 questions. It emphasizes vocabulary mismatch, which specifically disadvantages literal search. A change of one answer on the eight negative examples shifts abstention by 12.5 percentage points.

Recall@3 averages the fraction of expected IDs in the first three results per answerable query. Top 1 measures whether the first returned report is relevant. Correct abstention means returning zero hits on an unrelated question. Timing includes query encoding and ranking for every mode on a warm CPU, excluding HTTP, document encoding, database access and generation. Treat the milliseconds in the JSON files as run-specific.

## Failure analysis

“Performance on big datasets” missed both slow project opening and table rendering. “Sensitive internal feedback exposed to customers” also missed a private-note leak. These matter because a high aggregate can conceal a serious missed report. A follow-up should vary the threshold on a separate calibration split and measure false negatives by impact. Preserve the original fixture before experimenting.

## Generation checks

The test suite injects a valid citation, an invented ID and a mismatched quote. These are deterministic checks on the output validator. Actual model hallucination frequency, answer usefulness and generation latency remain unmeasured. A future blinded review should score each generated claim against the complete source, including contradicting reports.
