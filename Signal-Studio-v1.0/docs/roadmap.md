# Engineering experiments

## Measure missed high-impact reports

The challenge set includes an unreturned privacy-related report. Obtain an independently annotated evaluation set with source permissions. Tag important failure classes. Compare keyword fallback, neural thresholds and reranking under a fixed limit on irrelevant results. Publish a confusion table and example failures.

## Test human decisions

Ask two reviewers to label whether each proposed product change is justified by the cited records. Include contradictory evidence. Compare agreement, edits needed and time to decision with and without optional model suggestions. Log model and prompt versions without copying sensitive feedback.

## Scale retrieval

Benchmark exact and indexed pgvector retrieval at 1k, 10k and 100k records. Measure indexing cost, memory, p95 latency and recall against exact search. Restrict candidates by workspace before ranking. Preserve isolation tests and define a re-embedding policy before changing models.

## Close the feedback loop

Map saved decisions to an outcome metric, release date and follow-up window. Track how often the original issue reappears after rollout. Distinguish sample composition changes from genuine improvements before claiming impact.
