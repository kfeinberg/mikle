# mikle

**Station Finder · L train** — a daily game about finding stops on New York's L train, modeled on Trackle's NYC Subway mode.

Each day you get five stops on the L between 8 Av and Lorimer St (Metropolitan Av). Tap the station where you think each one is, then press Guess. The right station is worth 100 points, for up to 500 a day. A wrong station scores less the farther it is from the right one, about half at a quarter mile. New stops appear every day at midnight, New York time.

## Play

Open `index.html` in a browser. The map, the station data and the game are all in that one file, and nothing is loaded from the internet unless you turn on the street map in Settings (map tiles from CARTO).

Scores and your streak are saved in the browser. Practice rounds don't count toward stats.

## How the map is drawn

- Lines and stations come from the MTA's public GTFS feed for the subway.
- Lines follow weekday daytime service. Where different lines share track, such as the 2 and 5 in the Bronx or the E, F, M and R on Queens Blvd, they're drawn side by side.
- Transfer stations are drawn as one joined marker and count as one station. Any platform at 14 St-Union Sq counts for 14 St-Union Sq.

## Project layout

- `index.html` — the built game (single file)
- `src/template.html` — the game's HTML, CSS and JavaScript
- `scripts/fetch_gtfs.sh` — downloads the MTA subway GTFS feed into `raw/`
- `scripts/build_data.py` — turns the feed into `data/game-data.json` (stations, transfer complexes, line shapes, and the list of stops the game asks about)
- `scripts/build_html.py` — puts the template and data together into `index.html`
- `tests/logic.test.js` — checks scoring, the daily stop picks and station matching

The stops the game asks about are set by `L_SEGMENT` in `scripts/build_data.py`.

## Rebuild

```
./scripts/fetch_gtfs.sh
python3 scripts/build_data.py
python3 scripts/build_html.py
node tests/logic.test.js
```

## Data

Station and line data from MTA New York City Transit's GTFS feed (fall 2026 schedule). Not affiliated with the MTA or with Trackle.
