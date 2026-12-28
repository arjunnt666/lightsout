# lightsout

I say I slept 8 hours. The clock usually disagrees.

This is a log. You mark when the lights went out and when you got up. It writes a sqlite file on this machine and, for the last 7 days, tells you the average, the short night, and whether bedtime is sliding.

No cloud. No streak counter. It will not tell you to go to bed.

## install

```bash
pip install -e .
```

Python 3.10 or newer. The only dependency is the standard library.

## use

```bash
lightsout down --note "dog next door"
lightsout up
lightsout list
lightsout week
```

A night you still remember:

```bash
lightsout down --at "2026-12-26 02:10" --note "could not settle"
lightsout up --at "2026-12-26 09:40"
```

Down by mistake:

```bash
lightsout forgot
```

That only drops the open night. Finished nights stay.

## the file

`~/.local/share/lightsout/nights.sqlite`

`LIGHTSOUT_DB` overrides the path. `--db` does too.

Times you type are wall-clock times. There is no timezone conversion. If you skip `--at`, it uses the clock on this computer.

Bedtime drift is measured from 6pm, so 2am still counts as later than midnight. The short way around the clock wins. A 10 minute wobble is "held still".

## what a week looks like

```
3 nights in the last 7 days
average 6h 23m
shortest 4h 50m (2026-12-21)
bedtime moved 70m later
```

One night is not a trend. It says so instead of inventing a drift.
