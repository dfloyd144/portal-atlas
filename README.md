# Free Agent U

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
3. In Settings, then Environments, create `next-update` with a wait timer of 25 minutes.
4. Run "Update and publish" once from the Actions tab. Each run then starts the next one, so the site updates about every 27 minutes.

GitHub's own schedule is too unreliable for this (it starts runs hours late or skips them), so it is only a backup that restarts the chain. To stop the updates, open the workflow in the Actions tab and choose "Disable workflow". GitHub also disables it after 60 days with no commits.

### Two optional keys

Add either one in the repository's Settings, under Secrets and variables, then Actions. Both are tested only with made-up replies (`tests/test_sources.py`), not yet with a real key.

- `CFBD_API_KEY` (free): CollegeFootballData's list of portal entries, read every three hours, about 240 of the free tier's 1,000 calls a month. Projects that share a key share its quota.
- `X_BEARER_TOKEN` (paid): portal posts from the reporters in `data/x_accounts.json`. X charges $0.005 per post read, and reading stops at 200 posts a day, so at most about $1 a day. The site links to X posts and does not show their text. X also requires deleted posts to be removed within 24 hours of a request, so clear any such post from `data/items.json`.

## How it fits together

| Step | File |
| --- | --- |
| Read headlines and posts | `pipeline/collect.py` |
| Work out who, what and which school | `pipeline/reader.py` (tests in `tests/test_reader.py`) |
| Status, rating and chances for each player | `pipeline/build.py`, `pipeline/destination.py` |
| A web page for every player and school | `pipeline/pages.py`, from the shell in `pipeline/page.html` |
| Check before publishing | `tests/test_data.py` |
| What visitors use | `site/app.js`, `site/style.css` |

Every player, school and filter has its own address (`/player/…/`, `/school/…/`, `/?pos=qb&to=texas`). The HTML files in `site/` are written by `pages.py` and are not kept in git. The GitHub run sets `SITE_URL` so links carry the right address. To rename the site, change `NAME` at the top of `pages.py`. Followed schools and saved players stay in the visitor's browser.

Once a year, after rosters settle, refresh the models. This needs numpy, pandas, scipy and scikit-learn: `fetch_recruits.py`, `fetch_seasons.py`, `build_teams.py`, `fetch_coaching.py`, `train_rating.py`, `train_destination.py`, `fetch_old_rumors.py`, `fit_rumors.py`, `test_coverage.py`, `export_players.py`. Update `SEASON` and `WINDOW` in `build.py`, and the cut-off date in `collect.py`.

## Accuracy

Tested on last winter's transfers, which the models had not seen. The site's "How it works" page shows the full numbers.

- Destination: the real school was first 10% of the time, in the top 5 21%, in the top 10 29%. Picking the closest schools to home gets 4%, 12% and 19%.
- Rating: rank correlation of 0.54 with how players turned out, against 0.23 for recruiting grade alone. Offensive linemen are weakest, at 0.24.
- The rating is a percentile among FBS players at the position who played this season, times a position weight from the NFL's 2026 franchise tags (`TAG` in `build.py`; the strength, 0.1, is a judgment call). News coverage is left out on purpose: it raised the correlation a little on 173 covered players (0.37 to 0.43), but it rated players by fame.
- False reports: `data/corrections.json` voids every departure report about a player up to `since`; after that only an outlet with its own portal reporters (`DIRECT` in `build.py`) can list him again.
- News moves the odds by what it says (`says()` in `reader.py`): visits most, reported interest or predictions about half as much, opinion pieces not at all, and a canceled visit erases earlier reports. Weights come from 64 of last winter's transfers, so they may shift. This did not measurably beat the older version, which also counted opinion (error 4.16 against 4.15); it was chosen because every move now traces to actual reporting.

## Sources

Headlines: Google News, On3, ESPN, CBS Sports, RotoWire, The Athletic, Saturday Down South, Yahoo Sports, SB Nation and Bluesky. Only the headline, outlet, time and link are kept. Rosters, recruiting and stats: ESPN and [sportsdataverse](https://github.com/sportsdataverse) (CC BY 4.0). Coaching changes: Wikipedia (CC BY-SA 4.0).
