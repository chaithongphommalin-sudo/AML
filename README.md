# AML Adverse News Check

A small app that runs on your own laptop. You enter up to 10 customer names and a date range. It searches free news, web, official/regulator and social media sources in English, Thai and Lao, uses fuzzy name matching to catch spelling variations, and shows the results per person:

1. **Profile and social media**: public profiles found on Facebook, LinkedIn, Instagram, X, TikTok, YouTube, plus possible photos.
   Click **Add customer photo** to load the photo from your KYC file. It then appears beside every headline, next to the photo taken from that article, so you can compare faces side by side. The customer photo stays on your laptop.
2. **Hits by category**: Local / regional sanction, Prosecution, Court action, Allegation, Adverse media, and Other mentions. Each hit shows the headline, snippet, date, source, link, the risk keywords found, and how closely the name matched.

Each person gets a rating: **High** (strong name match in sanction, prosecution or court news), **Medium** (strong match in allegation or adverse media), **Low** (only weaker matches), or **No adverse hits found**. You can download everything to Excel (with "Analyst decision" and "Analyst notes" columns) or print to PDF.

## Install and run (first time takes about a minute)

1. Install **Python 3.10 or newer** from https://www.python.org/downloads/ . On Windows, tick **"Add python.exe to PATH"** during install.
2. Unzip this folder somewhere, for example your Documents.
3. Start it:
   * **Windows:** double-click `run_windows.bat`
   * **Mac:** right-click `run_mac.command` → Open (the first time macOS asks you to confirm).
4. Your browser opens at http://127.0.0.1:5000 . Keep the black window open while you use the app; close it to stop.

## Tips for good results

* **Add the name in Thai or Lao script** whenever you have it. Most local news writes names in local script, so this is the biggest single improvement.
* Add nicknames or other spellings under **Aliases**, separated by `;`.
* Each name takes about 30 to 60 seconds. Repeating the same search on the same day is instant (results are cached for 12 hours in the `cache` folder).
* Every run is saved in the `reports` folder and listed under "Recent searches", which gives you an audit trail.

## How matching works

* Honorifics (Mr, Mrs, นาย, นาง, นางสาว, ທ້າວ, ນາງ…) are removed.
* Name variants are generated: swapped order (family name first), initials, and common romanisation differences in Thai/Lao names (ph/p, th/t, kh/k, x/s, v/w, ou/u, ay/ai, ch/j…).
* Each result's headline and snippet is scored 0–100 against all variants: **Strong match** ≥ 90, **Similar name** 78–89. Below that it is dropped, except news items where the search engine matched the name in the article body; these show as **Possible (name not in headline)**.
* The category comes from risk keywords in English, Thai and Lao. Anything found on an official/regulator site is treated as a possible local/regional sanction or enforcement record.

Thresholds are at the top of `screener/matcher.py`.

## Customising (no coding needed)

* `config/keywords.json`: risk keywords per category and language. Add words your team uses; remove ones that create noise. **Please have a native speaker review the Lao and Thai lists.**
* `config/sources.json`: the official/regulator websites searched per region (Thailand, Laos, Singapore/Malaysia, other ASEAN, EU/UK, US, Middle East), the social media sites, and the Google News editions.

## Free sources used

| Source | Used for | Notes |
|---|---|---|
| Google News RSS | News in English (US, SG, UK, UAE editions) and Thai | Free, no key. Date range applied. |
| GDELT DOC API | Global news in 65+ languages since 2017 | Free, no key. At most 1 request per 5 seconds, handled automatically. |
| DuckDuckGo (via the `ddgs` library) | Web search, news search, official-site search, social profiles, photos | Free, no key. Heavy use can be temporarily rate-limited; just retry later. |

## Limits to know

* **Social media:** Facebook, Instagram, LinkedIn and TikTok do not allow free automated searching. The app finds public profiles that search engines have indexed, so coverage is partial. Do a manual check for high-risk cases.
* **Photos** come from image search and from each article's main picture. They are not verified and may show other people with the same name, or a picture that isn't of the person. Items that only come as Google News links show "No photo in article" because Google hides the original link; open the article to see its photo.
* **Results are leads, not conclusions.** Always open the source and confirm identity (date of birth, nationality, photo, occupation) before deciding.
* Your international sanctions screening stays in your existing system. This app covers adverse media, allegations, court and prosecution news, and local/regional lists published on official websites.
* **Licences and policy:** the sources above are free to access, but check that using them for work screening fits your organisation's IT and data policy. Customer names are sent to these search engines as search queries.

## Files

* `app.py`: the web app. `screen_cli.py`: command-line version.
* `screener/`: names and variants, fuzzy matching, sources, classification, Excel export.
* `tests/test_offline.py`: checks the logic with fake data (`python tests/test_offline.py`).
