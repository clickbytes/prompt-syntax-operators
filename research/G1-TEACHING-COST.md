# Teaching cost in the G1 client series

The eight tasks each received taught ASCII (D), untaught ASCII (D0), taught names (C), human English (B) and canonical English (E) in separate sessions. The table gives signed differences summed across the eight matched tasks on 2026-12-09. A positive token count means the first strategy used more tokens. Output includes reasoning tokens.

| First minus second | Uncached input tokens | Cached input tokens | Output tokens | Additional target passes |
| --- | ---: | ---: | ---: | ---: |
| D minus D0 | +6,491 | −7,296 | +721 | +2 |
| D minus B | +5,364 | −7,296 | +845 | −1 |
| C minus B | −15,401 | +14,592 | +27 | −1 |
| E minus B | +6,232 | −7,296 | −10 | 0 |

With the legend, ASCII gained target passes on options, priority and the unresolved claim and lost one on the reversed source. The raw client input total fell by 805 tokens across the eight D versus D0 requests even though the taught messages included more text. The change in cached and uncached input ran in opposite directions. The client measured the entire request, including its runtime context. These data cannot isolate a token price for the legend itself.

If input, cache-read and output unit prices are supplied, multiply each signed token component by its own unit price and add the three products. For example, the observed D versus B cost difference is 5,364 times the uncached input price minus 7,296 times the cached input price plus 845 times the output price. This expression describes the observed client requests. A break-even reuse count additionally requires a controlled repeated-prefix series and an explicit accounting rule for the setup cost.

Run `python analysis/teaching_cost.py` from research to regenerate the complete per-task differences using the frozen keys, observation archive and adjudicated ratings. Eight development pairs with differing cache hits provide no basis for promoting a notation on cost alone.
