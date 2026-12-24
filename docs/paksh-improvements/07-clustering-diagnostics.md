# 07 Clustering diagnostics

**Decision: production grouping is unchanged.** Thresholds, merge cap and quotas are exactly as before.

- 31 near-duplicate pairs among recent stories show some under-merging. The same data has two very large stories, so loosening the threshold would risk the opposite error.
- There is no independently labelled set recent enough to prove a change is better. Without one, a change would be a guess.
- Reader-facing help instead: overlapping stories are folded under one entry on Coverage Gaps, without altering data.

Next step if wanted: have a person label about 200 story pairs as same or different, then compare thresholds on a database copy.
