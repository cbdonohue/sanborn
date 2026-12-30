# Sheet 35 model test, 2026-12-30

$4.17 spent, 326 buildings, no failed requests. The answers are not in this repository.

| | Haiku 5.5 | Sonnet 5.6 | Opus 5.6 |
|---|---|---|---|
| First look, batch price | $0.05 | $1.28 | $2.20 |
| Second look | not run | $0.23 (60) | $0.41 (61) |
| Per building, both looks | | $0.0046 | $0.0080 |
| Right against 162 known numbers, after both looks | 36 (first look only) | 145 | 157 |
| Buildings with a number after both looks | 136 | 187 | 195 |
| Stories, blocks 2 / 6 | 81% / 81% | 98% / 98% | 95% / 100% |
| Use, exact wording, blocks 2 / 6 | 29% / 62% | 88% / 97% | 79% / 97% |

The known numbers began as an earlier Opus reading that was then corrected by eye, so they lean
toward Opus. Every number the two models disagreed on, and every number not in that list, was
therefore looked at again on the scan. For Opus:
- wrong: 0045, 0090 (a neighbor's number), 0121, 0148 (first digit unreadable), 0210 (611 read as 617)
- not settled: 0116 (105 1/2 or 705 1/2)
- 0009, 0236 and 0243 count as wrong above, but the scan supports Opus
- only 0210 and 0116 were wrong or doubtful without being flagged; Sonnet disagreed on both
Opus's lower "use" score in block 2 is wording ("ice cream fac.", "steam print"), not meaning.
Numbers that both models read the same way were not all checked again.
