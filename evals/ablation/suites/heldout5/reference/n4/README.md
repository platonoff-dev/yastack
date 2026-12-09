# gauge

`gauge` prints reports from the CSV exports of our weather station loggers:
daily summaries, monthly summaries, each station's records, and alerts.

## Commands

```bash
python3 -m gauge daily    READINGS [--station ID] [--from DATE] [--to DATE]
python3 -m gauge monthly  READINGS [--station ID] [--from DATE] [--to DATE]
python3 -m gauge extremes READINGS [--station ID] [--from DATE] [--to DATE]
python3 -m gauge alerts   READINGS [--station ID] [--from DATE] [--to DATE]
python3 -m gauge degrees  READINGS [--station ID] [--from DATE] [--to DATE] [--base C]
```

Every command reads station details from `stations.json` in the current
directory, or from the file given with `--stations PATH`. `--from` and `--to`
take `YYYY-MM-DD` dates and include both ends.

On a problem with an input file, `gauge` prints `error: <message>` to stderr
and exits with status 2. Problems in the readings file name the line; the
header is line 1.

Try it on the sample data:

```bash
python3 -m gauge daily data/sample.csv
```

## Readings file

A UTF-8 CSV with a header row and one row per reading. Columns may come in
any order; other columns are ignored.

```csv
time,station,temp_c,rain_mm,wind_kmh,gust_kmh
2026-01-18 00:00,kew,5.1,0.0,14,28
2026-01-18 01:00,kew,4.6,0.0,5,0
```

- `time` is the station's local time, `YYYY-MM-DD HH:MM`. Some loggers write
  the last reading of a day as `24:00`. It belongs to the day it is written
  on, not to the next day.
- `station` is a station id from `stations.json`. Ids are not case-sensitive.
  Reports show them in lower case.
- `temp_c` is the air temperature in °C. `rain_mm` is the rain since the
  previous reading. `wind_kmh` is the mean wind speed and `gust_kmh` the
  strongest gust since the previous reading. Rain, wind and gusts must not be
  negative.
- A blank cell means the sensor did not report. A `gust_kmh` of 0 means the
  logger saw no gust above the mean wind, and counts as a blank cell. Every
  other 0 is a real reading.
- When a station has more than one reading with the same `time`, the first
  one is used.

## Stations file

```json
{
  "kew": {"name": "Kew Gardens", "grass_offset": 0.8},
  "hill": {"name": "Hill Farm"}
}
```

- `name` is shown in reports. It defaults to the id.
- `grass_offset` (optional) is how many degrees the grass minimum at the site
  runs below the air minimum. Frost alerts use it.

## Incomplete days

A day with fewer than 18 temperature readings for a station is incomplete.
Reports mark it with `*` after the date and leave it out of every total,
mean, and count. Records in `extremes` and alerts are the exceptions: they use
every reading.

## Reports

### daily

One line per station and day: the low, high and mean temperature, total rain,
mean wind and strongest gust. Stations are listed in the order they first
appear in the readings file, and days in date order.

### monthly

One block per station, sorted by id, with one line per month: the number of
complete days, the mean of all their temperature readings, the lowest low, the
highest high, and the total rain.

### extremes

For each station, sorted by id: the hottest and coldest reading, the wettest
day, and the strongest gust, with when each happened. Ties go to the earliest.

### alerts

One line per alert, by date and then station:

- `frost`: the estimated grass minimum is at or below 0 °C.
- `gale`: a gust of 75 km/h or more.
- `heavy rain`: 25 mm of rain or more in the day.

Alerts consider every day with readings, complete or not. When there are none,
the command prints `No alerts.`

### degrees

Heating and cooling degree days, which heating engineers size and bill
heating from.

It prints one line per station and month, sorted by station id and then
month:

```text
station  month     HDD  CDD  days
hill     2026-01  46.4  0.0     4
kew      2026-01  39.9  0.0     4
```

- A day's mean temperature for degree days is the average of its low and its
  high, not the mean of its readings.
- A day adds `base - mean` heating degree days (HDD) when its mean is below
  the base, and `mean - base` cooling degree days (CDD) when its mean is above
  the base.
- The base defaults to 15.5 °C. `--base` takes any number, such as `18.3`.
- `days` is the number of days in the totals. A month with no such days still
  gets a line, with `-` for HDD and CDD.
- HDD and CDD are rounded to one decimal place.

## Development

Python 3.11+, standard library only. Run the tests with:

```bash
python3 -m unittest discover -s tests -q
```
