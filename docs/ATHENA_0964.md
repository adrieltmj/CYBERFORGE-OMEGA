# ATHENA 0.96.4 — robust descriptive statistics

Base: 4e4b63b9b8ec5c44849d56d504191b55faa3aa70.

Adds table_robust_statistics (up to 16 numeric columns): type-7 quartiles,
median, IQR, unscaled median absolute deviation, population variance,
Tukey fences and original zero-based outlier row indices. Null exclusion
per column; empty results explicitly null; zero-IQR rule retained and
flagged. Adds table_correlations (up to 8 numeric columns): covariance
(sample or population denominator), Pearson, Spearman with average tie
ranks, pair counts, pairwise or complete-case missing-value policy.
Undefined correlation and fewer than two paired observations return
null. Exact rational intermediate calculations of stored values,
Float64 summaries. Pairwise deletion may produce a non-PSD matrix;
no PSD certification, inference, p-values, causality or automatic
outlier removal. Verified table digest, existing table budgets.
Seven tests authored, not executed. No new dependencies.
94 registered operations, 10 ATHENA, 8 and 16 admission credits.
Studio candidate 0.96.4; compilation deferred. Next: ETL/ELT pipelines.
