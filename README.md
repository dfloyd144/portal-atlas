# Portal Atlas

Tracks the college football transfer portal: who is leaving, how good they are, and the chance of each FBS school landing them.

## Run it on this computer

```
python pipeline/update.py              # read the latest news and rebuild (about 30 seconds)
python pipeline/update.py --every 30   # keep updating every 30 minutes
python -m http.server 8791 --bind 127.0.0.1 --directory site
```

Then open http://localhost:8791. The page checks for new data every two minutes. Updating needs only Python's standard library.

## Put it live

1. Create a GitHub repository and push this folder. Free Pages hosting needs a public repository.
2. In the repository, open Settings, then Pages, and set Source to "GitHub Actions".
3. Run "Update and publish" once from the Actions tab. It then runs every 30 minutes.

GitHub often starts scheduled runs late, and it pauses schedules in a public repository after 60 days with no commits.

To add X (Twitter), save a paid API key as a repository secret named `X_BEARER_TOKEN`. That part has not been tested with a real key.

## How it fits together

| Step | File |
| --- | --- |
| Read headlines and posts | `pipeline/collect.py` |
| Work out who, what and which school | `pipeline/reader.py` (tests in `tests/test_reader.py`) |
| Status, score and chances for each player | `pipeline/build.py`, `pipeline/destination.py` |
| Check before publishing | `tests/test_data.py` |
| The page | `site/` |

Once a year, after rosters settle, refresh the models. This needs numpy, pandas, scipy and scikit-learn: `fetch_recruits.py`, `fetch_seasons.py`, `build_teams.py`, `fetch_coaching.py`, `train_rating.py`, `train_destination.py`, `fetch_old_rumors.py`, `fit_rumors.py`, `test_coverage.py`, `export_players.py`. Update `SEASON` and `WINDOW` in `build.py`, and the cut-off date in `collect.py`.

## Accuracy

Tested on last winter's transfers, which the models had not seen. The site's "How it works" page shows the full numbers.

- Destination: the real school was first 10% of the time, in the top 5 21%, in the top 10 29%. Picking the closest schools to home gets 4%, 12% and 19%.
- Score: rank correlation of 0.54 with how players turned out, against 0.23 for recruiting grade alone. Offensive linemen are weakest, at 0.24.
- Rumor weights come from only 33 players who had rumors, so they may shift.

## Sources

Headlines: Google News, On3, ESPN, CBS Sports, Yahoo Sports, SB Nation and Bluesky. Only the headline, outlet, time and link are kept. Rosters, recruiting and stats: ESPN and [sportsdataverse](https://github.com/sportsdataverse) (CC BY 4.0). Coaching changes: Wikipedia (CC BY-SA 4.0).
