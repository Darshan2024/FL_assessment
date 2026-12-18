# Helios Instruments — Delivery Date Service

> **Submission:** everything below the line further down is the original brief, left as it was (its "11 pass, 10 fail" describes the starter). For what I changed and the D1/D2 decisions, see [WRITEUP.md](WRITEUP.md) and [decisions.md](decisions.md).

## How to run the submission

Python 3.11+. From the repo root:

**1. Set up and test**

```bash
cd starter/python
python -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
pytest -v                          # expect: 42 passed
```

**2. Start the demo API** (it keeps running in this terminal)

```bash
python -m edd.api                  # serves http://localhost:8080
PORT=8081 python -m edd.api        # if 8080 is taken (PowerShell: $env:PORT=8081; python -m edd.api)
```

It prints any data issues it finds (rule ties, SKUs without rules, unmapped methods) at startup.

**3. Send a cart** (in a second terminal, from `starter/python`; use your port)

```bash
curl -s localhost:8080/quote --data-binary @demo/A1.json    # Windows: curl.exe, same arguments
```

Sample carts in `demo/`: `A1`, `C2`, `C3`, `D1`, `D2`. Expected:

| Cart | Result |
|---|---|
| A1 | `order_edd` 2026-09-11 from WH-US-WEST |
| C2 | 2026-10-26 (backordered; clock starts at the 2026-10-12 receipt at WH-DE) |
| C3 | 2027-01-14 (slowest of two lines) |
| D1 | 2026-09-22 from WH-DE, with a note naming the rule conflict |
| D2 | `order_edd` null, `indicative_order_date` 2026-09-28, out-of-stock message |

---

You've inherited a service. Your job is to make it work right, and with new requirements.

Read the case study deck first — it has the business context. This file is the
mechanics.

---

## What's here

```
README.md                  this file
DATA_README.txt            column dictionary for every data file
acceptance_cases.json      the test cases your service has to handle
starter/python/            starter repo, Python 3.11+
starter/typescript/        starter repo, Node 20+
*.csv, load.sql            the data, also loadable into DuckDB
helios.duckdb              prebuilt DuckDB database, if you want SQL
```

Pick **either** starter. They are the same service in two languages, wired to the
same acceptance cases. We have no preference between them — use whichever you'd
be faster in.

## Getting started

**Python**

```bash
cd starter/python
pip install -r requirements.txt
pytest -v            # 11 pass, 10 fail
python -m edd.api    # optional HTTP wrapper on :8080
```

**TypeScript**

```bash
cd starter/typescript
npm install
npm test             # 11 pass, 10 fail
npm start            # optional HTTP wrapper on :8080
```

## The task

`edd/service.py` / `src/service.ts` computes a delivery date. It handles the easy
path. It does not handle:

- business days (it counts calendar days)
- the warehouse cutoff time, or timezones
- warehouse holidays, or the site that works Saturdays
- rule priority, or rules that tie at the same priority
- SKU/destination/method combinations with no rule at all
- stock — about one line in five at Helios is a backorder
- multi-line orders (it promises the first line's date for the whole order)
- storefront shipping codes that map to nothing (the row exists; the mapping is blank)

Every TODO in the code points at one of these. `acceptance_cases.json` turns them into cases and the test
suites are already wired to it: nine cases carry an expected date, and two do
not.

**Two cases (D1, D2) have no expected value.** They're the ones with no right
answer — a rule conflict with no tiebreak, and a backordered item with no
inbound receipt date. Decide what the service should do, implement it
deterministically, replace the placeholder assertion with a real one, and tell us
why in your write-up. Those two are the most interesting part of this exercise.

You may restructure or replace anything, including throwing the starter away.

## Time

**Aim for two hours.** If you're out of time with cases still red, stop and write
down what you'd do next — we'd rather see four cases done well and an honest gap
list than eleven done in a rush. Depth is welcome but never required.

## Tools

Use anything, including Claude Code, Codex, Copilot, or whatever you like. We do.
The one expectation: you can explain and defend every line on the call.

## What to send us

1. **Your source code** — a zip or a repo link.
2. **A short write-up** — 1–2 pages or a handful of slides. What you changed, the
   calls you made on D1 and D2 and why, what you'd do with another few hours, and
   anything about the data Helios should know.
3. **A working local demo** — we'll ask you to run it on the call, so make sure
   it starts from a clean checkout.

Send at least 24 hours before the call. The call is 45–60 minutes: you walk us
through it, we ask questions.

## Ground rules

All data and the company are fictional. Nothing here reflects a real business.

Reasonable assumptions are welcome — state them. If something is genuinely
ambiguous, that's usually deliberate; make a call and note it rather than waiting
on us. But if you're blocked, ask. Knowing when to ask is part of the job.
