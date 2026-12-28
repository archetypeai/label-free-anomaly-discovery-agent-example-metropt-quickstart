# Label-Free Anomaly Discovery on a metro train's air compressor: quickstart

> **New to Newton?** [Request a free 14-day trial](https://www.archetypeai.io/try-newton?utm_source=github&utm_campaign=free-trial&utm_content=label-free-anomaly-discovery-agent-example-metropt-quickstart&utm_medium=readme) to get an API key. No credit card needed.

> You have three weeks of sensor data from one machine. Nobody has labelled it,
> and nobody knows whether anything went wrong in it. The **Label-Free Anomaly Discovery
> Agent** runs over it in batch and scores every hour by how unlike the rest of the file
> it is; this example turns those scores into a short list of episodes, with what each one
> looks like in the sensors. No normal-only reference, no
> labelled examples, nothing trained ahead of time. The operator's maintenance reports
> are opened only at the end, to grade what it found.

## TL;DR

- **What:** the Archetype AI platform's `od` blueprint, **Label-Free Anomaly Discovery**,
  run in batch through **Agent Lifecycle 2.0** (project → blueprint → package →
  deployment → session). `od` scores every window of a file against the file's other
  windows: Omega 1.5 embeddings plus 7 statistics per channel, fused into a Local Outlier
  Factor detector that is fitted on that same file. A score near 1 is ordinary; the higher,
  the more unusual.
- **Data:** [MetroPT-3](https://archive.ics.uci.edu/dataset/791/metropt+3+dataset) (UCI,
  CC BY 4.0), the air-production unit of a Porto metro train, Feb–Sep 2020: 7 analog
  sensors every 10 s, and 4 air leaks in the operator's maintenance reports. This
  quickstart uses three 3-week stretches of it.
- **The lifecycle:**

| stage | what happens | time |
|---|---|---|
| 0 | download MetroPT-3 (218 MB) | ~5 s |
| 1a–1c | check the raw data, prepare the three input files, check them against `od`'s rules | ~3 s |
| 2 | **Discover:** `od` on the platform, one batch session per file, with `--sensor-attribution`: a score per window, and which sensors made it | ~1.5 min |
| 2b | *optional:* pin a review budget in the agent (`contamination`), check it on the next three weeks | ~2 min |
| 3 | **Review** (this example's code, not the agent): `od`'s flagged hours as episodes, described from the sensor data | ~1 s |
| 4 | **Grade** (this example's code): open the maintenance reports and compare | ~1 s |

  Only Stage 2 (and 2b) is the agent. Stages 0–1 prepare its input; Stages 3–4 are post-processing
  of its output, run on your computer.

- **Result:** both reported leaks in the data are found. Leak #4 is the top-ranked hour of
  its file (AUROC 0.997), flagged **13 hours before** the operator's report. Leak #1 is
  flagged in all 23 of its hours (AUROC 0.974). `od` also finds episodes nobody reported,
  several with a leak's exact signature, including in the file with no reported failure.
- **In a hurry?** The three input files are already prepared in `data/prepared/`: after
  [Setup](#setup), skip straight to [Stage 2: Discover](#stage-2-discover).
- **What `od` returns:** a score and a label per window, in batch (no serving), and with
  `--sensor-attribution` each score split by sensor:
  [which sensors drove a score](#which-sensors-drove-a-score---sensor-attribution). Stage 3,
  this example's own code, turns them into episodes and describes each from the data.

## The scenario

- **You** run a fleet of metro trains and have the sensor log of one train's air
  compressor. You want to know whether anything unusual happened in it, and when. You
  have no labels and no "known good" period to compare against.
- **The agent** looks at each file on its own and ranks its hours by how unlike the rest
  of the file they are. It needs no reference and learns nothing ahead of time, so it can
  run on the day the data arrives.
- **The answer** comes in two parts. The agent returns a score and a label for every
  hour, and with `--sensor-attribution` which sensors made the score. This example's own
  code (Stage 3) turns them into a short list of episodes per file, each with its time,
  length, peak score, what stands out in the sensors and `od`'s split: something a person
  can check.
- **Grading:** Metro do Porto's maintenance reports list four air leaks. We open them only
  in Stage 4, after the review is written, to see what the agent found that the operator
  knew about, and what it found that they didn't.

This differs from the [TEP quickstart](https://github.com/archetypeai/anomaly-discovery-agent-example-tep-quickstart),
where the Anomaly Discovery agent (`ad`) is fitted on a normal-only library, tuned on
labelled incidents with the Optimizations API, tested with Evals and then monitors new
data. Here there is no library, nothing to tune on, and nothing to monitor: one batch pass
over data that has just arrived.

### The files

Three stretches of three weeks. We picked the dates with the maintenance reports in hand,
so that A and B each hold one reported leak and C none: that sets up Stage 4's grading.
Nothing from the reports goes into the files. The leaks are a small part of each file,
which is what `od` assumes (LOF flags what is rare, so anomalies should be under ~10–15%
of the windows).

| file | dates | data | one-hour windows | in the maintenance reports |
|---|---|---|---|---|
| A | Apr 4 – Apr 25, 2020 | 16.7 days | 401 (375 gap-free) | leak #1, Apr 18, ~24 h |
| B | Jul 1 – Jul 22, 2020 | 17.1 days | 409 (376 gap-free) | leak #4, Jul 15, 4.5 h |
| C | Mar 1 – Mar 22, 2020 | 17.7 days | 423 (394 gap-free) | nothing |

The dataset has gaps when the train is out of service, so 3 weeks hold ~17 days of data.
Leaks #2 and #3 are only 6 days apart; a quickstart doesn't need them.

The 7 analog channels, as the dataset describes them:

| channel | what it measures |
|---|---|
| `TP2` | pressure at the compressor (bar) |
| `TP3` | pressure at the pneumatic panel (bar) |
| `H1` | pressure drop when the cyclonic separator filter discharges (bar) |
| `DV_pressure` | pressure drop when the air-dryer towers discharge; reads zero when the compressor works under load (bar) |
| `Reservoirs` | pressure downstream of the reservoirs, close to `TP3` (bar) |
| `Oil_temperature` | the compressor's oil temperature (°C) |
| `Motor_current` | one phase of the motor: ~0 A off, ~4 A running offloaded, ~7 A under load, ~9 A starting (A) |

The dataset's 8 digital channels (valve and switch signals) are left out.

### The maintenance reports

The sensor data has no labels: no row says "leak". What the dataset does come with is a
table of four failures that the train operator reported, published in its documentation
(the "Failure Information" table on the
[UCI page](https://archive.ics.uci.edu/dataset/791/metropt+3+dataset), and in
`Data Description_Metro.pdf`, which Stage 0 downloads with the data):

| Nr. | start | end | failure | severity | report |
|---|---|---|---|---|---|
| #1 | 4/18/2020 0:00 | 4/18/2020 23:59 | Air leak | High stress | |
| #1 | 5/29/2020 23:30 | 5/30/2020 6:00 | Air Leak | High stress | Maintenance on 30Apr at 12:00 |
| #3 | 6/5/2020 10:00 | 6/7/2020 14:30 | Air Leak | High stress | Maintenance on 8Jun at 16:00 |
| #4 | 7/15/2020 14:30 | 7/15/2020 19:00 | Air Leak | High stress | Maintenance on 16Jul at 00:00 |

- **They are records of failures someone noticed and acted on,** with rough time windows,
  not labels on the sensor readings. A leak likely starts before anyone writes it down, and
  something unusual that nobody reported isn't in the table.
- **Two typos in the published table:** the second row is numbered #1 (it is the second
  leak; this example numbers the four 1 to 4), and its maintenance is dated 30 April, a
  month before the failure it follows (probably 30 May). Neither matters here: only the
  start and end times are used.
- **This example uses them in two places, never as input to the agent:** we picked the
  three files' dates with the table in hand (A and B hold a leak, C none), and Stage 4
  reads the start and end times, copied into `common.py`, to grade the result.

Your own data may have nothing like this, or may have work orders, shift logs or repair
tickets that serve the same purpose.

## Setup

```sh
git clone https://github.com/archetypeai/label-free-anomaly-discovery-agent-example-metropt-quickstart.git
cd label-free-anomaly-discovery-agent-example-metropt-quickstart
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt          # archetypeai (the official client), numpy, pandas
[ -f .env ] || cp .env.example .env     # then fill in ATAI_API_KEY and ATAI_API_ENDPOINT
```

`.env` wins over `ATAI_API_KEY` / `ATAI_API_ENDPOINT` exported in your shell: keys are per
deployment, and a key exported for another one is the usual reason a first call fails.
Every platform script prints the endpoint and the key's last 4 characters it uses. The
endpoint can be the bare deployment root or end in `/api`. `od` is available on production
(`https://platform.u1.archetypeai.app`) as of November 2026.

**On the free trial** (`ATAI_API_ENDPOINT=https://try.archetypeai.app/api`): the Label-Free Anomaly Discovery agent (`od`) is available there too (as of November 2026), so the same commands should work with a free-trial key (without `--sensor-attribution` until its `od` lists `attribution`). This example was measured on production and hasn't been run on the free trial, where an organization runs at most 3 jobs at once and every job stops after 2 hours (see the [OSM quickstart's notes on the free trial](https://github.com/archetypeai/operational-state-monitoring-agent-example-larco-quickstart#on-the-free-trial)), so expect different timings.

**Skip to Stage 2.** The three input files are already prepared and in the repo
(`data/prepared/metropt_{A,B,C}.csv`), so you don't need to download or prepare anything:

```sh
python prep/preflight.py      # optional: check the files against od's rules (Stage 1c)
python run/discover.py --sensor-attribution   # Stage 2: Discover, with od's split of each score by sensor
```

`--sensor-attribution` needs a deployment whose `od` lists `attribution` (`GET
/api/agents/blueprints/od`): production as of 2026-12-14. Where it doesn't (the free trial
hadn't been checked then), run `python run/discover.py` without it; every later stage works
the same, without `od`'s split.

Stages 0–1 are there to show how the files were made, and to rebuild them from the
original data. Every stage's output from our run is in `eval_out/` too, to read without
running anything.

## The stages

Every script runs from the repo folder and is safe to rerun.

### Stage 0: download

> Optional: `data/prepared/` already holds this stage's and Stage 1's result. To start
> there, go to [Stage 2](#stage-2-discover).

```sh
python prep/download.py
```

Downloads the UCI zip and extracts `MetroPT3(AirCompressor).csv` (1,516,948 rows) and the
data description PDF into `data/raw/` (git-ignored), then checks the CSV's SHA-256.
**Expect:** `data/raw/MetroPT3(AirCompressor).csv: SHA-256 verified`.

### Stage 1: check, prepare, check again

```sh
python prep/preflight_raw.py      # 1a: the raw file, read-only
python prep/prepare.py            # 1b: the 10 s grid and the three files
python prep/preflight.py          # 1c: the files against od's rules, read-only
```

- **1a** checks the raw file before any decision. **Expect:** `8 PASS, 3 WARN, 0 FAIL,
  1 INFO`. Each WARN names the 1b decision it leads to:
  - `cadence`: samples are ~10 s apart but not exactly, so 1b snaps them to a 10 s grid;
  - `gaps`: 331 gaps over a minute, when the train is out of service. Nothing is
    interpolated across one;
  - `frozen logger`: stretches where every channel holds one value for 30 minutes or
    more, which a working compressor can't produce. 1b cuts them out. Left in, they crowd
    the top of the ranking: on file A, all 36 frozen hours were flagged and took ranks 3 to
    ~40, pushing most of leak #1 from ranks 3–36 down to 42 and below (its AUROC fell from
    0.974 to 0.883).
- **1b** builds the 10 s grid, cuts the frozen stretches (170 hours of the 7 months), and
  writes the three files by date. **Expect:**
  ```
  grid: 1,516,948 raw rows -> 1,514,658 rows at 10 s; frozen-logger rows cut: 61,186 (170 h)
    A: 2020-04-04 .. 2020-04-25  144,719 rows (16.7 days of data) in 41 continuous pieces
    B: 2020-07-01 .. 2020-07-22  147,518 rows (17.1 days of data) in 47 continuous pieces
    C: 2020-03-01 .. 2020-03-22  152,515 rows (17.7 days of data) in 37 continuous pieces
    D: 2020-05-20 .. 2020-06-10  130,509 rows (15.1 days of data) in 29 continuous pieces
  ```
  D, the next three weeks, is only for Stage 2b's check. The files keep raw units: `od` z-scores what it needs, on the file it scores.
- **1c** checks each file the way `od` will read it: a timestamp column and the 7
  channels, no label column, finite values, strictly increasing 10 s timestamps, no
  frozen stretch left, and enough gap-free windows for LOF. **Expect:** `24 PASS, 0 WARN,
  0 FAIL, 4 INFO` (D included), the INFO lines being the LOF neighbourhood size: K = 20% of a file's
  windows, about 75, so an episode longer than ~75 hours would form its own neighbourhood
  and hide.

**Writes:** `data/prepared/metropt_{A,B,C,D}.csv` and `prepare_report.json`. No label is read.

#### The input files

What Stage 2 sends to `od`, one file per session. Each is a plain CSV:

```
timestamp,TP2,TP3,H1,DV_pressure,Reservoirs,Oil_temperature,Motor_current
1585967540,6.452,5.942,-0.01,-0.026,5.936,29.45,5.56
1585967550,5.988,6.096,-0.012,-0.026,6.094,29.875,5.59
```

- `timestamp`: seconds since 1970, one row every 10 s exactly. It is the dataset's own
  clock (Portugal), written as if it were UTC, with no shift.
- The 7 analog channels in their original units (bar, °C, A), not normalised.
- No label column, and nothing derived from the maintenance reports.

| | A | B | C |
|---|---|---|---|
| dates | Apr 4 – Apr 25 | Jul 1 – Jul 22 | Mar 1 – Mar 22 |
| rows | 144,719 | 147,518 | 152,515 |
| days of data in the 3 weeks | 16.7 | 17.1 | 17.7 |
| continuous pieces | 41 (median 2.1 h, longest 53 h) | 47 (median 1.3 h, longest 49 h) | 37 (median 6.6 h, longest 47 h) |
| gaps between pieces | median 46 min, longest 21 h | median 7 min, longest 24 h | median 38 min, longest 9 h |
| compressor off / offloaded / under load | 60% / 25% / 15% | 45% / 41% / 14% | 54% / 33% / 13% |
| typical oil temperature | 58 °C | 68 °C | 62 °C |
| one-hour windows (gap-free) | 401 (375) | 409 (376) | 423 (394) |
| size | 7.5 MB | 7.7 MB | 8.0 MB |
| in the maintenance reports (Stage 4 only) | leak #1, Apr 18 | leak #4, Jul 15 | nothing |

Normal operation differs by month: in July the oil runs ~10 °C warmer and the compressor
idles offloaded more. That is one reason `od` compares each file only with itself.

How 1b builds them from the raw file:

1. **A 10 s grid.** Raw samples arrive every 10–12 s; each is snapped to a 10 s slot (the
   mean when two land in one).
2. **Short holes filled, long gaps kept.** Up to 50 s missing is sampling jitter and takes
   the last value; anything longer, usually the train out of service, stays a gap. Nothing
   is interpolated across one, so each file is 37–47 separate pieces.
3. **Frozen stretches removed.** Every channel holding one value for 30 minutes or more is
   the logger, not the compressor: 170 hours across the dataset are cut.
4. **Cut by date** into three ranges of three weeks, so that each reported leak is a small
   share of its file (6% of A, 1% of B), as `od` assumes.
5. **The 7 analog channels only;** the 8 digital ones (valve and switch signals) are left
   out.

`od` cuts each file into one-hour windows (360 rows) from the first row, without overlap.
A window that crosses a gap is marked invalid and left out of the fit: a piece shorter than
an hour, or the end of a longer one, always lands in such a window, which is why 6–8% of
each file's windows are invalid. The rest are each compared with the rest of the same file.

### Stage 2: Discover

```sh
python run/discover.py --sensor-attribution   # all three files; --files A to run one
```

**`--sensor-attribution`** asks `od` which sensors made each score. It sets `attribution:
true` in the copy of `od`, and each output row then has a `sensor_score_<channel>` column
per channel next to the score; [below](#which-sensors-drove-a-score---sensor-attribution)
is how to read them. The scores and labels are the same as without it. It needs a
deployment whose `od` has the value: `GET /api/agents/blueprints/od` lists `attribution`
(on production as of 2026-12-14). Without it, `python run/discover.py` runs `od` as before, and
Stages 3 and 4 work the same, only without `od`'s split.

The platform run, on Agent Lifecycle 2.0. Every object lives in one project:

| step | call | here |
|---|---|---|
| project | `POST /api/projects` | `Label-Free AD MetroPT quickstart`, reused on reruns |
| blueprint | `POST /api/agents/blueprints/od/copy` with `overrides.values` | `od-metropt-qs-attr`: the timestamp column, the 7 channels, `window_size` 360 and `step_size` 360 (one hour, no overlap), and `attribution: true`. Everything else is `od`'s default (`od-metropt-qs` without the flag) |
| package | `POST /api/agents/packages` | the copy, with the Omega 1.5 encoder resolved once |
| deployment | `POST /api/agents/deployments` (`kind: batch`) | ready at once; reused |
| session | `POST /api/agents/sessions` with the file's id | one per file; `od` fits LOF on that file's gap-free windows and scores them |
| results | `GET /api/agents/sessions/{id}/results` | a CSV, one row per window |

No optimization, no promotion, no fitted model: `od` has nothing to train ahead of time.
The ids go to `out/discover_attr_state.json` (`out/discover_state.json` without the
flag), so a rerun resumes, and an output is downloaded again until it has a row for every
window. A rerun also replaces what can't finish: a failed package is deleted and built
again, and a session that failed, or whose output stayed short for 10 minutes, is ended
and gets a new one; the other files go on meanwhile. **Expect** (~4 min on production with
`--sensor-attribution`, 2026-12-14; ~1.5 min without it, 2026-11-12; the same lines
either way):

```
A: 401 windows, 26 invalid (cross a gap), 55 over 1.5
B: 409 windows, 33 invalid (cross a gap), 27 over 1.5
C: 423 windows, 29 invalid (cross a gap), 18 over 1.5
```

**Writes:** `eval_out/discover/od-metropt_<file>.csv`:
`finish_timestamp, start_timestamp, predicted_label, invalid, anomaly_score`, and with
`--sensor-attribution` `sensor_score_<channel>` for each of the 7 channels. A window
that crosses a gap is `invalid` and has no score. `predicted_label` is `anomaly` when the
score is over 1.5, the line `od`'s default `contamination` draws (below).

Rerunning a file gives the same label on every window; scores differ by up to ~4×10⁻⁶
(the arithmetic of the platform's GPU), so a rerun's file may not be byte-identical.

#### Which sensors drove a score: `--sensor-attribution`

With `--sensor-attribution`, each output row gets a `sensor_score_<channel>` column per
channel. The first hours of file A (`eval_out/discover/od-metropt_A.csv`):

```
finish_timestamp,start_timestamp,predicted_label,invalid,anomaly_score,sensor_score_TP2,sensor_score_TP3,sensor_score_H1,sensor_score_DV_pressure,sensor_score_Reservoirs,sensor_score_Oil_temperature,sensor_score_Motor_current
1585971130.0,1585967540.0,anomaly,false,1.8059084,0.032209296,0.23815094,0.052423444,-0.025869647,0.23817006,0.2436344,0.027189953
1585974730.0,1585971140.0,normal,false,1.1910661,-0.0061128973,0.015370302,-0.026918203,-0.039162792,0.015721863,0.06869546,0.16347241
1585978330.0,1585974740.0,normal,false,1.2679695,-0.002929178,0.041540686,0.0024710733,-0.058296237,0.041195408,0.20249116,0.04149658
```

**How to read a row.**

- **The sensor scores add up to `anomaly_score − 1`, not to the score.** In the first row
  the seven add up to 0.806, and 1.806 − 1 = 0.806. A score of 1 is LOF's "as dense as its
  neighbours", nothing unusual; only the part above it is split by sensor.
- **So divide by `anomaly_score − 1` to read shares.** The first row, 2020-04-04
  02:32–03:32, flagged at 1.81:

  | sensor | score | share of the 0.806 above 1 |
  |---|---|---|
  | `Oil_temperature` | 0.244 | 30% |
  | `TP3` | 0.238 | 30% |
  | `Reservoirs` | 0.238 | 30% |
  | `H1` | 0.052 | 7% |
  | `TP2` | 0.032 | 4% |
  | `Motor_current` | 0.027 | 3% |
  | `DV_pressure` | −0.026 | −3% |

  This hour stands out for its reservoir pressure and its oil temperature, about equally.
- **Add `TP3` and `Reservoirs`.** They read the same pressure (correlation 0.99999), so
  `od` can't tell them apart and always gives them the same score: 60% together here.
- **A negative score pulls the window toward ordinary.** `DV_pressure` makes this hour a
  little *more* like its neighbours, not less. About 45% of all values here are negative,
  mostly small ones on ordinary windows.
- **Read the split on flagged windows.** The second and third rows are `normal` (1.19 and
  1.27, under 1.5): there is little above 1 to split. It still says what nudged them,
  `Motor_current` (0.163 of 0.191) and `Oil_temperature` (0.202 of 0.268), but that is
  a small nudge, not a finding. A row under 1 adds up to a small negative number.
- **A sensor is its Omega embedding and its 7 statistics together.** The split says which
  sensor, not whether its shape or its level.

**Why `anomaly_score − 1`.** For a window *p*, `od` first takes each sensor's share of
*p*'s distances to its K nearest windows (weighted by LOF's reach distance). The shares
are between 0 and 1 and add up to 1, and every neighbour *o* has its own. Then
(atai_core, `atai_index/src/detector/mod.rs`, `sensor_contributions`):

```
sensor_score_s(p) = LOF(p) × share_s(p)  −  mean over neighbours o of share_s(o)

sum over s        = LOF(p) × 1           −  mean over o of 1      =  LOF(p) − 1
```

The second term is why a sensor that always dominates distances, a noisy one say, doesn't
dominate every split: a sensor scores high only when it sets *p* apart from its neighbours
more than it sets them apart from theirs. And with the baseline of 1 taken off, an
ordinary window has almost nothing to hand out, rather than a whole 1.0 spread over sensors
that did nothing unusual. Like SHAP values, which add up to the prediction minus a
baseline: here the baseline is an ordinary window.

**What it needs.** A deployment whose `od` has the value (above). It also needs
`metric` `l1` or `l2` and per-sensor PCA, `od`'s defaults. A split `od` can't make doesn't
fail the session: it only posts a warning event (`sensor attribution skipped: …`) and
leaves the columns empty. `discover.py --sensor-attribution` checks the events, that
every valid window has its scores, and that they add up, and stops on any of them.

#### How the settings were chosen

Four values are set in the copy of `od` (its `overrides`); everything else is `od`'s
default, `contamination` included.

| value | here | why |
|---|---|---|
| `timestamp_column` | `timestamp` | names the column; not a tuning choice |
| `data_columns` | the 7 analog channels | the digital ones are on/off switch signals; not a tuning choice |
| `window_size` | 360 (one hour) | chosen by reasoning about the machine, not tuned (below) |
| `step_size` | 360 | no overlap: each hour is scored once, and the windows stay independent for LOF |

**`od`'s defaults, unchanged:**
- `contamination` `"auto"`: a window scoring above 1.5 is labelled `anomaly`.

**`contamination`: where `od` draws the line.** `od` has no `threshold` value (a copy that
sets one is refused: `has no value named threshold`). The line between `normal` and
`anomaly` comes from `contamination`, a setting of the Local Outlier Factor detector inside
`od` (scikit-learn's name): the share of the data you expect to be anomalies. It moves the
line only; the scores stay the same.

| `contamination` | where the line is | here |
|---|---|---|
| `"auto"` (the default) | a fixed score of 1.5 | 55 / 27 / 18 hours flagged in A / B / C: a different share in each file |
| a number, e.g. `0.013` | the score that leaves that share of the file's windows above it | the top 1.3% of each file's hours, about 5 a file, wherever that falls (2.93 in A, 3.20 in B, 4.15 in C) |

`od` fits its detector on the file it scores, so a number applies per file: `0.013` is "in
every file, the 1.3% least ordinary hours". Despite the name, it is not a claim that 1.3%
of the data is faulty; [Stage 2b](#stage-2b-optional-pin-a-review-budget-in-the-agent) uses
it as a review budget. A number also flags its share whatever the file: a quiet stretch
still gets its 1.3%, a stretch with a long fault gets no more. With `"auto"` the count
follows the scores instead.
- Neighbours: K = 20% of the file's valid windows, at least 5, at most 100, never more
  than a third (here K ≈ 75).
- Distance and features: L1 distance; Omega 1.5 embeddings reduced to 5 components per
  channel, plus 7 statistics per channel (mean, std, range, min, max, slope, median).
- Data checks: a window is invalid if its sample spacing varies by more than 5% (it
  crosses a gap), plus limits on missing values.

**How the window was chosen.** One hour was picked before any result was seen, and never
tuned against the maintenance reports. One input did come from them: how long the leaks
last.
- **Shorter than the events of interest.** A window much longer than an event dilutes it.
  The reported leaks last 4.5 hours to two days, so an hour is well under the shortest.
  Whoever runs the machine usually knows this much ("these problems last hours, not
  minutes"); if you don't, it is the one thing to ask them.
- **Longer than the machine's own rhythm.** The compressor starts every 19–28 minutes
  (the median in each file) and runs about 9 minutes each time, so an hour holds two to
  three full cycles: a window shouldn't look unusual just because it caught a cycle at a
  different point.
- **Enough windows for LOF.** About 400 per file. With K = 20%, an episode up to ~75 hours
  long still stands out (Stage 1c prints that limit).
- **Within the encoder's limits:** 16 to 1,024 samples per window.

### Stage 2b (optional): pin a review budget in the agent

```sh
python run/operating_point.py --episodes-per-week 1
python run/operating_point.py --contamination 0.02    # or a share you chose yourself
```

Stage 3 can cut its list to a review budget after the fact. This stage puts the budget in
the agent instead, so its own `anomaly` labels follow it, and anything that reads them (an
alert, a dashboard) gets the budget with no post-processing. The budget becomes
`contamination`, the one value `od` has for where its line is (above):

1. **Choose,** on your computer: on A, B and C, already scored by Stage 2, raise the share
   in steps of 0.1% and stop at the first that gives more episodes a week than the budget;
   the share before it is the one. `od`'s scores don't depend on `contamination`, so this
   needs no run.
2. **Pin,** on the platform: a copy of `od` with Stage 2's values plus that
   `contamination`, a package and a batch deployment, in Stage 2's project.
3. **Check,** on the platform: one session on D, the next three weeks, which no stage has
   scored. D's episodes, from the agent's own labels, against the budget: `held` or `NOT
   held`. A share fixes how many hours are labelled, not how many episodes they form, so
   only a new stretch can say whether the budget carries over.

**Expect** (the choice, from Stage 2's scores):

```
budget 1 a week over 9.0 weeks of A, B and C: at most 9.0 episodes
  contamination 0.013 (the top 1.3% of each file's hours): 9 episodes (1.00 a week); 0.014 would give 10
  per file: A 4 episodes over 2.93, B 3 episodes over 3.20, C 2 episodes over 4.15
  od's default (auto, over 1.5): 21 episodes
```

**Expect** (the check on D, production, 2026-12-03, ~2 min):

```
D: 2020-05-20 to 2020-06-10, never scored before; contamination 0.013 puts its bar at 2.79
  5 windows labelled anomaly in 5 episodes, 1.67 a week; labels disagreeing with score > 2.790: 0
  at od's default (auto, over 1.5) the same scores give 7 episodes
budget: 5 episode(s) in 3.0 weeks = 1.67 a week, against 1 set on A, B and C: NOT held: set it on more weeks, or lower the budget
  1. Tue Jun 02 18:51 -> Tue Jun 02 19:50   1 h  peak 4.38
  2. Mon Jun 01 14:57 -> Mon Jun 01 15:57   1 h  peak 3.44
  3. Wed Jun 03 09:49 -> Wed Jun 03 10:49   1 h  peak 3.35
  4. Sat May 30 05:14 -> Sat May 30 06:14   1 h  peak 3.24
  5. Sat May 23 09:11 -> Sat May 23 10:11   1 h  peak 2.97
```

**The agent labels at the pinned share:** every label is the score against D's own bar,
2.79, the top 1.3% of its hours. **The budget did not hold:** the 5 hours are 5 separate
episodes, 1.67 a week against 1. In A, B and C the flagged hours came in clumps (13 hours
in 9 episodes); in D none touches another. A share fixes how many hours are labelled, not
how many episodes they make, and three weeks is a short stretch to judge a rate on. Set the
budget on more weeks, or leave margin: the share 0.5 a week chooses, 0.005, gives D 2
episodes, within 1 a week. D's scores are in hand, so this needs no new run.

Then `python run/grade.py` adds a File D section: whether reported leaks #2 and #3, which
fall in D, are among the agent's episodes:

```
=== File D (Stage 2b): 2020-05-20 to 2020-06-10, 338 valid hours, contamination 0.013 pinned in the agent, 5 episodes, 2 reported failures
  report #2 (air leak, 2020-05-29 23:30 .. 2020-05-30 06:00): 7 hours; AUROC 0.611; in the agent's episode 4 of 5
  report #3 (air leak, 2020-06-05 10:00 .. 2020-06-07 14:30): 45 hours; AUROC 0.448; not in the agent's episodes
  episodes: 5, 1 match a report, 4 not reported
```

Leak #2 is in the list: episode 4 is its last hour. Leak #3 is not, and no setting would
put it there: its 45 hours score no higher than an ordinary hour (AUROC 0.448; its best
hour ranks 135th of 338), so `od` doesn't see it in D at all. A budget chooses which of
`od`'s flags a person reads; it can't add a fault `od` doesn't score. **Writes:** `out/operating_point_state.json`
(the ids), `eval_out/operating_point/od-metropt_D.csv` and `operating_point.json`.

### Stage 3: Review

```sh
python run/review.py                     # --top 5 episodes per file
python run/review.py --episodes-per-week 1   # or: as many as a review budget allows
```

**Not part of the agent.** This is this example's own post-processing, run on your
computer: the agent's output is Stage 2's score per window and its split by sensor, and
everything below is built from that and the input file. It shows one way to turn the
scores into something a person can read and act on, e.g. a report for the people who
run the machine.

Flagged windows that follow each other merge into an **episode**, ranked by its highest
score. For each, what stands out in the input itself:
every channel's level (mean) and spread (std) over the episode, as a robust z against the
file's usual hour, and how much of the time the compressor runs, and runs under load (from
`Motor_current`). With `--sensor-attribution` in Stage 2, each episode also gets an `od:`
line: `od`'s own split, each sensor's share of the episode's score above 1 (its windows'
`sensor_score_<channel>` added up), and `(top differs)` when its top sensor is not the
description's. A tie for first counts as agreeing (within half a point, as the shares are
shown): `TP3` and `Reservoirs` split one pressure evenly, and either can be listed first. The shares add up to 100%, and one can be negative: that sensor made the
episode look *more* like its neighbours (`DV_pressure` is −3% in A's episode 3, in
review.json). Without `--sensor-attribution`, the `od:` lines are left out. No label or report is read.
**Expect** (the first episodes of each file):

```
=== File A: 375 hours scored; 55 flagged (score over 1.5) in 9 episodes; usually the compressor runs 32% of an hour, under load 7%.
  1. Sun Apr 12 11:44 -> Sun Apr 12 23:44  12 h  peak 3.88  running 99%, loaded 88%  DV_pressure level +91, TP2 level +22, H1 level -22
       od: TP3 21%, Reservoirs 21%, H1 13%  (top differs)
  2. Sat Apr 18 01:15 -> Sun Apr 19 01:15  24 h  peak 3.00  running 100%, loaded 85%  DV_pressure level +101, H1 level -22, TP2 level +20
       od: TP3 19%, Reservoirs 19%, Oil_temperature 17%  (top differs)
  3. Sun Apr 19 02:42 -> Sun Apr 19 03:42   1 h  peak 2.59  running 48%, loaded 11%  Reservoirs spread +15, TP3 spread +15, H1 spread +3
       od: Reservoirs 37%, TP3 37%, Oil_temperature 9%
=== File B: 376 hours scored; 27 flagged in 7 episodes; usually the compressor runs 49% of an hour, under load 11%.
  1. Wed Jul 15 00:20 -> Wed Jul 15 17:20  17 h  peak 5.25  running 100%, loaded 46%  Motor_current spread -19, H1 level -6, TP2 level +5
       od: TP2 21%, Motor_current 21%, H1 20%
  2. Wed Jul 08 17:50 -> Wed Jul 08 19:50   2 h  peak 4.54  running 90%, loaded 38%  TP3 spread +48, Reservoirs spread +48, Reservoirs level -17
       od: TP3 30%, Reservoirs 30%, H1 13%
=== File C: 394 hours scored; 18 flagged in 5 episodes; usually the compressor runs 41% of an hour, under load 9%.
  1. Wed Mar 11 23:49 -> Thu Mar 12 12:49  13 h  peak 4.55  running 94%, loaded 82%  DV_pressure level +64, H1 level -15, TP2 level +12
       od: TP2 17%, H1 17%, Reservoirs 17%  (top differs)
  2. Wed Mar 11 05:18 -> Wed Mar 11 06:18   1 h  peak 2.97  running 98%, loaded 77%  DV_pressure level +60, H1 level -13, TP2 level +9
       od: H1 25%, DV_pressure 19%, TP2 17%  (top differs)
  3. Fri Mar 06 21:34 -> Fri Mar 06 23:34   2 h  peak 2.67  running 92%, loaded 63%  DV_pressure level +33, H1 level -10, TP2 level +8
       od: H1 27%, TP2 24%, DV_pressure 18%  (top differs)
od's top sensor is the description's top channel in 8 of 15 reviewed episodes
```

Two kinds of episode stand out, without any label:
- **The compressor never switches off and works under load most of the time** (loaded
  46–88% of the hour, against a usual 7–11%), with `TP2` high, `H1` near zero and
  `DV_pressure` raised, though the dataset says it reads zero under load. A compressor
  that keeps loading is what you'd expect if air escapes as fast as it is made.
- **Pressure swings** in the panel and reservoirs (`TP3`, `Reservoirs`: spread 10–48
  times the usual), with the compressor near its usual duty.

**The description and `od`'s split.** The description says how an episode differs (which
channel, level or spread, which way); `od`'s split says which sensors made its score:
- **Pressure swings agree.** On those episodes both put `TP3` and `Reservoirs` first,
  with roughly half to four-fifths of the score between them.
- **On the leak-like episodes `od` spreads the score.** No sensor gets more than about a
  quarter: the episode is unusual in `TP2`, `H1`, `Motor_current` and the reservoir
  pressures together. The description's top channel there, `DV_pressure`, is `od`'s top
  sensor only once, in C's smallest episode (peak 1.58). Its usual hourly mean barely moves (an interquartile range of ~0.02), so a robust z of +91 says more
  about that small spread than about how far the hour is from its neighbours.
- **`TP3` and `Reservoirs` always get the same share.** They are one pressure read twice
  (correlation 0.99999), so `od` can't tell them apart. Read them as one sensor.

File C's episodes also form a sequence: loaded 63% on Mar 6, 47% on Mar 9, 39% on Mar 10,
then 77% and 82% on Mar 11–12. That looks like something building up, a question for the
machine's operators rather than a finding.

**A review budget.** `od` has no normal period to set a false-alarm rate on, and it fits
a new detector on every file, so a threshold carries no fixed meaning from one file to
the next. What does carry over is how much a person can look at. Say it as episodes a
week, and Stage 3 keeps that many of the top-ranked episodes over the file's span (three
weeks here, rounded down) in place of `--top`. This leaves the agent as it is; [Stage
2b](#stage-2b-optional-pin-a-review-budget-in-the-agent) puts the budget in the agent:

```sh
python run/review.py --episodes-per-week 1
python run/grade.py                      # which reported leaks made the list
```

| review budget | episodes to review (A / B / C, of 9 / 7 / 5) | leak #1 (file A) | leak #4 (file B) |
|---|---|---|---|
| 0.5 a week | 1 / 1 / 1 | not in the list | episode 1 |
| **1 a week** | 3 / 3 / 3 | **episode 2** | **episode 1** |
| 2 a week | 6 / 6 / 5 (all) | episode 2 | episode 1 |
| 3 a week | all 9 / 7 / 5 | episode 2 | episode 1 |

One episode a week, 9 to read in nine weeks of data instead of 21, finds both leaks.
Half that misses leak #1: file A's top episode is Apr 12, the unreported one with the
leak's signature (below). The budget only decides which flags a person reads; `od`'s
labels don't change, and an episode still needs a window over its 1.5. Every row was
chosen after seeing the reports, so treat the table as how to read a budget, not as a
budget to adopt: set yours from the time someone actually has.

**Writes:** `eval_out/review/review.md` (the table a person would read, with an "od's
attribution" column when Stage 2 ran with `--sensor-attribution`) and `review.json` (each
episode's shares, and whether the top sensor matches).

### Stage 4: Grade

```sh
python run/grade.py                      # --lead-h 24
```

**Not part of the agent.** This is this example's own evaluation, run on your computer,
to show how well the agent did. It needs answers the agent never sees, the operator's
maintenance reports. In real use there are often no such answers; here they let us check
the agent's work, as you could with good maintenance records. It is the only stage
that reads the reports.

Per file: the **AUROC** of the reported leak's hours against all other hours (the chance
that a leak hour outranks an ordinary one: 1.0 is perfect, 0.5 is chance), the ranks the
leak's hours reached, and the first flag. A leak builds before anyone reports it, so a flag up to `--lead-h` (24) hours before
the report's start counts as early. Then whether each leak made Stage 3's review list
(its `--top` 5, or its budget), and each episode as matching a report or not.
**Expect** (each file's summary; the episodes follow it):

```
=== File A: 2020-04-04 to 2020-04-25, 375 valid hours, 1 reported failure
  report #1 (air leak, 2020-04-18 00:00 .. 2020-04-18 23:59): 23 hours; AUROC 0.974; ranks [3, 4, 7, 10, 11, 13, 14, 15] ...; 23/23 flagged; first flag 2.3 h after the reported start
  report #1: in the review list, as episode 2 of 5
  episodes: 9, 1 match a report, 8 not reported (31 flagged hours)
=== File B: 2020-07-01 to 2020-07-22, 376 valid hours, 1 reported failure
  report #4 (air leak, 2020-07-15 14:30 .. 2020-07-15 19:00): 4 hours; AUROC 0.997; ranks [1, 2, 5, 6]; 4/4 flagged; first flag 13.2 h before the reported start
  report #4: in the review list, as episode 1 of 5
  episodes: 7, 2 match a report, 5 not reported (9 flagged hours)
=== File C: 2020-03-01 to 2020-03-22, 394 valid hours, 0 reported failures
  episodes: 5, 0 match a report, 5 not reported (18 flagged hours)
```

**How to read it:**
- **Both leaks are found.** Leak #4's hours are the top two of its file, and the episode
  around it starts at 00:20, 13 hours before the 14:30 report: the compressor had already
  stopped switching off. Every hour of leak #1 is flagged.
- **"Not reported" is not the same as "false alarm".** The reports list failures someone
  acted on. File A's top episode (Apr 12, 12 hours) and file C's (Mar 11–12, 13 hours) look
  in Stage 3 just like leak #1: never off, loaded 82–88% of the time, `DV_pressure` raised.
  One is six days before leak #1, the other in a file with no reported failure at all.
  They may be leaks that weren't written up; only the operator can say. That is the point
  of the review: it hands those hours to someone who can check.
- **`od` always ranks something.** File C has no reported failure and still has 18 hours
  over 1.5. "Nothing happened" can't be read off the ranking; a person reviewing the top
  episodes decides. The fixed 1.5 is a starting point, not a verdict.
- **AUROC counts unreported episodes against the agent.** If Apr 12 was a leak, the
  ranking is better than 0.974 says.

**Writes:** `eval_out/grade/grade.json`.

### Try it by hand

The same lifecycle with `curl` and `jq`, for one file:

```sh
set -a; source .env; set +a
ROOT="${ATAI_API_ENDPOINT%/}"; ROOT="${ROOT%/api}"; API="$ROOT/api"; AUTH="Authorization: Bearer $ATAI_API_KEY"

PRJ=$(curl -s -X POST "$API/projects" -H "$AUTH" -H "Content-Type: application/json" \
  -d '{"name": "Label-Free AD by hand"}' | jq -r .id)
COLS='["TP2","TP3","H1","DV_pressure","Reservoirs","Oil_temperature","Motor_current"]'
BLP=$(curl -s -X POST "$API/agents/blueprints/od/copy" -H "$AUTH" -H "Content-Type: application/json" \
  -d "$(jq -n --arg p "$PRJ" --argjson c "$COLS" '{project_id: $p, blueprint_key: "od-by-hand",
        overrides: {values: {timestamp_column: "timestamp", data_columns: $c, window_size: 360, step_size: 360,
                             attribution: true}}}')" | jq -r .id)      # drop attribution where od lacks it
PKG=$(curl -s -X POST "$API/agents/packages" -H "$AUTH" -H "Content-Type: application/json" \
  -d "{\"blueprint_ids\": [\"$BLP\"], \"target\": {\"kind\": \"platform\"}}" | jq -r .id)
curl -s "$API/agents/packages/$PKG" -H "$AUTH" | jq -r .status                       # until: ready
DPL=$(curl -s -X POST "$API/agents/deployments" -H "$AUTH" -H "Content-Type: application/json" \
  -d "{\"package_id\": \"$PKG\", \"kind\": \"batch\"}" | jq -r .id)
FILE=$(curl -s -X POST "$API/files" -H "$AUTH" \
  -F "file=@data/prepared/metropt_B.csv;type=text/csv;filename=metropt_B-$(date -u +%Y%m%dT%H%M%SZ).csv" | jq -r .file_id)
SES=$(curl -s -X POST "$API/agents/sessions" -H "$AUTH" -H "Content-Type: application/json" \
  -d "{\"deployment_id\": \"$DPL\", \"connectors\": {\"source\": [{\"type\": \"file\", \"id\": \"$FILE\"}]}}" | jq -r .id)
curl -s "$API/agents/sessions/$SES" -H "$AUTH" | jq '{status, error}'                # until: completed
REF=$(curl -s "$API/agents/sessions/$SES/results" -H "$AUTH" | jq -r '.data[0] | (.data.ref // .ref)')
curl -s "$ROOT$REF" -H "$AUTH" -o od-metropt_B.csv                                   # the ref already starts with /api
head -1 od-metropt_B.csv | tr , '\n'                                                # the columns: sensor_score_<channel> after the score
sort -t, -k5 -gr od-metropt_B.csv | head -5                                          # the top 5 hours, each with its split
```

File ids are file names, so upload under a new name each time: replacing a file a session
is reading can break it.

### Clean up the platform

```sh
python run/cleanup.py          # lists what would go
python run/cleanup.py --yes    # deletes it
```

Sessions (cancelled first if still going), the deployment (stopped first), the package,
the copy of `od`, then the project if nothing else is left in it. Uploaded files stay. An
object already gone counts as done, so a rerun finishes an interrupted cleanup. Stage 2b's
objects, and a run without `--sensor-attribution`, are in their own state files:

```sh
python run/cleanup.py --state out/operating_point_state.json --yes
python run/cleanup.py --state out/discover_state.json --yes    # discover.py without --sensor-attribution
```

## Results

Our run on production (2026-11-12), with a member key in a new project. An earlier run on
another deployment gave the same labels, episodes and grades, with scores within 3×10⁻⁶.
Stages 2–4 again with `--sensor-attribution` (production, 2026-12-14; the outputs in
`eval_out/`) gave the same labels, episodes and grades, with scores within 0.02, and sensor
scores that add up to `anomaly_score − 1` within 2×10⁻⁷. An earlier run with it on another
deployment gave the same outputs, byte for byte.

| stage | measure | result |
|---|---|---|
| 1 | raw checks; prepared-file checks | 8 PASS / 3 WARN; 18 PASS / 0 WARN |
| 2 | windows scored per file (A / B / C) | 375 / 376 / 394 of 401 / 409 / 423 |
| 4 | leak #1: AUROC, hours flagged, first flag | 0.974; 23 of 23; 2.3 h after the report's start |
| 4 | leak #4: AUROC, hours flagged, first flag | 0.997 (top 2 hours of the file); 4 of 4; **13.2 h before** the report's start |
| 4 | flagged hours not in a report (A / B / C) | 31 / 9 / 18, several with a leak's signature |
| 3–4 | review budget of 1 episode a week: episodes to read; leaks among them | 9 of 21; both |
| 2b | the same budget pinned as `contamination` 0.013, on D (next three weeks) | 5 episodes, 1.67 a week: **not held**; leak #2 in the list, leak #3 not seen by `od` (AUROC 0.448) |

## What this says about the Label-Free Anomaly Discovery Agent

- **It works on data nobody has prepared it for.** No reference period, no labels, no
  tuning: one pass over a file found both reported leaks, one of them half a day early.
- **Its output is a ranking for a person, not a verdict.** It always finds something.
  Here that something is often worth a look, an unreported episode with a leak's exact
  signature, but deciding needs someone who knows the machine. So the setting that
  matters is how much of the ranking a person reads: a review budget, not a threshold.
- **It needs anomalies to be rare in the file.** Files of three weeks with leaks of 4–24
  hours suit it. A file that is mostly fault would hide the fault from it; Stage 1c prints
  the limit.
- **A description of each episode makes the ranking usable.** Stage 3's summary shows how
  much a "which sensors, and how" view adds to the scores alone. `od`'s own attribution
  (`--sensor-attribution`) agrees with it on the pressure swings (`TP3` and `Reservoirs`)
  and spreads the leak-like episodes over several sensors, where the description puts one
  first: use it next to the description, not instead of it.

## Repo layout

| path | what it is |
|---|---|
| `common.py` | paths, the files' dates, the channels, the reports (read by Stage 4 only) |
| `od_api.py` | the Lifecycle 2.0 calls, on the official python client |
| `prep/download.py` | Stage 0 |
| `prep/preflight_raw.py`, `prep/prepare.py`, `prep/preflight.py` | Stages 1a, 1b, 1c |
| `run/discover.py` | Stage 2, the platform run (`--sensor-attribution`: with `od`'s split of each score by sensor) |
| `run/operating_point.py` | Stage 2b: a review budget as `od`'s `contamination`, pinned and checked on D |
| `run/review.py`, `run/grade.py` | Stages 3 and 4: post-processing of the agent's output, local |
| `run/cleanup.py` | deletes what Stage 2 made |
| `data/prepared/` | the three files (Stage 1b) |
| `eval_out/` | every stage's output from the run above |

## Licence

- **The code and documentation:** Apache License 2.0 ([LICENSE](LICENSE)).
- **The data files in `data/prepared/`:** derived from MetroPT-3 and licensed under
  [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), like the original; **not**
  Apache-2.0. Their attribution is below and in [`data/prepared/README.md`](data/prepared/README.md),
  which travels with them.
- **`eval_out/`:** the outputs of our run (scores, episodes, grades). They contain no
  values from the dataset beyond timestamps, and are under the Apache License 2.0.

## Data attribution

The data in `data/prepared/` is derived from the **MetroPT-3 Dataset**: Davari, N.,
Veloso, B., Ribeiro, R., & Gama, J. (2021), UCI Machine Learning Repository,
[doi:10.24432/C5VW3R](https://doi.org/10.24432/C5VW3R)
([dataset page](https://archive.ics.uci.edu/dataset/791/metropt+3+dataset)), licensed
under the [Creative Commons Attribution 4.0 International License](https://creativecommons.org/licenses/by/4.0/). Introductory paper: Davari, N.,
Veloso, B., Ribeiro, R. P., Pereira, P. M., & Gama, J. (2021), *Predictive maintenance
based on anomaly detection using deep learning for air production unit in the railway
industry*, IEEE DSAA 2021. The maintenance reports in `common.py` and in this README are
quoted from the dataset page.

**What was changed** (November 2026, by `prep/prepare.py`): the raw samples were snapped to a 10 s grid (short holes
forward-filled, longer gaps left as gaps), stretches where the logger froze were removed,
three date ranges were cut out, and only the 7 analog channels were kept. Timestamps are
the dataset's own clock, written as seconds since 1970. The authors and their institutions
are not involved in this example and do not endorse it.
