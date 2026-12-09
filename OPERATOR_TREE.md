# Complete candidate map

The Python registry recognizes five controls and eighteen task or workflow names. All syntax on this page is English or ASCII. Readable controls take an optional strength from 2 to 3. Omitting strength selects level 1.

| Name | Compact levels (1 / 2 / 3) | Meaning and argument |
| --- | --- | --- |
| [brief] | `[.]` / `[..]` / `[...]` | Trim repetition / keep decisive support / shortest complete answer. `[brief 2: 30 words]` equals `[..30]`. The number is a ceiling. |
| [priority] | `[!]` / `[!!]` / `[!!!]` | Preference / high / highest local importance. Bare exclamation runs also work. |
| [depth] | `[??]` / `[???]` / `[????]` | Direct answer / explain mechanism / examine limits. Bare question runs also work. One bare question mark is punctuation. |
| [explore] | `[~]` / `[~~]` / `[~~~]` | Consider alternatives / compare them / seek overlooked options. `[explore 2: 3 options]` equals `[~~3]`. State a shortfall if fewer options are defensible. |
| [evidence] | `[^]` / `[^^]` / `[^^^]` | Identify basis / check material claims / assess conflicts, limits and independence. `[evidence 2: Table 2]` equals `[^^(Table 2)]`. |

| Name | Requested result |
| --- | --- |
| [polish] | Improve diction and grammar. |
| [paraphrase] | Recast the same claims and qualifications. |
| [adapt] | Fit a stated audience or task. |
| [summarize] | Condense supplied material. |
| [sources] | Find relevant sources. |
| [verify] | Give a supported, contradicted or unresolved verdict. Experimental alias `[?=]`. |
| [compare] | Evaluate alternatives against criteria. |
| [ideas] | Generate distinct options. |
| [draft] | Deliver a usable first artifact. |
| [plan] | Order steps and dependencies. |
| [recommend] | Choose an option with a reason. |
| [execute] | Perform authorized work. |
| [research-plan] | Design a protocol, rival explanations and decision gates. |
| [work-breakdown] | Define assignable tasks and acceptance criteria. |
| [assign] | Select profiles and prepare briefs. |
| [adjudicate] | Specify discriminating evidence and unresolved outcomes. |
| [coordinate] | Track and integrate authorized work. |
| [action] | Emphasize a usable result or next step. |

## Composition and scope

Each suffix cluster applies to one instruction line. Order within it is immaterial. Strongest level wins within a family, word ceilings take the minimum, and conflicting option counts raise an error. Evidence strength stays attached to its own source. `[^(A)][^^^(B)]` requires more scrutiny of B. Equal source names merge at their strongest level. Named verification requests a verdict, while evidence alone can support a different deliverable.

References name artifacts verbatim. Hosts distinguish an available source, a declared future output with a pending producer, an ambiguous name, and a missing source. Use explicit producer names and dependencies in ordinary words. Parsing neither retrieves evidence nor starts workers. Source passages should be passed as literal data. Unknown bracket endings fail parsing in operator mode.

## Examples

```text
Which mechanism fits the observation??? [~~3]
Check whether the denominator changed!!! [^^(Table 2)]
Give the decision and one caveat. [..30]
Assign two independent checks. [assign]
Return the assignments for review before starting work!!!
```

Earlier double-colon and pipe-parenthesis names, bullet budgets and focus parameters are design alternatives. Current count arguments use positive integers and the default units shown above.
