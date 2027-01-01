# Ullebets work log

Last updated: 2027-01-01

This is the mandatory first-read project log. It records what has already been
tested, what currently works, what failed, the strongest insights, and what is
still worth testing. Detailed evidence remains in the linked reports.

## Status vocabulary

- `VERIFIED`: current evidence proves the claim.
- `PARTIAL`: the path works, but required coverage is incomplete.
- `FAILED`: a reproducible defect exists.
- `UNPROVEN`: the required event, source payload, or lifecycle window has not
  happened yet.
- `BLOCKED`: progress requires new external data or another state change.
- `REJECTED`: a tested experiment failed its predefined retention gate.
- `NOT STARTED`: a required product area has no completed implementation yet.

Valid empty source responses are not failures when no matches or markets exist.

### 2027-01-01 - A filter for how much is staked on each bet

Status: `VERIFIED` by tests, on the real database (read only) and in the browser at 912, 800 and 375 pixels. Published with the owner's yes 2027-01-01.

- Objective: the owner wants to turn on unit sizes in the filter, with the best stake rules we have tested and the popular ones.
- New: `ev_model/stake_rules.py` recounts the same bets by value, an eighth, a quarter or all of Kelly, 1 percent of the bank, the same win, or doubling after a day that lost. Each list has a bank of 100 units. A stake knows only the bets and results there were when its odds were seen. `stakes=` on the leaderboard and on every list of a model; `insats=` in the address of the page.
- Not changed: the bets, the verdicts, the places and the frozen test in `value_stakes.py`. They are about one unit on every bet, so verdict and place are left out when a rule is chosen. The model that stakes by value itself starts with that and can be shown with one unit.
- Each rule says on the page what our tests 279, 326 and 388 found, also that doubling failed and that an eighth of Kelly halves the bank in 89 of 100 cases if the bookmaker is right.
- Tested: 1,678 of 1,678 backend tests (7 new), 370 of 370 site tests (2 new; 3 changed, as pages without a filter now have this one), types, lint and build.
- Without a rule: 23 of 24 answers are the same as on main on real data. Självjusterande has one new field, `closeTotal`, and every old value is the same.
- Real data: 16 models times 8 rules, page against leaderboard. 15 models agree. Oense bolag differs by one bet with every rule, also flat: the page counts a bet added afterwards and the leaderboard does not, as before.
- ROI, one unit against an eighth of Kelly: 218 at Unibet +22.2 to +43.2 percent on 41 bets, 218 at bet365 -12.3 to +15.1 on 63, of which 36 got no stake, shots with form -28.9 to -40.5 on 19. A few match days: this shows nothing about which rule is best, `UNPROVEN` forward.
- Limits: the limit of 10 percent a match day is per model, so following several models stakes more in all. The deepest fall is read after each match day.
- Next: nothing to test until the 300 bets of the value rule's own test are graded.

### 2027-01-01 - A rolling total in Mot stängningsoddset

Status: `VERIFIED` by tests, on the real database (read only) and in the browser at 897 and 375 pixels. Published with the owner's yes 2027-01-01.

- Objective: the owner wants to see, tip by tip, how much the closing odds have been beaten in total in percent, and for one kind of bet at a time.
- New: `closing.curve` in `/api/v1/bets` adds up our odds / closing odds - 1 over every compared tip of the chosen kind, oldest first. It is not cut when the list is. `ClosingCurve.tsx` shows the total, the average per tip, and the numbers at the tip pointed at. It follows the filter Typ av spel that was there already.
- Fault found by the new test and corrected before publishing: while a new choice was being read, the name was the new kind of bet and the number still the old one. The answer now says which kind its curve is about.
- Tested: 1,671 of 1,671 backend tests (1 new), 368 of 368 site tests (1 new), types, lint and build.
- Real data: all +277.5 percent on 96 tips (+2.9 per tip), corners +175.8 on 44, shots +86.9 on 10, shots on goal +14.8 on 42. The same as the averages in the cards times the number of tips. Two tips whose line was taken away have nothing to be compared with.
- Limits: Unibet's fee is not taken out, so this is not profit, and the page says so. Each kind has fewer than 100 tips.
- Next: nothing to test until a kind has 100 compared tips.

### 2027-01-01 - The graded tips are back in Mot stängningsoddset

Status: `VERIFIED` by tests, on the real database (read only) and in the browser at 897 and 375 pixels. Published with the owner's yes 2027-01-01.

- Fault, seen by the owner: the list Tipsen showed only waiting tips. The API sent 100 tips at most, the waiting ones first. With 119 waiting, none of the 98 graded ones had room. Nothing was lost, and the figures in the cards counted them all the time.
- Changed: `read_api/count_bets.py` cuts the waiting and the graded tips one by one, at 200 each. The page has the same buttons as the other models, Kommande and Rättade with their numbers, and says so if the list is shorter than the number. Going from graded bets in another model leads to the graded tips.
- Tested: 1,670 of 1,670 backend tests (1 new), 367 of 367 site tests (1 changed), types, lint and build.
- Real data: 119 waiting and 98 graded in the list: 53 beat the last odds, 7 the same, 36 worse, 2 lines taken away. The cards say the same.
- Insight: a shared limit on a list with two kinds of rows hides one of them as soon as the other grows.
- Next: nothing to test.

### 2027-01-01 - Alla modeller can show one kind of bet and one bookmaker

Status: `VERIFIED` by tests, on the real database (read only) and in the browser at 897 and 375 pixels. Published with the owner's yes 2027-01-01.

- Objective: the owner missed filters in Alla modeller, which only had "Säkrare eller svaga spel", and said yes to filters for kind of bet and bookmaker.
- New in `read_api/leaderboard.py`: `/api/v1/bets/leaderboard` takes `stat` (`totalShots`, `shotsOnGoal`, `cornerKicks`, `goals`) and `book` (`unibet`, `bet365`), alone or together and with `safe`. Only models with such bets are in the answer. Without a choice the answer is as before, which the two Discord flows depend on.
- Verdict and place are left out of every choice, as they already were for the safer bets. They are read at 100 and 300 bets on everything a model does, and a part picked afterwards must not be read as one.
- New on the page: Spelbolag and Typ av spel in the filter menu. With one bookmaker chosen the two bookmaker columns are gone. The text says what is counted and that fewer bets means more chance. The links to a model carry the kind of bet where that page has the filter. Opened from a page about one bookmaker, the table starts with both.
- Tested: 1,669 of 1,669 backend tests (1 new), 367 of 367 site tests (3 new, 1 changed since it said these filters must not exist), types, lint and build.
- Real data at 21:31 UTC: for all 26 models the four kinds add up to the whole, and so do the two bookmakers, in bets, graded bets and profit. The answer without a choice has 0 differences from the published one. An answer with a choice took 2.3 seconds from this computer, one without 2.8.
- Example, shots on goal at bet365: 218 -4.8 percent on 29 graded bets, the best price -35.1 on 15, the tipster copy C +33.1 on 9. Goals: one model with 6 graded bets. All of it is too few to say anything, and nothing here is proof.
- Insight: a filter makes many small groups, and some of them will look very good by luck alone. That is why no verdict is shown on them.
- Next: nothing to test until a model has 100 graded bets.

### 2027-01-01 - Alla modeller has a column of its own for ROI

Status: `VERIFIED` by tests, and in the browser on the live numbers at 1024, 800 and 375 pixels. Published with the owner's yes 2027-01-01.

- Objective: the owner asked for ROI on each model in the table on Spel. It was there before only as a small grey line under Resultat, called "per spel".
- New in `Leaderboard.tsx`: the column ROI between Värde utan avgift and Resultat, green or red, with the number of graded bets under it. It can be sorted by. Under the result at Unibet and bet365 stands the ROI there. A line below the table says what ROI is.
- The sort choice "Resultat per spel" is now called ROI. The address is the same (`sortera=roi`). The API already sent every number, so nothing is counted anew and no data or model is changed.
- Width: with one column more the bet365 column fell outside at 800 pixels. The small lines may now wrap below 1000 pixels. Measured in the browser, the table fits from 700 pixels and up and on a phone. At 660 it is 31 pixels too wide, and the published one is 87 too wide there.
- Tested: 364 of 364 site tests, types, lint and build. One new test for sorting by ROI. In a run with everything at once, one test in `step2-drilldowns` passed its 5 second limit. Alone it passes, with and without this change.
- Numbers: the same as in the Discord message and on the API, for example 218 at bet365 -12.4 percent on 61 bets and 218 at Unibet +19.5 on 40. No model has 100 graded bets, so this is not proof of anything.
- Insight: Dagens spel has no row in the table, on purpose, since its bets come from models that have a row there. Its ROI is on its own page.
- Next: nothing to test until a model has 100 graded bets.

### 2027-01-01 - Dagens spel takes corner bets in the eleven leagues followed for corners

Status: `VERIFIED` by tests, on the real database without writing, and in the browser at 846 and 375 pixels. Published with the owner's yes 2027-01-01. `UNPROVEN` in the job and with money.

- Objective: the owner ordered it. League One, League Two and nine more leagues are followed for corners only and were missing from the list: at 10:59 UTC there were 17 coming matches with open corner bets that the list could not see.
- Rule: unchanged, with one addition in `ev_model/daily_list.py`. In those leagues only `corners_blend_v1` counts, which is corners in the whole match, by match and by team. Corners by half are left out there, since test 408 tried them in the ordinary leagues only. Shots have no model there. Added before the first bet of the list was graded, and for all eleven leagues at once.
- Changed: `odds/backtest_lines.py` also builds the lines of the matches in `corner_matches`, `odds/daily_bets.py` places and grades bets there (counts from `corner_counts`, last odds from bet365's and Unibet's own readings of those leagues), `odds/corner_leagues.py` keeps SofaScore's team numbers with the match and reads the last odds of the new bets, and `/api/v1/bets/daily` has a result for those leagues. No new call to a bookmaker in the placing.
- The page: every card names the league. A match in those leagues has no match page, so its name is not a link. The table of results has a row "I de 11 hörnligorna" once there are bets.
- Fault found in the dry run and corrected: matches stored before the team numbers were kept got bets from Pinnacle's price alone, for example in the Scottish Premiership. The corner model itself makes no bet on teams it does not know, and now the list does not either.
- Research test 415 (private repository), a description on the matches the model was developed on: 1,130 bets in the eleven leagues, promised +4.8, got +5.3 +- 3.5 percent. The same parts in the ordinary leagues: 737 bets, +3.1 +- 4.4. Not new proof. League by league it runs from -26 (Ligue 2) to +26 percent (Greece) on 60 to 180 bets each, which is too few to choose leagues by.
- Tested: 1,668 backend tests and 363 page tests, types, lint and build. First runs of the new tests failed on made-up data that belonged to another league, and on one old test that now expects `corner_leagues` in the report.
- Real database at 11:13 UTC, `build_backtest_lines.py --dry-run` with every write blocked: 93 matches of which 39 in the corner leagues, `daily_bets` 2, `problem` null. Both are in League One on 2 January at Unibet (Cambridge 2.00 and Stockport 1.98). With odds up to 30 hours old allowed: 14 bets, 12 at bet365 and 2 at Unibet. On the ten lines that the model had stored itself the odds were the same and the chance differed by at most .02, from different readings of Pinnacle.
- Limits: a bet needs odds read within the hour, so bet365's bets there come at the next reading from OddsPapi. 15 of the 39 matches (France, Scotland, Spain and Portugal) get none until their team numbers have been read, which happens the next time the match lists are read. Unibet as a fallback has not been tried on old odds in any league.
- Next justified test: one job after publishing, then the first graded bets, and the list's own judgement after 100.

### 2027-01-01 - The older results are back on the start page

Status: `VERIFIED` by tests and in the browser against the live answers at 846 and 375 pixels. Published with the owner's yes 2027-01-01.

- Fault, seen by the owner right after Dagens spel was published: the start page's results card and its link "Alla rättade" had been moved to the new list, which had no graded bets. It looked as if every old bet was gone. Nothing was deleted: the live answers still give 83 graded tips of 218 at Unibet (30 when each match and statistic counts once), 37 at bet365, 121 of the first count model and 125 of ten other models.
- Changed: the start page shows the record of 218 at both bookmakers, and that of the list beside it once it has graded bets. It counts each match and statistic once, as the page it leads to does. The old card counted the same opinion several times (36 of 83) and showed Unibet only.
- The empty view "Rättade" of the list says that the list is new and leads to the older bets. The empty upcoming list says that it is filled when new odds are read.
- Tested: 361 page tests, types, lint and build. No change in the backend.
- Insight: a new list must not replace an old record in sight. The job should also be started at once when a view depends on it.

### 2027-01-01 - Dagens spel: one list with the best bets from every match

Status: `VERIFIED` by tests, on the real database without writing, and in the browser at 846 and 375 pixels. Published as `430d7cf` with the owner's yes 2027-01-01. `VERIFIED` in the job by run 53125874439. `UNPROVEN` with money.

- Objective: the owner ordered one list. The Backtest tab suggests some 200 bets in 50 matches, seen one match at a time, and the start page's best bets read 218 at Unibet only, although bet365 is the main target.
- Rule, locked before the first bet in `ev_model/daily_list.py` (`daily_list_v1`): the four models that passed a test on old odds (`shots_blend_v1`, `targets_blend_v1`, `corners_blend_v1`, `corner_halves_v1`), odds 1.5 to 4, value at least 2 percent, one bet on each statistic in a match, the line with odds nearest 2, one unit. bet365 first, Unibet only where bet365's newest odds hold nothing worth taking. From three days to one hour before kickoff, on odds read within the last hour, and never changed after that.
- Judged as one list after 100 and 300 graded bets, limit 1.96 standard errors. Not on Topplistan, since every bet comes from a model that has a row there.
- New: `odds/daily_bets.py`, `read_api/daily_bets.py`, collections `daily_list_tips` and `daily_list_results`, address `/api/v1/bets/daily`, the view "Dagens spel" first under Spel, and a card on the start page in place of "Bästa spelen nu". The start page's results are now the list's own.
- The bets are placed by `build_backtest_lines.py` and graded by `settle_count_bets.py`. No new call to a bookmaker. A fault there is reported as "daily bets: ..." and does not stop the tab. Late odds and the bet alarm know the new bets. Locked models and their own paper bets are untouched.
- Every bet stores all lines that were worth taking, so "nearest 2" can be compared with "highest value" on new matches.
- Research test 414 (private repository), a description on the matches the models were tested on: 863 bets in 707 matches, +6.3 +- 4.2 percent, shots on target not included. Not new proof. Highest value gave more there than nearest 2 (+8.2 +- 4.1 on corners, +15.2 +- 7.2 on shots). The rule was not changed for it.
- Tested: 1,661 backend tests and 360 page tests, types, lint and build. First runs failed on three wrong expectations in new tests and on one old test in `test_team_shots.py`: `goal_bets.graded` had bound its default reader of last odds too early for the test to replace it. The grading itself was right, and it now looks the reader up when it runs.
- Real database at 10:24 UTC, both job scripts with `--dry-run` and every write blocked: `daily_bets` 11, `problem` null. With every stored odds allowed: 61 bets, 53 at bet365 and 8 at Unibet; 23 on shots, 19 on shots on target, 19 on corners. Results on the page were only tried with made-up outcomes in memory.
- First job, run 53125874439 on `430d7cf`, started by hand with the owner's yes, 10:30 UTC: green, `daily_bets` 11, `problem` null. The live page shows the same 11, all at bet365 and all on matches at 15:00 UTC: 8 on shots, 3 on corners by half.
- Why no Unibet yet, read at 10:35 UTC: on the 13 matches of 1 January Unibet sells corners and shots on target in all and shots in none, and there is no statistic where only Unibet is worth taking. By the stored odds there are 7 on 2 January and 1 on 3 January, which wait for odds read within the hour.
- Limit: bet365's shots on target are read once early and once about two hours before kickoff, so most of those bets come close to the match.
- Next justified test: the first graded bets on 2 January, then the list's own judgement after 100 graded bets.

### 2027-01-01 - A paper model for shots on target at bet365, and the switch to it in the Backtest tab

Status: `VERIFIED` by tests, on the real database without writing, and in the browser. Published as `de57b2d` with the owner's yes 2027-01-01. `VERIFIED` in the job by run 53125874439 (green, `target_matches` 1, `target_bets` 0, `problem` null). `UNPROVEN` with money.

- Objective: the owner chose "shots on target first". 218 was alone on shots on target in the tab, is not proven at bet365 and gave 107 of the 206 suggestions.
- Rule from research test 413 (in the private repository): our number is the average of 218 and the form of the teams, halfway to bet365's own number, both sides, odds 1.5 to 4, value at least 2 percent, one bet per part. 218 alone where there is no form. Why: weight .77 +- .19 beside Unibet's price in 946 matches, and bet365 moved 21 +- 5 percent of the way to us in 75. Only 33 of those were played, so no profit is shown.
- New: `ev_model/team_target_model.py` (`targets_blend_v1`), `odds/target_bets.py`, collections `team_target_tips` and `team_target_results`, address `/api/v1/bets/team-targets`, the view "Skott på mål med lagform" and a row on Topplistan (26 models, so its limit is stricter: 3.10 standard errors).
- The bets are placed by `build_backtest_lines.py`, the last step of `collect-other-books.yml`, from odds read within the last hour. No new call. OddsPapi has no shots on target. A fault there is reported and does not stop the tab.
- No bet is placed when the result files cannot be read in a league that has them, since 218 alone is not the tested number there.
- Changed: `team_form.py` has weights for shots on target, `backtest_models.py` uses the new model at bet365's lines and 218 where only Unibet sells. Grading, last odds and the bet alarm know the new bets. 218's own paper bets and every locked model are untouched.
- Text about test 412 corrected in `backtest_models.py`: 218 was compared with older goal odds there.
- Tested: 1,640 backend tests and 351 page tests, types, lint and build. Three old tests that count the models were updated. The app's count equals the research count within 5e-16 on 1,022 pairs of teams.
- Real database at 10:01 UTC, nothing written: 54 matches, 50 with form. With every stored odds allowed: 51 matches compared and 23 bets, highest value 23 percent. With the real limit of one hour: none at that moment, since no odds were that new.
- Limits: a tab document made before the next job lacks the form on shots on target, so the tab shows 218 alone halfway to bet365 until then.
- Next justified test: that the first job after publishing ends in green with `target_matches` above zero. Then the model's own judgement after 100 played matches.

### 2027-01-01 - The Backtest tab looks like bet365's bet builder, with both bookmakers and value beside the odds

Status: `VERIFIED` by tests, on the real database without writing, and in the browser at 1280 and 375 pixels. `VERIFIED` in the job by run 53114366196. Published as `61af251` with the owner's yes 2027-01-01. Value shown is what a model says, not a proven gain.

- Objective: the owner asked for bet365's shot lines in the Backtest, for the look of bet365's bet builder with the value beside the odds, for hits on hover as in the old app, for the best model on each statistic, and for bet365 and Unibet beside each other in the same column.
- Page: one box for each statistic with team and period to choose, lines nearest even odds first, over and under, bet365 and Unibet beside each other, and a frame around the higher odds. Hover, or a tap on a phone, shows how often that line happened in the chosen team and period, and every match behind it. One team counts its own matches at the same venue and what the opponent lets its opponents have there. Both teams count the home team at home and the away team away. All, the last ten or the last five matches.
- Models: shots `shots_blend_v1` in its six leagues and 218 elsewhere, shots on target 218, corners `corners_blend_v1`, corners by half `corner_halves_v1`, shots and shots on target by half the new `shot_halves_v1` (test 412). Cards, offsides and fouls have no value, since no model has beaten the odds there. The same chance is used for both bookmakers.
- The list of best bets keeps each model's own rule: odds 1.50 to 4.00, at least 2 percent for the form models, and only over at Unibet for 218. Shots by half are not in the list, since they are not tried against odds. The choice of model is gone from the tab.
- New: `odds/backtest_lines.py` and `scripts/forward_v2/build_backtest_lines.py`, the last step of `collect-other-books.yml`. It puts together answers already stored into one small document a match in the new collection `backtest_lines`, which can be built again at any time. No new call to a bookmaker. The result files of football-data.co.uk are read again after 10 hours. A started match is never rewritten.
- New: `ev_model/backtest_models.py`, `ev_model/shot_halves_model.py`, `read_api/backtest.py`. The detail answer of a match has the new key `backtest`, about 24 kB. Locked models, rules and bets are untouched.
- Real database, nothing written: 56 coming matches, 55 with bet365's lines, 55 with Pinnacle's corners, 50 with form, 10 seconds. At first none had bet365's halves, since no answer of Bet365Data was stored yet. After the run of 00:45 UTC below, 16 matches have them, with 84 to 96 lines on shots and 50 to 61 on shots on target each, all 12 parts by half in every one.
- Tests: 1,596 backend tests and 350 page tests pass, and types, lint and build. First runs failed on faults in three new tests, and on the missing row for the collection in the index plan.
- Insight: 218's locked rule for bet365 keeps about 95 percent of its own number (half of the gap, then the learned .45 of it again). So its value grows when bet365 moves away from it. Leeds - Everton, under 7.5 shots on target: odds 2.50 to 2.75 overnight, our number still 8.2, value 5.1 to 15.6 percent. The rule is not changed. The box says that the model is not proven at bet365 and hardly follows the odds.
- Limits: we count yellow cards only, the bookmakers count red too, and the page says so. In each of shots by half the outcome has been 1 to 2 percent above what is expected, so under looks slightly too good there.
- First job with the step, run 53114366196 on `61af251`, 08:39 UTC: green. `build_backtest_lines`: 54 matches, 53 with bet365, 37 with halves, 53 with goals, 53 with corners, 50 with form, `problem` null. The live answer for Leeds - Everton has `builtAt` 08:42 UTC and bet365's lines on shots and shots on target, whole match and halves.
- Read from the live site at 09:35 UTC, nothing written: 54 of 82 coming matches have a document, 9,018 lines and 18,976 odds. The rules of the tab's best bets give 206 suggestions in 49 matches, 167 of them at bet365: 118 from 218, 37 `corners_blend_v1`, 35 `shots_blend_v1`, 16 `corner_halves_v1`. They can only be seen one match at a time, and the start page's best bets read 218 at Unibet only.
- Insight: 107 of the 206 are on shots on target, where 218 is the only model and is not proven at bet365. Its largest values (35 to 61 percent) are the least to be trusted.
- Next justified test: the first run with 2027 matches within 10 hours, see the entry below.

### 2027-01-01 - The first job with Bet365Data and the weather fix ended in green

Status: `VERIFIED` by run 53064253758 of `collect-other-books.yml` on `565092c`, 00:45 UTC. The four runs before it, on `8e0f03e`, had ended in red.

- `bet365_builder`: 16 early readings due, 16 read, none without shots, none unreadable, 16 calls, 380 left for the day, no problem. No late reading was due yet.
- The step with the weather model no longer stops the job. `read_fresh_goals` had no match within its hours, so `shot_matches` and `half_matches` are still zero: `UNPROVEN`.
- Next justified test: the first run with 2027 matches within 10 hours, for `shot_matches`, `half_matches` and the late readings, and throw-ins, goal kicks and free kicks in the late reading of Leeds - Everton.

### 2027-01-01 - One stadium in the wrong place stopped the weather model

Status: `FAILED` in the live job from 2026-12-31 18:06 UTC. The fix is `VERIFIED` by tests and on the real matches without writing. Published with the owner's yes 2027-01-01. `UNPROVEN` in the job until the first run with it is read.

- Found when the reader below was to be published: four runs of `collect-other-books.yml` in a row had ended in red, all in the step `place_conditions`. The other steps of the runs were done as usual, so no odds were lost.
- Cause: SofaScore gives the stadium of Wellington Phoenix (match 16541581) with latitude and longitude in the wrong order, 174.776 and -41.287. All matches are asked for in one call, and the weather service answers 400 to the whole call when one place is impossible. So the model with weather and new coaches decided on no match at all.
- Changed: `scripts/forward_v2/place_conditions.py` turns a place that is only possible the other way round, and leaves out a place that is impossible both ways. The stored answer is not changed. The numbers of the model are untouched.
- Tests: one new test, 1,577 backend tests pass. On the real database without writing: 7 decisions on 3 matches, 4 of them bets, where the live job gives an error.
- Limit: bets placed after the fix on odds read more than 30 minutes earlier are marked as late, as the model's rule says.
- Next justified test: that the first job with the fix ends in green.

### 2026-12-31 - bet365's bet builder lines on shots are read and stored

Status: `VERIFIED` by tests and on ten real answers. Published as `c49b831` with the owner's yes 2026-12-31 23:55 UTC, and the new text is seen in the live page's code. `UNPROVEN` in the job until the first run with it is read, and as a gain: nothing here bets.

- Objective: the owner asked for Bet365Data at RapidAPI to be built in, so that bet365's lines on shots and shots on target in each half start to be saved (no source sells old ones), and so that the shot model is compared with the right line near kickoff.
- New: `odds/bet365_builder.py` and `tests/v2/test_bet365_builder.py` (28 tests). It is a step in the ordinary job `collect_other_books`, and stores in `raw_other_books` with source `bet365data`. No new collection, address or page.
- Read twice for each match: 12 to 36 hours before kickoff, and 10 to 150 minutes before. The first reading is only made when a call is left for the second. Premier League first, then the six leagues of the shot model, then the others, within each by a hash of the match. Neither odds nor results play a part. A match with a bet on shots or on corners in a half goes first near kickoff.
- Stored: the whole answer, about 95 kB packed, with the match, the number of lines and the names of all markets beside it. So throw-ins, goal kicks and free kicks can be looked for later without reading anything again.
- Changed: `goal_bets.py` takes the last odds of `shots_blend_v1` from the late reading, where bet365's every line is found. When that reading is missing or lacks the team, the answer from BetsAPI is used as before. The rule for the bets is untouched and no bet had been placed.
- Changed: the alarm reports the step after three failures in a row. No account with the plan, or shots on sale that cannot be read, counts as a failure. The text on the page of the shot model says that all lines are read as long as there are calls.
- Real answers: 135 to 146 lines on shots in each of ten answers from eight matches, all with both over and under, in the match and in both halves. The means of the two teams add up to that of the match: 17.1 + 10.4 against 27.5 in Leeds - Everton. A first version found none, since the names are parted by another sign than the screen showed. That is why unreadable shots now raise the alarm.
- A dry run with real matches and accounts, nothing written: 15 matches due, 4 read as intended before the limit of the test, none without shots.
- Calls: three accounts have the free plan of 300 a month. The leagues had 312 matches in November and 297 in December, so two readings of each need about 600 a month and three accounts give about 870. More accounts are not needed.
- Tests: 1,576 backend tests and 341 page tests pass, and types, lint and build. First runs failed on faults in the new tests and on one in the code: a reading without the team's lines hid the older source.
- Not included: corners in each half have whole-number lines only in the bet builder, so `corner_halves_v1` still has no last odds. Fouls, cards, offsides and tackles are in the stored answers but nothing reads them.
- Next justified test: that the first job after publishing reports `bet365_builder` with readings and no `failed`, and that Leeds - Everton (1 January 20:00 UTC) shows on the day whether throw-ins, goal kicks and free kicks are sold.

### 2026-12-31 - Paper model for shots with team form

Status: `VERIFIED` by tests, against the research code, on stored real answers from bet365 and OddsPapi and in a browser with made-up results. Published as `1a4990b` with the owner's yes 2026-12-31 13:42 UTC, and the page is seen live. `UNPROVEN` with a real reading and as a profit.

- Objective: the owner said yes to the shot model of research test 410 on paper. `shots_blend_v1`, "Skott med lagform" on the site: its own page under Spel (`/spel?visa=skott-lagform`) and a row in Alla modeller.
- The rule is the one locked in 410. Pinnacle sells no shots, so bet365's own lines say what the market expects. Our own model of the teams, with Pinnacle's goal odds at that moment, says another number. The model takes the number halfway between them in logs. Odds 1.5 to 4, worth at least 2 percent more than they cost, one unit, at most one bet each on the match, the home team and the away team. Six leagues, matches from 1 January 2027, three days to one hour before kickoff. No bet when a team plays another match before.
- New: `ev_model/team_shots_model.py`, `tests/v2/test_team_shots.py`, collections `team_shot_tips` and `team_shot_results`, address `/api/v1/bets/team-shots`.
- Changed: `ev_model/team_form.py` also gives shots, with twelve weights of their own. The frozen `team_form.json` and the corner numbers are untouched. `odds/fresh_goals.py` also keeps bet365's shot lines from the same two answers, so no call is added, and the stored lines are what the verdict of 410 needs.
- Changed for the corner models too: an error in one model with team form no longer skips the ones after it, and the season's results are asked for once also when they cannot be read. The first error is still reported and turns the job red.
- Against the research code: 3,299 moments in 239 matches. With the season's results cut the day before the match, as 410 did, 440 of 440 bets are the same. With only what was known at the moment, as the site must do, our number differs by at most 0.5 percent, 426 of 440 bets are the same, there are 441, and they give +22.9 +- 7.9 percent where 410 gave +22.5 +- 7.9.
- Last odds: 75 stored answers from bet365 near kickoff were read, and the shots are the same as with the reader that 218 uses in 75 of 75. There bet365 has one line for each part, often another than ours. Then the chance on our line is worked out from the line it has. Such a bet has no last odds of its own and is left out of "Slog sista oddset". "Worth" here is by bet365's own last odds without its margin, not by a sharper bookmaker.
- Tests: 1,574 backend tests and 341 page tests pass. Types, lint and build pass. First runs said 2 failures in the new file, both faults in the tests, and 5 in older tests that count models, markets and report fields; those numbers were updated.
- Seen in a browser at 846 and 375 pixels: page, coming and graded bets, table and the row in Alla modeller. No sideways scroll and no console errors. The figures there were invented.
- How much to believe: 410 says our model knows more than bet365 about shots. It does not say the profit is +22.5 percent. The model promised +6.2, and unders gave nothing, so most of it looks like luck. The page says so.
- Judged by 410's demands on new matches: after 100 matches at least half of the weight on our model, and bet365 moving at least 5 percent of the way to us, both at 2.5 standard errors. Under a weight of .25 it falls. Money decides nothing under 1,000 bets. That count is a research script on the stored lines and is not built into the site.
- It is left out of the comparison of stakes, since it bets on the same shots at bet365 as 218. The limit in Alla modeller goes from 3.08 to 3.09 (`MODELS` 25). No model had been read when it was changed.
- Live check 13:44 UTC: `/api/v1/bets/team-shots` answers 200 with 0 bets, the leaderboard has 25 models with `teamShots` among them, and `/spel?visa=skott-lagform` shows the page without console errors.
- Next justified test: that the first job with a match in 2027 reports `shot_matches` above zero and no `problem`.

### 2026-12-31 - Paper model for corners in each half

Status: `VERIFIED` by tests, against the research code, on one real stored answer from OddsPapi and in a browser with made-up results. Published as `e452d6f` with the owner's yes 2026-12-31 13:05 UTC, and the page is seen live. `UNPROVEN` with a real reading and as a profit.

- Objective: the owner said yes to the half-time corners of research test 408 on paper. `corner_halves_v1`, "Hörnor per halvlek" on the site: its own page under Spel (`/spel?visa=hornor-halvlek`) and a row in Alla modeller.
- The rule is the one of 408. The corners of the match and of each team are those of `corners_blend_v1`. 46.98 percent of the home team's and 46.32 percent of the away team's come before half time (7,450 matches before 1 August 2026). When Pinnacle sells the match's first half, that line sets the level there and the rest is the second half. bet365 must pay at least 2 percent more than that is worth, odds 1.5 to 4, at most one bet each on the match, the home team and the away team in each half. The same matches, leagues and window as `corners_blend_v1`.
- One difference: 408 also asked that the bet was worth taking 20 minutes earlier. The site has one reading, so it does not.
- New: `ev_model/corner_halves_model.py`, `tests/v2/test_corner_halves.py`, collections `corner_half_tips` and `corner_half_results`, address `/api/v1/bets/corner-halves`.
- Changed: `odds/fresh_goals.py` also keeps the corner lines of each half from the same two answers. No call is added and the older models see the same lines as before. The new model comes last, and an error there stops nothing else but turns the job red. `goal_bets.py` can grade a bet on one half. The second half is the match less the first, and only when the halves add up.
- The lines are in the answers: a stored real answer (Premier League, kickoff 1 January) has 5 to 9 lines on each of the six at bet365, and at Pinnacle 3 lines on the match's first half and none on the others. Eight copies of it went through the whole job in memory: 8 matches compared, 84 prices each, no problem.
- Against the research code: 350 matches at seven times, 79,193 lines, the same numbers to the last decimals, and 506 of 506 bets the same (the 20 minutes left out in both).
- Tests: 1,554 backend tests (22 in the new file) and 340 page tests (1 new) pass. Types, lint and build pass. The API loads with pymongo and tzdata only. A first run said 2 failed and 3 errors, because `duckdb` was missing in the temporary environment. With it all pass.
- Seen in a browser at 846 and 375 pixels: page, graded bets, the table of halves and the row in Alla modeller. No sideways scroll and no console errors. The figures there were invented.
- No last odds: nobody we read near kickoff sells these lines. So the tile about them is left out, and Alla modeller can drop the model but never call it promising. It is judged by the three demands of 408 on new matches alone, written in the model's file: at least 300 bets, at least half of the truth where it and bet365 differ at 2 standard errors, and money above zero.
- Not a second proof: 927 of the 1,021 bets in 408 were on the same team and side as a bet of `corners_blend_v1`. Both going well counts as one, and it is left out of the comparison of stakes.
- Limits: in 50 of 7,574 old matches the halves do not add up. Such bets are never graded, and the alarm names the match for three days. In 408 the away team's halves and October lost money.
- The limit in Alla modeller goes from 3.07 to 3.08 (`MODELS` 24). No model had been read when it was changed.
- Seen live 2026-12-31 13:07 UTC: the page, the row in Alla modeller (24 models) and `/api/v1/bets/corner-halves` answer, with no bets and no console errors. The job was then run by hand with the owner's yes: run 52970534744 on `841a937`, 13:10 UTC, succeeded with 0 markets and 0 bets, since no match was due. That proves that the job runs with this code, not that it bets.
- Next justified test: that the first job with a match in 2027 reports `half_matches` above zero and no `problem`.

### 2026-12-31 - The copy of a tipster on the site, with its four locked tests

Status: `VERIFIED` by tests, against the research code and in a browser. Published as `fd4a98c` with the owner's yes 2026-12-31 12:05 UTC, and the page is seen live. `UNPROVEN` with a regular run of the job (none had been seen when this was written) and as a profit.

- Objective: the owner asked for the paper bets of research test 403 on the site. `tipster_copy_v1`, "Tipsterkopian" on the site: its own page under Spel (`/spel?visa=tipsterkopian`, one test at a time with `prov`) and four rows in Alla modeller. The rule is `lhd_copy_v1`, locked before the first match it counts, and nothing in it is changed.
- The rule: a team's count is the level of the league at home or away, times how much more the team makes, times how much more the other team lets through. The first stored odds within 24 hours before kickoff, once per market. A: shots at bet365 worth at least 1.1666. B: the same at 1.09, so every bet in A is in B too. C: shots on target at bet365, 1.1666. D: over on shots on target at Unibet, 1.1666. Each is read at 100 bets (B at 200) and once more at double if it was open. Matches from 1 January to 30 June 2027 in the six leagues.
- New: `ev_model/tipster_copy_model.py` (the rule and the verdicts), `ev_model/tipster_counts.json` (72 kB: the two last seasons summed for 120 teams and this season's 1,052 matches to 30 December), `odds/tipster_copy.py`, `scripts/forward_v2/place_tipster_copy.py`, `read_api/tipster_bets.py`, `TipsterBets.tsx`. New collections `tipster_copy_tips` and `tipster_copy_results`, new address `/api/v1/bets/tipster-copy`. The job is a step in `collect-other-books.yml` and makes no calls to anyone.
- Every market it looks at is stored, also when it is no bet, so that a test can be read against all lines the copy counted on.
- Changed: `final_decisions` also separates bets by `market`, for models that bet on several markets of the same statistic. No stored bet has that field, so nothing old is graded differently (all 18 collections of bets checked).
- Against the research code: 269 of 269 markets from 26 to 30 December have the same side, line, odds, time and tests. Placed and graded in memory they give the same results as 403: A 9 bets +19.8 %, B 18 -9.0 %, C 14 -0.7 %, D 5 -28.2 %, all 156 lines at bet365 -13.4 %. Those matches are before the start and do not count. A second run adds nothing.
- Our own results for the 239 December matches against the file: 238 have the same counts, one differs by one shot on target (Championship, 8 against 7).
- Tests: 1,531 backend tests (20 new) and 339 page tests (5 new) pass. Types, lint and build pass. The API loads with pymongo and tzdata only (Windows has no time zones of its own).
- Seen in a browser at 1009 and 375 pixels with the December bets, some moved to 2027: page, filter, model menu, graded bets and the four rows. No sideways scroll and no console errors. One fault found and corrected: result and answer overlapped in the table of tests at 375.
- A test run that said "no tests ran" (started in `frontend/`) was not counted. The suite was run again from the right folder.
- The limit in Alla modeller goes from 3.01 to 3.07, since there are four rows more (`MODELS` 23). The four are left out of the comparison of stakes, because they hold some of each other's bets and are about flat stakes.
- Limits: it is not the tipster's exact bets (34 of 71 the same in 402 and 403). Its old results come from the matches it was fitted to. It uses the shots that are in the database when the job runs; they have come in the same evening since 19 December. A run that is missed is made up for three days on stored odds and those bets are marked; they count in the tests but not in Alla modeller. A new season needs a new file.
- Next justified test: after the owner's yes and publishing, that `place_tipster_copy` reports `markets` above zero for the first match in 2027, and that its bets are the same as those of `lhd_paper.py`, which still runs on the owner's computer.

### 2026-12-31 - Paper model that weighs the form of the teams into Pinnacle's corners

Status: `VERIFIED` by tests, against the research code and in a browser with made-up results. Published as `104f930` with the owner's yes 2026-12-31 10:35 UTC, and the page is seen live. `UNPROVEN` with a real reading and as a profit.

- Objective: the owner asked where the corner model of research tests 397 to 400 could be seen, and said yes to building it on paper. `corners_blend_v1`, "Hörnor med lagform" on the site, its own page under Spel and a row in Alla modeller.
- The rule is the locked one. Pinnacle's lines are turned into a number of corners for the match and for each team, our own team model gives another number, and both are weighed together with the weights of 397 and 400. bet365 must pay at least 2 percent more than that is worth, odds 1.5 to 4, at most one bet each on the match, the home team and the away team, 72 hours to 1 hour before kickoff. When a team plays once more before the match only Pinnacle's number is used. Matches from 1 January to 30 June 2027 in 18 leagues.
- New: `ev_model/team_corners_model.py` (the rule), `ev_model/team_form.py` and `team_form.json` (the team model without pandas, with its state after season 2025 and the numbers of 344 teams), `odds/team_corners.py` (this season's results and which team is which), `tests/v2/test_team_corners.py`. New collections `team_corner_tips` and `team_corner_results`, new address `/api/v1/bets/team-corners`.
- Changed: `odds/fresh_goals.py` also keeps 1X2, whole corner lines, the corner handicap and the numbers of the teams from the same two answers. No call to OddsPapi is added, and the older models see the same lines as before. The new model comes last, and an error there stops nothing else but turns the job red.
- One more source for this job: the season's 18 result files at football-data.co.uk, 1.4 MB in all, which `style_leagues.py` already reads for two leagues. They are read only when a match can get a bet, and stored packed only when something in them is new. When one is down the stored one is used for up to 14 days.
- FAILED and corrected: the first version gave the away team the home advantage too, so its corners came out about 4.9 percent too high. Found by comparing with the research code. A test now holds it.
- Against the research code (test 401 in the research log): corner numbers differ by 0.006 percent on average and 0.13 at most in 120 December matches. In 200 December matches the app and test 400 took 298 bets each, 294 exactly the same. The other four lie at the limit of 2 percent (1.87 to 2.12), where the last decimals of the goal numbers decide.
- Tests: 1,511 backend tests and 334 page tests pass. Types, lint and build pass. The API loads with pymongo as the only package, as on Vercel.
- Seen in a browser at 1009 and 375 pixels, with one real answer from OddsPapi copied to eight matches and invented results: page, model menu, graded bets and the row in Alla modeller. No sideways scroll at 375, no console errors. The figures there say nothing about the model.
- Limits: bet365 only, and about one reading a match, so it takes fewer bets than the test counts and not the same ones. Many bets are the same as in Flera hörnspel and Alla hörnlinor. Lines that Pinnacle does not sell get no last odds. The result files lag some days; the last day read is stored with each bet as `form_until`. A new season needs a new `team_form.json`.
- The limit in Topplistan goes from 2.99 to 3.01, since there is one model more.
- Seen live 2026-12-31 10:36 UTC: the page, the row in Alla modeller and `/api/v1/bets/team-corners` answer, with no bets and no console errors. `V2 Collect Other Bookmakers` was started once by hand on `104f930` (run 52949263979) and succeeded: 58 matches, no league due, `team_matches` 0, `problem` null. So the code loads there, but no odds and no result file have been read by it yet.
- Next justified test: that the first job with a match in 2027 reports `team_matches` above zero and no `problem`. A league is read 1 to 10 hours before kickoff when at least eight matches wait, so 1 or 2 January. Whether the model holds is judged by test 400 at the end of February, not by this page.

### 2026-12-31 - All models can be sorted, and graded bets are one list

Status: `VERIFIED` by tests and live in a browser. `UNPROVEN` on a real phone. Published as `98ad471` with the owner's yes. No model, figure or API is changed.

- Objective: the owner asked for every model in one list that can be sorted by how much it beat the last odds, by result and so on, and for a shorter page of graded bets.
- Topplistan is now called Alla modeller, with the same address. It is sorted by pressing a column or from a menu with nine choices: last odds on average, share of bets that beat them, value without the fee, result, result per bet, share won, number of graded bets, and the result at each bookmaker. The order is in the address (`sortera`, `ordning`). Result per bet is new in the table and was already in the answer.
- Averages and shares on fewer than 10 bets are listed apart, below the others. The limit of 10 is a choice for reading and not a test: without it one single bet at +24.6 percent would have come first. Sums and counts are not split. The place shows only in the usual order. Verdict and place are worked out as before.
- Rättade with both bookmakers: figures and curve for each side by side, then one list of all graded bets, newest first, 15 to begin with, with the bookmaker on every row. A list that was cut short sets the end, so that neither bookmaker looks empty by mistake. The large cards for each graded bet show only when one bookmaker is chosen.
- Found when looking and corrected: at 768 pixels the result was outside the edge of the list, so bets are shown as cards up to 1000 pixels. The place stood in the middle of a list sorted by something else.
- Tests: 333 page tests pass, types, lint and build pass. Two tests of the large cards now open the page with Unibet chosen, where those cards are. The backend is untouched and its tests were not run again.
- Seen live after publishing: sorting by last odds in both directions and by result gave the right order for all 18 models, those with few bets lay apart, and Rättade showed 15 and then all 66 bets of both bookmakers. No errors in the console.
- Next justified test: sort and scroll on a real phone.

### 2026-12-31 - The bets page has one row of choices instead of seven

Status: `VERIFIED` by tests and live in a browser. `UNPROVEN` on a real phone. Published as `c3108da` with the owner's yes. No model, figure or API is changed.

- Objective: the owner found the top of Spel ugly and hard to use: up to seven rows of equal buttons for bookmaker, model, view, time, repeats, strength and type of bet.
- Now one row: a model picker, Kommande or Rättade, and Filter. The picker (`BetToolbar.tsx`, `bet-views.ts`) holds all 21 models and overviews in four named groups, each with the line on what it does that Topplistan already had. The filters are in one panel, and those that are on show as chips that can be taken off. Topplistan has a link of its own beside the heading. On a phone both panels come up from the bottom.
- Old addresses still work. Changing model keeps graded bets graded and keeps the filters.
- Changed behaviour: Dagens modell now shows Unibet only. Before, its page also showed the bets of 218 at bet365 beside it, under the wrong model name.
- FAILED and corrected before publishing: on a phone the panels were placed at the end of the page instead of the screen, so Filter seemed to do nothing. The blur on `.workspace-shell` made it the frame for fixed parts. It is turned off for this page on phones.
- Tests: 330 page tests (4 new) pass, types, lint and build pass. Tests that a filter is missing now open the panel first, so that they do not pass only because it is closed. Looked at in 1280, 768 and 375 pixels with live figures, no errors in the console. The backend is untouched and its tests were not run again.
- Seen live after publishing: five models picked one after another each opened at the right address, graded stayed graded between models, the bookmaker filter showed as a chip, and the phone panel ended at the bottom of a 375 pixel screen. No errors in the console. Going by way of an overview such as Topplistan starts again on upcoming bets.
- Next justified test: open the picker and the filter on a real phone.

### 2026-12-31 - Topplistan shows how far each model beat the last odds

Status: `VERIFIED` by tests and live. Published as `8ad209c` with the owner's yes 2026-12-30 23:40 UTC. No model, rule, verdict or place is changed.

- Objective: the owner asked for how much each model has beaten the last odds in all, in one place. The pages of the models already had it, Topplistan did not.
- `/api/v1/bets/leaderboard` has a new field `close` for each model: bets with last odds, how many beat them, the average and the sum. It is worked out as on the pages of the models. The fee is still in the last odds, and a bet on a moved line is left out. Bets added afterwards are left out as in the rest of Topplistan, so Bästa pris and Väder och tränare show fewer bets there than on their own pages.
- New column Slog sista oddset, green when the average is above zero, red below and neither at exactly zero, as the owner asked. The column beside it is now called Värde utan avgift. The text below says that green in the first is not a profit.
- Insight, live figures 2026-12-30 23:33 UTC from the pages of the models: Modell 218 beat the last odds in 13 of 21 bets, by 9.2 percent on average, and Dagens modell in 16 of 25, by 6.5. Without the fee the bets were still worth -9.6 and -9.5 percent. Few bets, nothing proven.
- FAILED and corrected before publishing: the new column pushed the bet365 column out of sight at 850 pixels. The table is now narrower below 1,000 pixels.
- Tests: 1,491 backend tests (1 new) and 326 page tests (2 new) pass. Types, lint and build pass. Looked at in 1280, 1020, 850, 768 and 375 pixels, with the column filled from the pages of the models since the new API is not live.
- Seen live 2026-12-30 23:41 UTC: `close` agrees with the pages of Modell 218 (13 of 21), Dagens modell (16 of 25), 218 at bet365 (8 of 15), Pinnacle som domare (14 of 20) and Med startelvor (3 of 8). Bästa pris (1 bet, not 9), Väder och tränare (0, not 7) and Oense bolag (20, not 21) have fewer, since bets added afterwards are left out.
- Next justified test: none for the column. The models are judged at 100 and 300 graded bets as before.

### 2026-12-31 - Lås vinsten renamed to Lås om oddset rör sig, locked and unlocked bets apart

Status: `VERIFIED` by tests and live. Published as `62cc485` with the owner's yes 2026-12-30 23:30 UTC. The model, its rule and its stored bets are untouched. Whether it wins is `UNPROVEN`.

- Objective: the owner asked how a model that locks the profit can show a loss, and said yes to a new name, separate figures and fixed buttons.
- Answer, from the live API at 2026-12-30 23:24 UTC: 24 graded bets gave -1.53 units. The one locked bet gave +0.03, the 23 that were never locked -1.56 (12 won). Without the lock the 24 bets had given -0.79, since the locked bet would have won 0.77. 21 of the 24 were added afterwards, so 3 of 300 count when the model is judged. Nothing is proven either way.
- `/api/v1/bets/locks` has a new field `split` with a summary of the locked bets and one of the others. The page shows both as tiles and in a table, and says that a bet is an ordinary one until it is locked. An older cached answer without `split` still opens.
- Fixed: the buttons Ej spelade and Rättade no longer stretch to the height of the list beside them, noted as not corrected on 2026-12-28.
- Older entries below keep the name Lås vinsten.
- Tests: 1,490 backend tests (`pytest -n 6 tests`, Python 3.13 in a temporary environment, 1 new) and 324 page tests (1 new) pass. Types, lint and build pass.
- Looked at in 1280, 850 and 375 pixels with the live answers, where the split was worked out by the new summary code. No sideways scroll at 375. Matcher and Statistik use the same row of buttons and were looked at in 850.
- Seen live 2026-12-30 23:32 UTC: `split` gives +0.03 units on 1 graded locked bet and -1.56 on the 23 others, the same as before publishing. The new name stands in the view and in Topplistan, the buttons keep their height at 850 pixels, no console errors.
- Next justified test: the share locked and the worth by the last odds at 100 graded bets, as before.

### 2026-12-30 - Paper model with up to three corner bets a match

Status: `PARTIAL`. Built and tested in this branch. Not published, nothing written to the database.

- Objective: the owner said yes to a model of its own after research test 394. `ev_model/fresh_corners_model.py`, `fresh_corners_v1`, "Flera hörnspel" on the site. One bet each on the corners of the match, the home team and the away team, at bet365 with Pinnacle as the judge. `corner_lines_v1` is unchanged, for comparison.
- Why: in 394 the 598 extra bets gave +3.4 percent +- 4.5, and 0.90 +- 0.33 of the promised value came true. No profit is shown. The first half gave no answer and is not included.
- Reading: the OddsPapi answers that `odds/fresh_goals.py` already reads for the goals, so no more calls there. Goal bets are stored before the corners are looked at. Last odds and results come from the ordinary sources, and near kickoff that can use some BetsAPI calls for matches where only this model has a bet.
- Judged by the profit at 300 bets, with the match as the unit of the error. Topplistan has 18 models and the limit is 2.99 standard errors. Left out of the test of stakes there, since many bets are the same as in `corner_lines_v1`.
- Found and fixed on the way, both in `fresh_goals_v1`: the bet alarm would have reported missing last odds after ten graded bets, though the model never has any. Matches in the leagues followed only for corners would not have got a result when only this model had a bet.
- Real odds, one reading of five leagues (2 calls), nothing stored: 22 matches had corners at both bookmakers, 7 bets in 7 matches. Pinnacle had no corners yet for the 12 Championship matches. bet365 had 18 to 20 lines on the match and 8 to 14 a team, Pinnacle 2 to 3 and 1. The same reading gave no goal bet.
- Tests: 1,489 backend tests and 323 frontend tests pass, types and lint clean. The page was looked at in 1280 and 375 pixels with those bets, two made-up bets and made-up results, no sideways scroll, no console errors.
- Correction: the entry below said 1,503 backend tests. The published version `8389e47` has 1,477. No test has been removed.
- `UNPROVEN`: a stored bet, a graded bet and any profit.
- Next justified test: publish if the owner says yes, then look at the first reading by the job, expected from about 05:00 UTC on 1 January.

### 2026-12-30 - Paper model on goals with both bookmakers read at once

Status: `PARTIAL`. Built, tested and published as `8389e47` with the owner's yes 2026-12-30. First live run 52849053129 (started by hand) succeeded: 39 matches followed, too few near kickoff to read, so no call was made and the key has not been used by the job yet. The page and `/api/v1/bets/fresh-goals` answer. `ODDSPAPI_KEY` was put in GitHub Actions as a secret first: without it the job fails as soon as there is something to read.

- Objective: the owner said yes to a goal model that reads bet365 and Pinnacle from OddsPapi's own address, after research test 393. There 216 bets on over and under in goals were worth 4.0 percent +- 0.5 (one standard error) by Pinnacle's last odds. The value fell from 7.8 percent in August to 1.7 in December, the choice of goals alone was made after the test was read, and a profit is not proven (+5.3 percent +- 9.5).
- Insight: BetsAPI's goal odds for bet365 grow old near kickoff without saying so. None of the bets `goals_v1` saw there in the check stood at OddsPapi. `goals_v1` is unchanged, and its page now says so.
- Rule, `ev_model/fresh_goals_model.py`, `fresh_goals_v1`: over and under on the goals of the match, half lines, odds 1.5 to 4, worth at least 2 percent, one unit, one bet a match, one hour to three days before kickoff. Not as in 393: a bet does not have to have stood for 20 minutes, since one reading cannot tell. When each price last changed is stored instead.
- Reading, `odds/fresh_goals.py`: two calls for five leagues. Only when at least 8 matches start within 1 to 10 hours, again after three hours, and rationed by `/account`, which costs nothing. In a replay of August to December that gave about 20 bets a month from twenty leagues. That the free plan's 250 calls are renewed each month is `UNPROVEN`. If they are not, the reading stops with 10 left.
- Judged first at 50 bets with Pinnacle's last odds, then at 100 and 300. bet365 is not read again near kickoff, so Topplistan measures this model by Pinnacle's last odds. Topplistan now has 17 models and the limit is 2.98 standard errors.
- Real odds, nothing stored: 39 matches had numbers, a reading of five leagues compared 34 of them and gave no bet. Expected, since about 2 percent of matches give one. The first try failed: two calls in a row are refused with 429. It now waits 5 seconds and tries again after 15 and 30. Pinnacle had been read within three hours of kickoff for 52 of 52 matches in the last days.
- Tests: 1,477 backend tests pass (first written as 1,503, corrected the same day), 322 frontend tests, types and lint clean. Page looked at in 1280 and 375 pixels with two invented bets, no sideways scroll, no console errors.
- `UNPROVEN`: a real bet, a stored reading, a graded bet, and the eight leagues added on 30 December, which get their Pinnacle numbers from the ordinary answers when a match is near.
- Next justified test: the first reading by the job itself, expected from about 05:00 UTC on 1 January. Then nothing until 50 bets.

### 2026-12-30 - A model on every corner line that adjusts itself

Status: `PARTIAL`. Built, tested and published as `f4d1fc8`. First live run 52838730580 (started by hand) succeeded with the new code: no match to learn from yet and no new bet for any corner model. The page and `/api/v1/bets/adaptive` answer. The owner asked for it to be started ("sätt igång den som var bäst ändå"), although research test 392 said that none of the five self-adjusting copies was surely better than the locked rule.

- Objective: `ev_model/adaptive_corners_model.py`, `adaptive_corners_v1`, "Självjusterande" on the site. The copy that came closest in test 392 (2,579 old matches): it guessed as well as `corner_lines_v1` (z -0.2), and its 1,095 bets gave +5.2 percent +- 3.6 with one unit each against +4.3 +- 3.2. A profit is not proven.
- Rule: Pinnacle's chance, moved by a level and a trust that are learned. It learns from how Pinnacle's own odds moved from the first price both bookmakers had to the last one within an hour of kickoff, never from who won. A match counts once. It starts with the 2,535 matches of the test as five sums, so it moves slowly: 91 percent Pinnacle and 9 percent bet365 today. A match is used from the midnight (UTC) after it ended.
- Bets: as `corner_lines_v1`, worth at least 2 percent, odds 1.5 to 4, one a match, the same leagues. A line that bet365 does not sell both sides of is left out, as in the test. `corner_lines_v1` is unchanged.
- Stake: 1 unit for every 10 percent of value, at most 3, the best of the ways in test 388. The page shows the result per unit staked. Topplistan counts one unit a bet for every model, this one too, and leaves its bets out of "Alla ihop" since most of them are those of `corner_lines_v1`.
- Data: `odds/corner_lessons.py` stores one lesson a match in `adaptive_corner_lessons`, from stored answers and without new calls, in the step that places the bets. The bets are in `adaptive_corner_tips` and `adaptive_corner_results`. Every bet holds what the model had learned when it was placed.
- Topplistan now has 16 models, so its limit went from 2.94 to 2.96 standard errors.
- Tests: backend 1,452 and 26 passed, frontend 321 passed, types, lint and build clean. Page looked at in 1280 and 375 pixels with two invented bets, no sideways scroll, no console errors.
- Real data, nothing stored: of 68 matches since 26 December 46 would have given a lesson. The others had no price from Pinnacle within an hour of kickoff or no shared line. Trust would have gone from -0.0886 to -0.0881, so weeks of matches are needed before it differs much.
- `UNPROVEN`: a real bet, a stored lesson and a graded bet. Judged at 300 bets.

### 2026-12-30 - Eight more leagues for the model on every corner line

Status: `PARTIAL`. Built, tested and published as `3207e58` with the owner's yes 2026-12-30 20:24 UTC. First live run 52833057977 (started by hand) succeeded: all lists of matches were read, none failed, and no match in the new leagues was within 36 hours, so nothing was asked at bet365. The page and its API answer. bet365's answer for a match in these leagues has not been seen live, so that step is `UNPROVEN`.

- Objective: the owner said yes to following the eight leagues of research test 391 that the app did not have: LaLiga 2, Serie B in Italy, 2. Bundesliga, Ligue 2, Pro League in Belgium, Super Lig, Super League in Greece and Scottish Premiership. There Pinnacle knew more about corners than bet365 in leagues never used before (0.87 +- 0.31 of the difference came true). 732 bets gave +4.0 percent +- 4.3, so a profit is not proven. All eight or none, never those that did best.
- Only `corner_lines_v1` bets on them. Its rule is unchanged and it is still judged at 300 bets. No other model has been tried there, so their odds are stored as "lines", which no other model reads, and `goal_bets.place` leaves them out for goals and Asian corners. Unibet is not read.
- Order: every other league goes first. bet365 is asked once a match, only when Pinnacle had corner odds on it less than 20 minutes ago, the first kickoff first. At most 20 calls a run and 60 a day, and only while more than 80 are left over all accounts. The searches that only measure (`goal_watch`, `bet365_opening`) have the same limit of 80 and run later, so they may get fewer calls on full weekends.
- Pinnacle: no extra call, the ordinary one holds the leagues. SofaScore: the list of a country and a day once in 24 hours, about 24 calls a day.
- Insight: Pinnacle had corners for all six Scottish matches played today but for none of those on 2 January. Asking bet365 a day ahead would have been wasted.
- bet365's number for Super Lig is not known, since the league rests until 15 January. The app finds it in bet365's list for the day of the match and keeps it.
- Checked on real answers: all eight SofaScore numbers, Pinnacle's numbers and seven of bet365's. Every team name was paired between the sources after four were corrected (Hearts, Laval, Kifisia, Kasimpasa). Tonight's six Scottish matches went through SofaScore and Pinnacle, 6 of 6. bet365 had removed them, since they had begun.
- Tested: 1,443 backend tests pass. The site is unchanged. Nothing was written to the live collections except raw answers of the kind "look", which no model reads by kind but which count against the day's calls.
- Next justified test: after publishing, that a match in one of these leagues has odds from both bookmakers at the same moment. The first are on 2 January. Then how many of the matches the calls are enough for.

### 2026-12-30 - Paper model on every ordinary corner line at bet365, with Pinnacle as the judge

Status: `PARTIAL`. Built, tested and published as `1388114` with the owner's yes 2026-12-30 17:46 UTC. First live run 52806033034 (started by hand) succeeded: 12 decisions, 2 bets, both on the whole match about two hours before kickoff (Coventry City - Brentford under 9.5 at 2.20, Fulham - Arsenal under 8.5 at 2.625). They are on the live page. Grading and last odds of a live bet are `UNPROVEN`. That the bets make money is `UNPROVEN`.

- Objective: the owner said yes to a model of its own beside `pinnacle_v1` after research test 390. There Pinnacle knew more about corners than bet365 on 1,267 played matches (1.17 +- 0.37 of the difference came true), 630 bets gave +4.6 percent +- 4.6, and most were on lines the app does not read.
- Rule, `ev_model/corner_lines_model.py`, `corner_lines_v1`, fixed before the first decision: `corners`, `corners_2_way` and `alternative_corners` for the match, `team_corners` for one team. Time, worth, odds and one bet a match are those of `goals_model.py`, and so is the code that places and grades (`KINDS` in `odds/goal_bets.py`). `pinnacle_v1` and `asian_corners_v1` are unchanged. No extra calls for finding bets: the lines are in the answers already stored. A match with a bet is read once more before kickoff within the same caps, as for the other models.
- Insight: in a market with Exactly, bet365's over 9 is the line 9.5 and under 9 the line 8.5. Set against OddsPapi's prices at the same moments: `alternative_corners` the same odds in 6,027 of 6,666, `corners` in 462 of 512, the plain line in 201 of 255.
- Limit: bet365 answers with one line per team. Without the other team lines 535 of the 630 bets in 390 are left, at +4.3 percent +- 5.0. With only the middle lines 351, at +1.9 +- 5.3.
- Replay on the stored answers, reading only: 62 matches compared, 6.5 prices a time, 22 bets, 17 graded, +3.3 units. Too few to say anything, and none of them is stored.
- Topplistan now allows for 15 models read twice, so the limit is 2.94 standard errors instead of 2.91. Changed before any model had 100 graded bets (most has 28).
- Site: "Alla hörnlinor" under Spel and in Topplistan, `/api/v1/bets/corner-lines`. The alarm for bets without a result follows it.
- Tested: 1,432 backend tests, 320 site tests, typecheck, lint and build. Dry run of the live step against the database: 1 match compared, no bet. Looked at on 1009 and 375 px with made-up bets, no sideways scrolling and no errors.
- Next justified test: that these two bets are graded and have last odds the day after. Then nothing before 300 graded bets, and 100 in Topplistan.

### 2026-12-30 - A first answer from bet365 for every match, so that a line that stands still can be found

Status: `PARTIAL`. Published as `4660cc7` 2026-12-30 14:14 UTC with the owner's yes. The first live run with it, 14:22 UTC, read as intended.

Objective: the owner said yes to more of bet365's calls on lines that stand still, after research test 389 (old matches, imagined lines: +7.1 percent +- 0.8; nothing proven on real bets).

- Found first: more calls on the moves would have changed nothing. `odds/goal_watch.py` had used 4 of its 40 calls that day. It can only follow a move in a match bet365 has answered for once, and of the 55 matches 1 to 3 January six had an answer.
- Change, `odds/goal_watch.py`: every watched match gets a first answer from 72 hours before kickoff until the ordinary reading at 36, and another after 12 hours while shots, shots on target or corners had no lines. The soonest match first, never by odds. At most 8 calls a run and 30 a day with the lists for bet365's numbers, after the moves and before the search for opening odds, and only while more than 80 calls are left.
- Why 72 hours: of the eight stored answers 36 to 72 hours before kickoff five had shots and seven had corners. Few, so `first_complete` in the job's report shows how it goes.
- Calls: nine accounts with 22 usable each, 198 a day. The busiest day so far used 154.
- The rule of `standing_line_v1` is unchanged, it gets more to look at. Its bets before and after this are placed on differently many answers.
- Side effect: the models for goals and Asian corners read every raw answer "from the first one", by their own rule. With Pinnacle's odds beside it they can now place their one bet a match up to three days ahead. The models that read stored price rows see nothing of it.
- Tests: all 1,429 Python tests pass (`pytest -n 6 tests`, 7 new). The page is untouched. Tried on the real database with writes stopped and a made-up bet365: 50 matches watched, 10 in the window, 3 had an answer, 7 waited.
- CodeGraph is not set up here and was not used: one module and its callers were read in full.
- `VERIFIED` live 14:22 UTC: 62 matches watched, 18 waited for a first answer, 8 calls (2 lists, 6 answers), 0 moves. No answer had all three statistics: two had corners only, two shots and shots on target only, two none. They are asked again after 12 hours. No early bet was placed.
- Calls: 165 over nine accounts in the 24 hours before the run, more than the 154 named above. No account has gone below the two calls it must keep, by its own quota answer. An account can show more than 22 in 24 hours, since each is renewed at its own time of day. The three refusals are accounts without a subscription.
- `UNPROVEN`: how many more bets it gives, and that they win. Next: read the job's report a day after publishing, and research test 383 again at 30 matches (22 now).

### 2026-12-30 - Stakes by value beside flat stakes in Topplistan

Status: `PARTIAL`. Published as `759f6a6` with the owner's yes 2026-12-30 13:43 UTC. Live 13:45 UTC: the leaderboard answers with both ways to stake and the data alarm is ok. Nothing is judged yet.

Objective: the owner asked for money management on the models there are. Research test 388 rejected a ladder of lines and doubling after a loss, and found stakes by value better than flat ones on 605 old bets.

- Rule, `ev_model/value_stakes.py`, fixed 09:56 UTC before the first match it is judged on: 1 unit for every 10 percent of value, at most 3 units. The bets and the models are unchanged, and nothing new is stored.
- The limit of 3 units was not in the test. Tried on the same old bets afterwards: -15.1 against -16.7 percent by Unibet's last price, results +29.0 against +19.6 percent per unit staked, and 12 percent of the bets at the limit.
- Judged once, on the first 300 graded bets with last odds in matches from 2026-12-30 15:00 UTC on, all models together. Lås vinsten and Två håller med borrow their bets and are left out of the sum.
- Graded bets so far, 123 without the borrowed ones: worth by the last odds -4.2 against -5.3 percent, results -4.2 against -13.3. These were seen before the rule was fixed and count for nothing.
- Tests: 1,422 Python tests and 319 page tests pass, and types, lint and build pass. Seen with the real bets on desktop and 375 px, and with only the safer bets.
- `VERIFIED` in passing, 13:45 UTC: the real jobs have placed and graded the first bet of both the goals model and the Asian corners model, on Brisbane Roar - Perth Glory. Both lost. The one on goals has no last odds from bet365.
- `UNPROVEN`: that stakes by value are better on new bets. It makes a minus smaller and not a plus.

### 2026-12-30 - A model of its own for bet365's Asian corners, with Pinnacle as the judge

Status: `PARTIAL`. Published as `1ad04a5` 2026-12-30 00:58 UTC at the owner's request to start it so that it takes bets. Live 01:00 UTC: the address for the bets answers, Topplistan has 14 models and the data alarm is ok. The job has not run with it yet, the next one is due 02:37 UTC. No bet has been placed by it yet.

Objective: the owner wants to follow the bets of research test 387 (19 of 57 matches gave a bet, worth +4.9 percent by Pinnacle's last odds on 18 bets where 20 were asked for: too little data, points to yes).

- Rule, `ev_model/asian_corners_model.py`, fixed before the first decision: Asian total for the match and for the first half, and Asian handicap. The rest is as in the goals model, and so is the code that finds, stores and grades (`odds/goal_bets.py`). The ordinary corner lines stay with "Pinnacle som domare", so the two can hold bets on the same match.
- New against 387: bet365's odds may be at most an hour old. Replayed on everything stored, in memory only: 14 bets in 50 matches, 28 percent. Of the five that fell away, three (Grimsby, Wrexham, Hull) rested on odds older than an hour, and two (Portugal, 28 December) on a time when Pinnacle's corners were not read there. A sixth came at a later reading. The others have the same odds and worth as in 387.
- Six of the replayed bets could be graded: 3 won, 3 lost, -0.25 u. Too few to say anything, and NOT stored. The model starts empty.
- The first half is graded on the corners of the first half. In the leagues followed for corners those are now stored as well, from the same answer as before.
- Topplistan has 14 models, so the limit went from 2.89 to 2.91. No model had been read.
- `place_goal_bets.py` places both. One that fails does not stop the other, but the step fails and says which.
- Dry run on the real database 2026-12-30 00:55 UTC: one match compared by each model, no bet.
- Tests: 1,417 Python tests and 317 page tests pass, and types, lint and build pass. Seen on desktop and 375 px with the replayed bets in memory.
- `VERIFIED` in passing: the goal watch read bet365 by itself for the first time, 00:48 UTC, stored as `goals_moved`.
- `UNPROVEN`: the first stored bet, its last odds and its grading in the real jobs, for both this model and the one for goals.
- Known weakness: Pinnacle seldom changes its corner odds, so its last odds say little. The results decide.

### 2026-12-30 - A model of its own for goals at bet365, with Pinnacle as the judge

Status: `PARTIAL`. Published as `b6b7059` with the owner's yes 2026-12-30 00:49 UTC. Live 00:51 UTC: the address for the bets answers, Topplistan holds it and the data alarm is ok. No bet has been placed by it yet.

Objective: the owner wants to follow such a model although research test 386 pointed to no (odds about 7 percent too low on average, 15 bets in 64 matches, and one bet in ten held against Pinnacle both before and after).

- Rule, `ev_model/goals_model.py`, fixed before the first decision: total goals, one team's goals, handicap and 1X2 for the whole match. Odds 1.5 to 4 worth at least 2 percent more than they cost by Pinnacle's odds without the margin, the two read at most 20 minutes apart. One bet a match, the first time there is one. The limit of 386 on time is kept. New is that the odds may be at most 60 minutes old when the bet is stored.
- `odds/goal_bets.py` finds, stores and grades the bets on stored answers and makes no calls. It runs after the job for other bookmakers (`place_goal_bets.py`) and in the watch before kickoff after each answer from bet365. The leagues followed for corners take part. Matches with such a bet are now among those whose last odds, and in the corner leagues whose score, are fetched, so some of bet365's late calls go to them.
- Grading: a quarter line is two half bets, and the money comes back on the line itself. Such a bet is shown as money back and counts as graded with profit 0. Topplistan uses bet365's own last odds with the margin taken out of every side. Pinnacle's last odds are stored beside it.
- Topplistan has 13 models, so the limit went from 2.87 to 2.89. No model had been read. The goals are not part of "Två håller med".
- Page: Spel, "Mål på bet365". It says that the test pointed to no and that nothing is proven.
- Replayed on everything stored, 312 answers, in memory only: 61 matches compared and exactly the 15 bets of 386. Ten could be graded: 3 won, 4 lost, 3 money back, +4.75 u. Luck at this size, inspected before, and NOT stored as bets. The model starts empty from its first run.
- Dry run on the real database 2026-12-30 00:45 UTC: 0 decisions, nothing to grade.
- Tests: 1,408 Python tests and 316 page tests pass, and types, lint and build pass. Fifteen page tests ran out of time when five programs ran at once, and all passed when run again in two parts. Seen on desktop and 375 px with the replayed bets in memory.
- FAILED and corrected before the commit: the new read module was first written over the existing `read_api/goal_bets.py`, which gives the goal odds of a match page. It was restored from git unchanged, and the new one is `bet365_goals.py`.
- Research test 387 the same night (Asian corners at bet365 by Pinnacle) is in the private repository: 33 percent of the matches give a bet and they are worth +4.9 percent by Pinnacle's last odds, on 18 bets where 20 were asked for. Too little data, points to yes. No model built.
- `UNPROVEN`: the first stored bet, its last odds and its grading in the real jobs.
- Next: look at the first decisions a day after publishing, and run 386 and part A of 387 again when each has 20 bets with last odds.

### 2026-12-30 - The first runs of the goal watch, the standing lines and Scotland and Portugal

Status: `PARTIAL`. All three ran by themselves and succeeded, but none has placed a bet yet. This replaces "UNPROVEN until its first run" in the entries below.

- Job for other bookmakers, 2026-12-30 00:02 to 00:04 UTC, read from the database afterwards:
  - Goal watch: 63 matches stored, 6 lists without failure, no calls to bet365. Expected, since the first run has nothing to compare with.
  - Scotland and Portugal: 7 matches read, paired and decided, 0 bets.
  - Opening measurement: 17 matches followed, 1 call.
- Standing lines, 00:04 UTC: succeeded, 0 bets.
- The data alarm is ok and no part has failed.
- `UNPROVEN`: that the watch reads bet365 when goal odds move, and the first stored bet, last odds and grading for both models.
- Next: look at the goal watch again after a day.

### 2026-12-30 - How our odds stood against the last ones, in colour and added up

Status: `VERIFIED`. Published as `a644719` with the owner's yes 2026-12-30 00:00 UTC. Live 00:02 UTC: the answers hold the new counts and the curve for bet365, and the data alarm is ok.

Objective: the owner asked for a running sum of how much we beat the last odds, how many went the wrong way, red when we did not beat them, white when equal and yellow for about the same.

- Spel, Rättade: the last odds are green when ours were better, red when worse, white when equal, and yellow when the two differ by at most 3 percent. The difference in percent stands under the odds, so the colour is not alone in saying it. The same words and colours stand on the bet cards.
- Why 3 percent: it is one or two steps in Unibet's own list of odds (2.50, 2.55, 2.60). In 78 graded bets there was a natural gap there: none between -2.8 and -4.6, and none between +2.6 and +3.8 percent. It is a choice for the eye only. No verdict and no bet uses it.
- The tile "Slog sista oddset" counts better, about the same, equal and worse, and shows the sum. `closeSplit` in every summary of the read API, so the other models' pages show it too. "Slog" still means any better odds at all.
- The result curve has a third line, "Mot sista oddset". The bookmaker's fee is not taken out of it, and the page says so. The answer for bet365 now has a curve as well.
- Seen on real bets 2026-12-30 00:00 UTC, model 218, one bet a row: Unibet 9 better, 2 about the same, 3 equal, 2 worse, together +1.08 u over 16. bet365 6 better, 4 equal, 0 worse, together +0.62 u over 10. Far too few to say anything, and the fee is still in it.
- Tests: 1,378 Python tests and 313 page tests pass, and types, lint and build pass. FAILED first and corrected: two page tests that looked for the old text.
- The weekly copy: the corrected version was run once by the task scheduler. Whole, 67 collections, 1,006,967 documents, 591 MB, 8 minutes. It replaced the one from earlier the same day only when it had been checked.
- Next: nothing here. The figures need about 100 graded bets before they say anything.

### 2026-12-30 - bet365 is read when the goal odds move, and a copy of the database every week

Status: `PARTIAL`. Published as `991d5a8` with the owner's yes 2026-12-29 23:47 UTC. Live 23:49 UTC: the start page and the addresses for bets answer, and the data alarm is ok and knows the weekly copy. The first scheduled copy is whole: 67 collections, 1,006,962 documents, 591 MB, nothing wrong when read back, 9 minutes. That the watch reads bet365 by itself is `UNPROVEN` until the job has run with it.

Objective: the owner said yes to all five next steps: compare ten odds with the app, read bet365 when something happens, secure the work, check grading and last odds, and take bets earlier if the measurement supports it.

- `odds/goal_watch.py`: each run of the job for other bookmakers reads Unibet's lists, which are open, and works out the expected goals of every coming match in bet365's leagues. When they have moved a count by 2 percent or more since bet365's last answer, bet365 is read for that match. At most 8 calls a run and 40 a day, the largest move first, never in the last 150 minutes, which have a job of their own. Only the raw answer is stored, so only the model for standing lines uses it. New collection `goal_watch`, and the data alarm reports it when it fails three runs in a row.
- Read-only on real data 29 December: 6 lists, no failure, 1 second, goals for 63 of 64 coming matches (Celta Vigo - Deportivo has none). On Unibet's stored answers of four days, 281 answers in 64 matches, such a move happened 6 to 7 times a day. Those are read more seldom than the watch will, so the real number may differ.
- `backup_database.py weekly`: a copy every Sunday 10:00 Swedish time, or when the computer is next on, by Windows' task scheduler ("Ullebets veckokopia"). It runs from `C:/dev/ullebets-kopia`, keeps the four latest whole copies and writes `log.txt` beside them. The data alarm warns after ten days without one.
- FAILED and corrected: the first scheduled run wrote over the copy from earlier the same evening, file by file, since both had the same date. A run that stopped halfway would have left no whole copy. A copy is now made beside the others and takes its name only when it has been checked.
- The research, tests 1 to 384, is in a private repository, with GitHub Actions turned off there. Before the upload every version of every file was searched for the 17 secret values of this computer and for common patterns: only the made-up address in `.env.example`. Without signing in the address answers 404.
- Grading and last odds 29 December 23:32 UTC: no bet on a match that began more than four hours before lacks a grade. bet365: 15 of 15 graded have last odds or a worked out value. Unibet: 78 of 111 have last odds; of the 33 without, 4 are from the evening of the 29th.
- How old the odds are: on 233 answers from bet365 in four days the source had renewed the odds 3 to 7 minutes before we read them (median), at most 54. Of 45 lines read again after 15 hours in five matches, 17 had moved. So the source is not standing still as a whole. That it shows what the app shows is `UNPROVEN` until the owner has compared.
- Earlier bets: nothing changed. The measurement has followed five matches in three leagues, all of which already had odds 56 to 106 hours before kickoff. An answer is expected around 5 January.
- Tests: 1,377 Python tests pass, 10 of them new. No page was changed, so the page tests were not run again.
- Remaining: the first run of the watch in the job, and the owner's comparison with the app.
- Next: when the comparison is done, decide whether the model for standing lines can be trusted at all.

### 2026-12-30 - A paper model of its own for Scottish Premiership and Primeira Liga

Status: `PARTIAL`. Published as `dcfc95b` with the owner's yes 2026-12-29 23:24 UTC, merged with the model for lines that stand still. Live 23:26 UTC: the page and its address answer, also in a phone's width, Topplistan has twelve models, no errors in the browser. It judges real coming matches, but has found no bet in the first seven. Whether it makes money is `UNPROVEN`: there are no old prices from these leagues.

Objective: shots on target at Unibet in two leagues that 218 does not know, without touching 218 or any other model.

- Sources, 29 December:
  - Unibet: all six Scottish matches on 30 December and Estoril-Alverca have lines for the whole match and for both teams, only over. The matches of 2-4 January had none yet.
  - SofaScore: matches and statistics for both leagues. Against football-data for 26 December 4 of 5 Scottish matches had the same count, Celtic-Motherwell differed by one.
  - All seven matches were paired right, by a written list of names. Two names are guesses, Estrela at Unibet and Academico Viseu at SofaScore. An unknown name gives no bet.
- The rule is in `ev_model/style_model.py` and was written before any bet was looked for: goal odds and the teams' own style, learned on 2021-2026 and frozen in `style_model.json`; then halfway between that forecast and Unibet's; only over at odds 1.5-4 with a positive value; one decision per match, at most 36 hours ahead.
- Test decided beforehand, old matches without prices (`scripts/research/freeze_style_model.py`): `PASSED`. The team's style adds to goal odds in Scotland (1,257 matches, z -2.8), Portugal (1,668, z -3.0) and together (z -4.1). It says nothing about the price.
- Own collections (`style_matches`, `style_snapshots`, `style_counts`, `style_tips`, `style_results`), own route `/api/v1/bets/style`, own tab and own row in Topplistan. The last odds, the grading and the alarm know it. Unibet and football-data are open; SofaScore uses the ordinary accounts.
- Topplistan has twelve models with this one and the one for lines that stand still, so its limit goes from 2.84 to 2.87 standard errors for all of them. No verdict had been read. No other model's rule, bets or results were changed.
- Read-only on the real database, with every write refused: 7 matches read, 7 paired, 7 decided, 0 bets. Nothing was stored. The best line in each match was worth -4.8 to -7.8 %.
  - Insight: our forecast lay 5 % above Unibet's on average, above in all 21 comparisons. A bet needs about 12-13 % on a whole match and 15-21 % on a team. Bets will therefore be rare, and 100 graded ones may not come this season.
  - The rule was not loosened to get a bet. For information only: with our forecast alone, without the halfway step, the same matches give 2 bets, at +3.4 and +1.1 %. Test 378 found such a forecast worse than 218 at the same odds.
- Tests: 1,354 Python tests (`pytest -n 6 tests`, 21 new cases) and 309 page tests (2 new) pass, and lint and build pass. The new tab was tested with made-up answers only, not looked at in a browser. FAILED once and passed when run again: `test_lock_bets.py` could not be read because PyYAML was missing on this computer.
- Limits: Unibet shows only over here, so its fee cannot be seen and .07 a side is assumed from the leagues of 218. The forecast learned from closing goal odds but is used up to 36 hours before. The model stops after season 2026/27.
- CodeGraph is not installed on this computer and was not used. The log was read in its latest entries, not in full.
- After the merge: 1,367 Python tests and 312 page tests pass, and types, lint and build pass. Read-only once more on the real database 23:20 UTC: 7 matches read, paired and decided, 0 bets, best line -2.9 to -5.8 %. FAILED first: the trial read no matches, since it was started without the keys of the source. The job on GitHub has them.
- Remaining: the job has not run with this model yet. The first stored decision, last odds and grading on a real match are `UNPROVEN`.
- Next: read the first run of the job for other bookmakers, then the first graded bet.

### 2026-12-30 - A model for bet365's lines that stand still

Status: `PARTIAL`. Published as `e429f7e` with the owner's yes 2026-12-29 23:10 UTC. Live 23:11 UTC: the page and its address answer, Topplistan has eleven models, no errors in the browser. That the job places bets by itself is `UNPROVEN` until its first run, and no bet has been stored. That it makes money is `UNPROVEN`.

Objective: the owner said yes to testing whether bet365 is slow when goal odds move. On its stored answers the goal odds should have moved the count by 2 percent or more 141 times, and 79 percent of those lines had not moved at all (tests 383 and 384 on the research branch, with their limits).

- `ev_model/standing_line_model.py` (`standing_line_v1`): the count bet365's line points at, moved by what its own goal odds have done since the first reading with the same line and odds. Over or under, at least 2 percent worth, odds 1.5 to 4, once per match and statistic, never changed. The rule was written before any result of its matches was read.
- `odds/standing_lines.py` places the bets on answers already stored, at most 30 minutes old. It makes no calls. It runs last in the job for other bookmakers, and in the watch before kickoff after each answer from bet365. If it fails there, the reading goes on.
- Graded as the other bets at bet365. Its worth is taken from Unibet's last odds on the same line, since bet365's own last odds are the line it says is wrong. Without that line at Unibet there is no worth.
- Page: Spel, "Linor som står still". Address `/api/v1/bets/standing`. Topplistan has eleven models, so its limit goes from 2.81 to 2.84 standard errors. No verdict had been read.
- `bet_alarm.py` reports its bets if they are never graded, but not for missing last odds.
- Read-only on the real database: on the stored answers it would have taken 5 bets in 3 matches on 29 December. They are not added. Right now there is no bet to take.
- Tests: 1,346 Python tests and 310 page tests pass, and the build passes. FAILED first and corrected: odds that are not numbers stopped the reading of an answer, and the build refused a made-up time in a page test.
- Limits: few readings before kickoff, so a line may have moved and come back unseen. A real bet needs the line to still be there, and bet365 may limit accounts that only take old lines.
- Also checked: n8n has no failed run of the Discord flow since its new version was published. It stores only failed runs, so that it has run is not shown by this.
- Next: 100 and 300 graded bets.

### 2026-12-29 - A model that waits for two ways of counting to agree, bet365 in Discord, and a copy of the database

Status: `PARTIAL`. Published as `d094fe3` with the owner's yes 2026-12-29 22:44 UTC, and the Discord flow at the same time (n8n version `3a4184b4`). Live 22:46 UTC: the page and its address answer, one bet is waiting, Topplistan has ten models, the data alarm is ok. A message about a bet at bet365 sent by the flow is `UNPROVEN`: no such bet had been taken in the last three hours. That any of it makes money is `UNPROVEN`.

Objective: the owner asked for ten large improvements. Seven were research on old matches and are logged on the research branch. These are the three that were built.

- `ev_model/agreement_model.py`, `read_api/agreement_bets.py` and `/api/v1/bets/agreement`: a paper bet only when our forecast (218 and those built on it) and the comparison of bookmakers have taken the same bet. It is taken at the odds of the one that came last. The rule was written before any pair was looked for. Nothing is stored and no other model is touched.
  - Read-only on the real database: 1 such bet so far, waiting. They will be few.
  - Topplistan now has ten models instead of nine, so its limit went from 2.77 to 2.81 standard errors. No verdict had been read.
- n8n `ePgUWLHdmNb7M1nD` "Nya spel": the flow also writes the bets at bet365, over and under, and the lowest odds at which each bet is worth taking. A run with made-up data and Discord bypassed succeeded; the finished message has not been seen. The figures it needs are there for all 12 bets at bet365 that were open at that time. Storage settings read back: success none, error all, manual false, progress false, 300 s limit.
- `scripts/forward_v2/backup_database.py` with `storage/backup.py`: copies every collection except those built again from others to a folder on this computer, reads the files back and compares counts and checksums. The way back only adds missing documents and never changes one. It is never stored on GitHub, since the repository is public.
  - First copy 2026-12-29: 67 collections, 1,004,568 documents, 591 MB, 8.5 minutes, every file read back without a fault. Six collections compared with the database afterwards, without writing (602,708 documents): nothing in the copy was missing there.
- Tests: 1,333 Python tests and 307 page tests pass, and the build passes. FAILED once and passed when run again alone: one page test that took too long while everything ran at once.
- Remaining: nothing starts the copy by itself. A whole database has not been restored.

### 2026-12-29 - When bet365 puts up its lines

Status: `PARTIAL`. A first look is done. The measurement is published as `14af715` with the owner's yes 2026-12-29 20:19 UTC; run 52605684612 succeeded, followed 17 matches and made 0 calls, since the budget was kept for the ordinary readings. The exact time, and how much the lines move, are `UNPROVEN`.

Objective: the owner said yes to finding out how early bet365 sells shots, shots on target and corners. The ordinary reading comes 18 to 36 hours before kickoff, so nothing earlier had been seen.

- First look 29 December, about 20:15 UTC, 22 calls with the owner's accounts: 6 league lists and one match for each league and day, 16 matches, 56 to 183 hours before kickoff.
  - England and Australia: all three statistics at every match read, 56 to 114 hours before. They came out earlier than that.
  - Spain and Italy: shots and shots on target at 96 and 87 hours, no corners. Nothing at 120 hours or more.
  - France: corners only, at 92 and 114 hours. Germany and the Netherlands had no match of ours to read.
  - One match in each place, one moment. It shows that lines are out two to three days before we read them, not when they come.
- New `odds/bet365_opening.py`, last in the job for other bookmakers: one match for each league and day, chosen by sha256(match_key), from eight days ahead until the ordinary reading takes over. Every twelfth hour, every eighth the last five days while something is missing.
- At most 40 calls a day and 8 a run, and only while more than 80 are left over all accounts. On the fixtures now known it wants 39 readings the first day, then 31 and 25. About 70 a day are unused.
- Stored as raw answers of their own kind, never as price rows. No model, bet, grading or alarm reads them. The matches' numbers at bet365 are stored with the ordinary ones.
- `report_other_books.py` shows it as `bet365_opening`: when each statistic came out, and how much line and count moved until the ordinary reading.
- Tests: 1,323 Python pass (8 new). The report was run read-only on the real database, with only the first look in it. No page was changed.
- FAILED once in a test and corrected: accounts unused for a day counted as empty, which would have stopped the measurement on quiet days.
- Limit: the hours are only as exact as the time between two readings.
- Next: after one week, read `bet365_opening`. If the lines are out days earlier and move much, test an earlier decision as a model of its own. The present models keep their time.

### 2026-12-29 - The late corner reading works live

Status: `VERIFIED` for the reading on its first evening. Whether the grading uses it is `UNPROVEN` until the matches are graded.

- Read-only at 19:36 UTC, before the 19:45 matches: bet365 13 of 13 matches with bets read 29-30 minutes before kickoff, Unibet 4 of 4 at 29 minutes. The watch was run 52549433308, started by hand at 15:11 UTC.
- The rolling fixtures and the settlement were late again at 19:36 UTC and were started with `guard_schedules.py --apply`.

### 2026-12-29 - A guard outside GitHub, and the closing watch in the alarm

Status: `PARTIAL`. The alarm is published as `1d620e5` with the owner's yes 2026-12-29 15:34 UTC. Live 15:37 UTC: status ok, watch alive. The Discord text was published in n8n right after (version `14621b04`); a real fault sent by it is `UNPROVEN`. The guard was switched on 19:38 UTC, when the owner had put the key in.

- n8n workflow `1eG9iltJ4PFeXZ0h` "ULLEBETS - Vakt för GitHub-jobben": every 10 minutes it starts `v2-schedule-guard.yml` with `apply=true`. Which jobs are late is still decided by `guard_schedules.py` alone, so the rules live in one place. Settings read back: success data none, error data none, manual false, progress false, 120 s limit. A failed call goes to the shared error handler.
- The same request sent from this computer at 15:18 UTC: 200, run 52550667982 succeeded, found the settlement overdue and started it. From n8n `VERIFIED`: one run by hand 19:37:18 UTC, then by itself 19:40:54 and 19:50:53, all succeeded. That it starts a late job from n8n is `UNPROVEN`, nothing was late then.
- `/api/v1/data-alarm` has a ninth job, `closing_watch`: a fault when an ordinary match starts within 35 minutes to 3 hours and the watch has given no sign of life for 45 minutes. Set beside the 377 runs of 21-29 December it would have spoken once, today from 15:05 UTC.
- FAILED and corrected in a draft: the Discord alarm (`o0hFXAuRvoYwOgMb`) only read stopped jobs and matches, so the ungraded bets, missing last odds and failed parts published earlier today never reached Discord. The text now has them, bet365 and the names of the newer jobs. Eight checks of the text passed in Node, and a run in n8n with made-up data and Discord bypassed succeeded.
- Tests: 1,315 Python tests pass. Read-only on the real database at 15:16 UTC: status ok, watch alive.
- Next: after a few days, count how late the jobs have been with the guard on.

### 2026-12-29 - The evening watch did not start by itself

Status: `FAILED` and started by hand. The cause outside GitHub is `UNPROVEN`.

- At 15:10 UTC neither the closing watch nor the odds job had started since 12:57, though the first match was due at 18:00 and the watch looks four hours ahead. GitHub reported no fault. It starts few scheduled runs here, and the hosted guard is scheduled the same way.
- The runs every half hour until 11:29 UTC were started from the owner's account, in the pattern of the installed schedule guard. It is not on this computer, and has started nothing since. The likely reason is that the other computer is off, which has not been checked.
- Started with the project's own `guard_schedules.py --apply` at 15:11 UTC: closing watch 52549433308 and odds job 52549425879, both on `15cb762`. The watch can run until about 20:31 UTC, past the matches at 19:45.
- The data alarm did not see it: it allows the odds job four hours and does not follow the closing watch at all.
- Next: a guard that depends neither on GitHub's schedule nor on a computer being on, and the watch in the alarm.

### 2026-12-29 - The data alarm follows the paper bets too

Status: `VERIFIED` by tests and on the real database. Published as `15cb762` with the owner's yes 2026-12-29 13:14 UTC. Live 13:16 UTC: status ok, 51 bets checked in 0.9 s.

Objective: the owner said yes to an alarm for bets that are never graded or lack last odds. Yesterday's missing grading was found by the owner, not by the alarm.

- New `verification/bet_alarm.py`, part of `/api/v1/data-alarm` and of the GitHub issue that mails the owner. Three things raise it: a bet of any model without a result 12 hours after kickoff, or 18 in the leagues followed for corners; more than half of at least 10 graded bets at a bookmaker without last odds; and a step for bet365 or the corner leagues that failed in each of the three latest runs, which the job itself counts as succeeded.
- The limits come from what is normal: of 357 graded decisions half were graded within 3.9 hours of kickoff and all within 9.4. About one in five bets at Unibet lacks last odds without a fault, so single ones are not reported.
- Looks three days back. A postponed match is left out, a moved one counts from its new kickoff, and a match already reported without a result is not named twice.
- Real database: no alarm now, nor as of any of the last seven days, 53 bets checked, 1.5 s. Asked as if it were nine hours later it names Melbourne Victory - Wellington Phoenix with 6 bets, so it does see a bet that is left.
- Tests: 1,314 Python pass (14 new). No page was changed.
- Limit: GitHub mails only when the issue opens. A new fault while one is already open changes the text without a mail.

### 2026-12-29 - The last odds in League One, League Two and Primeira Liga are read half an hour before kickoff

Status: `VERIFIED` by tests and a dry run on the real database. Published as `f15733d` with the owner's yes 2026-12-29 12:38 UTC, site built 12:40 UTC. `UNPROVEN` live: the closing watch has not run with it.

Objective: the owner said yes to reading these leagues closer to kickoff. They were read only when the ordinary job happened to run, so the last odds could be two and a half hours old.

- `read_last` in `odds/corner_leagues.py`, called every minute by the closing watch: 10 to 30 minutes before kickoff each bookmaker with a bet on the match is read once. If something is missing it is tried again after ten minutes. The reading by the ordinary job is kept as a reserve.
- bet365's answer is stored as `track`, which no decision reads. The grading already takes the last reading before kickoff, so nothing changed there. Bets, limits and models are untouched.
- It stops when 60 calls are left, as the following of the ordinary leagues does, and shares a thread with it so the two never spend calls at once.
- Dry run with the clock set to 19:16 UTC: 13 matches would be asked for at bet365, and Unibet was really read for 4 of 4 matches, 38 corner rows. bet365 was not asked and nothing was stored. At 19:14 nothing was due. The worst hour tonight is estimated at 68 calls of the 81 the nine accounts allow.
- Tests: 1,300 Python pass (4 new). No page was changed.
- Limit: when no ordinary match is near, the watch only looks in when GitHub starts it, about twice an hour. A match can then be missed, and the older reading is used.
- Next: tomorrow, count how many of the 13 have odds read within 30 minutes of kickoff.

### 2026-12-29 - A line bet365 has moved is worked out on ours

Status: `VERIFIED` by tests, on one real match and looked at with made-up results. Published as `ac29530` with the owner's yes 2026-12-29 12:03 UTC, and the site checked after the build at 12:05 UTC. First live grading 13:02 UTC, run 52525458860, success: the first four bets at bet365, all on Melbourne Victory - Wellington Phoenix (1-2) and all lost. Every one has last odds, two real (1.909 and 2.1, unchanged) and two worked out (1.517 against our 1.833, 1.570 against 1.727), the same figures as in the dry run. One match says nothing about the models.

Objective: the owner asked how to deal with bet365 moving its line, and said yes to working the last odds out on the line of the bet.

- The bet itself is never touched: it is stored at once with its line and odds, and won or lost on that line.
- `on_our_line` in `ev_model/bet365_model.py`: the count that bet365's last odds point at, without the margin, gives the chance on our line. The spread is the one 218 has learned. Stored as `closing_moved` (line, chance, odds) beside an empty `closing_odds`, so a worked out price is never mixed with a real one. "Slog sista oddset" still counts real last odds only.
- Topplistan uses the chance directly for the worth. This adds to its rules, on the same day and while 0 bets at bet365 had been graded, so no result could steer it.
- Melbourne - Wellington: over 3.5 shots on goal at 1.833 when the line went to 4.5 gives 1.517, over 10.5 shots at 1.727 with 11.5 gives 1.570.
- How exact: Unibet sells several corner lines with both sides, so one line was worked out from the next, 888 pairs in 48 matches. Typical error 1.2 points of chance. A line that moved up made over 0.9 points too good, one that moved down 1.2 points too bad, so it exaggerates a move a little. Shots could not be checked this way, since Unibet sells no under there.
- Shown as "omräknat" in the table and with a sentence on the bet.
- Tests: 1,296 Python (3 new) and 304 frontend (2 new), types, lint and build pass. Six page tests timed out at 5 s when everything ran at once and passed when their half was run again. Looked at 375 and 1280 px.
- Next: with tonight's results, count how many bets at bet365 have last odds and how many of them are worked out.

### 2026-12-29 - Bets at bet365 are graded against its last odds before kickoff

Status: `VERIFIED` by tests and a dry run on the real database. Published as `a59bcbe` with the owner's yes 2026-12-29 11:39 UTC. `UNPROVEN` live: no bet at bet365 has been graded yet.

Objective: the owner said yes to measuring the bets at bet365 against the newest odds before kickoff.

- Before: the grading took one reading only, "late", taken once somewhere 10 to 150 minutes before. For the only match played so far with such bets (Melbourne - Wellington) it was 104 minutes before, although bet365 was read again 79, 34 and 9 minutes before ("track").
- Now `late_odds` in `scripts/forward_v2/settle_count_bets.py` takes the last of the two kinds, read after the bet was placed, before kickoff and at most 150 minutes before. It covers the bets at bet365, Bästa pris, Olika odds, Pinnacle and Väder och tränare. The lock model already read both. Bets at Unibet, the models and the rules of Topplistan are unchanged.
- The last reading decides alone. If its line has moved there is no last price. Written when 0 bets at bet365 had been graded, so no result is changed.
- Seen in the dry run: in that match both shot bets, over 3.5 and over 10.5, have no last price, since bet365 sells one line per team and had moved it to 4.5 and 11.5. Both moved our way. Over all matches read more than once, 9 of 45 lines had moved. So the measure leaves out the bets where the price moved most. `UNPROVEN` how much that matters. Not changed here, since the rules of Topplistan are fixed.
- The three leagues followed for corners only are still read once close to kickoff, so their last odds can be up to 150 minutes old.
- `report_other_books.py` still uses "late" alone, as its test was written.
- Tests: 1,293 Python pass (1 new). No frontend change.
- Next: when tonight's matches are graded, count how many bets at bet365 got last odds and how old those were.

### 2026-12-29 - The pages about the older models are out of the menu

Status: `VERIFIED` by tests and live. Published as `b0dbe3e` with the owner's yes 2026-12-29 11:31 UTC. The menu, the links on Modell and the page with its 20 formulas were seen live without errors.

Objective: the owner asked whether Modell & proof is used, and chose to take the three tabs about older models away.

- Modell & proof, Spel & resultat and Historik are no longer in the menu. The pages, their addresses and their data are unchanged, and they are linked from "Äldre modeller och teknik" at the bottom of Modell. On Modell & proof the menu now marks Modell.
- None of the nine models in Topplistan imports the older ones. The older ones are still scored and graded every day: 0 of 20 formulas above zero, -5.86 percent together on 571,343 rows from 381 matches, V3 -15.2 percent on 755 and V6 corners -12.4 on 140.
- The jobs are left alone. `ev-shadow-settlement.yml` fetches the match results and grades both the older and the new models, so it must not be stopped as a whole.
- Tests: 302 frontend, types, lint and build pass. No Python changed. Looked at 320, 375 and 1280 px, without the local API.

### 2026-12-29 - Topplistan can show only the safer bets

Status: `VERIFIED` by tests and live. Published as `052ab45` with the owner's yes 2026-12-29 10:44 UTC. Both choices seen on the live page at 10:47 without errors.

Objective: the owner wanted to see only the safer bets in the list, and did not understand "0 av 100" beside 17 graded bets.

- `/api/v1/bets/leaderboard?safe=1` and the choice "Bara säkrare". It shows the five models that label their bets: 218, 218 at bet365, Bästa pris, Med startelvor and Väder och tränare. The other four have no such label and are left out.
- Verdict and place are about all bets, so they are not shown for the safer ones. A verdict on a part of the bets would be one more chance for luck, which the limit does not allow for.
- Before any new bet is graded the list now says "kommer efter 100 nya spel", and the text says that older bets show but do not count towards the 100. The rules are unchanged.
- On the real database: 218 has 7 safer bets graded, 4 won, +2.08 units, worth -10.9 percent (+-7.4). The same 7, 4 and +2.08 as Rättade with the same choice. Too few to say that the safer ones are better.
- Tests: 1,292 Python (1 new) and 302 frontend (2 new), types, lint and build pass. Looked at 320 and 1280 px with real bets.

### 2026-12-29 - Topplistan shows the bets already graded

Status: `VERIFIED` by tests and live. Published as `746193e` with the owner's yes 2026-12-29 10:30 UTC, and the 28 graded bets seen on the live page at 10:33.

Objective: the list was empty although bets were graded, and the owner wanted to see them.

- The first version left out every match before 29 December 12:00 UTC, figures included. Now the figures show every graded bet. Verdict and place still count only from the common start, before any of those bets is graded, and the page says so.
- On the real database: Dagens modell 17 graded, +0.42 units, worth -12.6 percent (+-6.0, 14 bets). 218 11 graded, -1.92 units, worth -12.5 percent (+-6.3, 9 bets). Both agree with Rättade when each match and statistic counts once. The other seven have no graded bet.
- The worth rests on few bets and an estimated fee, which is highest and least certain on Unibet's shots. It proves nothing yet.
- Tests: 1,291 Python and 300 frontend, types, lint and build pass. One test of the statistics page took over 5 seconds while everything ran at once, and passed when its half was run again. Looked at 320 and 1280 px with real bets.

### 2026-12-29 - Topplistan: every paper model measured the same way

Status: `VERIFIED` by tests and live. Published as `39c9adc` with the owner's yes 2026-12-29 10:11 UTC, and all nine rows seen on the live page at 10:14 without errors. Which model is best is `UNPROVEN`: no bet it counts is graded.

Objective: the owner has nine paper models in pages of their own and could not compare them.

- The rules are in `ev_model/leaderboard_rules.py`, written before the first match they count (kickoff from 29 December 12:00 UTC). The older bets of 218 and the count model had been seen and are left out. Bets added afterwards never count.
- 218 and the count model bet on the same thing at several times. Only the first bet on each match and statistic counts.
- Measured by what a bet is worth at the last odds with the fee taken out, not by how often it beats them: test 369 showed 218 beating the last odds and still being worth less than it cost. Lås vinsten uses the value its grading already stores.
- The fee is an estimate and locked. In chance: Unibet shots 12, shots on goal 7 (what 218 had learned on 29 December), corners 4.5 (1,613 stored prices), bet365 4 (360 stored prices).
- The verdict is read at 100 and 300 graded bets only, with matches as the unit and a limit of 2.77 standard errors for nine models read twice. Both the worth and the profit must agree. Nothing is stopped automatically, and each model's own rule still stands.
- A place needs 30 bets with known last odds, and is given by the worth less its uncertainty.
- Read by `/api/v1/bets/leaderboard` in 0.65 s on the real database, read only: 140 bets waiting, 34 of them 218 at bet365. Shown as Topplistan under Spel.
- Tests: 1,291 Python (330 + 269 + 316 + 342 + 26 and 8 new) and 300 frontend (3 new), types, lint and build pass. Looked at 320, 375, 768 and 1280 px, with real bets and with made-up figures for every verdict. Two layout faults on phone and tablet were corrected.
- A dry run of the grading at 09:22 UTC reached every model, so the first figures should come during the night.
- Next justified check: the list after the matches on 29 December, above all how many bets at bet365 have last odds. Below half, the worth decides nothing.

### 2026-12-29 - Every bet shows when its match is played, and when the bet was placed

Status: `VERIFIED` by tests and live. Published as `df8c2ce` with the owner's yes 2026-12-29 09:44 UTC.

Objective: the owner saw bets marked "Spelat mån 28 dec." under Bästa pris and took them for matches played but not graded.

- Nothing was left ungraded. All 24 bets under Bästa pris are on matches on 29 and 30 December. The label gave the time the bet was placed.
- A dry run of `settle_count_bets.py` on the real database at 09:22 UTC: no match with a bet waits for grading in any of the models. The grading job has run about every 90 minutes since the day before, all green.
- The head of every match now says Avspark with day, date and time, in every view of bets. The label on the bet says Spelet lagt. Changed: `MatchHead.tsx`, `BetRow.tsx`, `BetsPage.tsx`, `PlusLines.tsx`, `BookComparison.tsx`, `bets.css`.
- 297 frontend tests, types, lint and build pass. After a last change of one style line the build and the 24 tests of the bets pages were run again. Looked at 320, 375 and 1280 px with the live bets. No Python was changed.
- Seen live after publishing. One page load at the moment Vercel changed version (about 09:47 UTC) was blank, since the old page asked for a file that was gone. The next load was right. Not corrected: a reload is enough.
- Seen, not changed: the choice of safer bets does nothing under Bästa pris, so weak bets show there as well.

### 2026-12-28 - Health check of every job and model: five teams never got odds from Unibet

Status: `VERIFIED`. The fault was found, corrected and published as `df9a6b6` with the owner's yes 2026-12-28 15:32 UTC. The rest of the check was read only.

Objective: the owner asked whether all models and automatic readings work and are stable.

- Jobs: 400 runs since 25 December 21:40 UTC, 4 failed, all of them the average job on 26 December between 01:25 and 09:10 UTC. Every one since then succeeded. All 26 job names in the database succeeded every time in the last 48 hours. The alarm says ok.
- All four trained models are from today. No bet waits for grading more than 6 hours after its match. All 26 matches of 26 to 28 December have results and statistics. All 17 matches of the next two days have a number at bet365, 16 have odds there.
- `UNPROVEN`: the starting eleven model has made no decision yet, and bet365, best price, weather and lock have no graded bet.
- FAILED: 7 Championship matches (four on 26 December, three on 29 December) never got odds from Unibet. The job reads Unibet's list in Swedish, where the teams are called Stoke, Preston, QPR and Swansea. Bristol City met one of them every time. The alarm warned on 26 December (issue 4) and closed itself when the matches had left its window, so nobody corrected the cause.
- Corrected in `odds/aliases.py`, with Racing Santander as well, which would have cost Real Racing Club - Athletic Club on 3 January. With the names all 81 matches of the next nine days are found in Unibet's real lists, 8 more than before.
- The alarm now looks 18 hours ahead too, so a match without odds is reported while it can still be saved.
- One failed step in the job for other bookmakers or in the nightly average job stopped the ones after it: a weather service that is down would have stopped Lås vinsten. Each step now runs anyway and the run still ends in red. Tested by running the real command with a step that breaks.
- Tests: 1,283 Python tests (330 + 269 + 316 + 342 + 26), 4 of them new. The page is not touched.
- The odds of the four matches on 26 December cannot be recovered. The first run after publishing (52326934236) gave the three matches on 29 December 35, 34 and 32 prices, and 218 bets on shots on goal in two of them.
- The job for other bookmakers then started by itself with the new order of steps (run 52327215011) and ended in green. Lås vinsten placed 2 bets, its first that are not marked as added afterwards. The alarm says ok.
- Next justified check: the late readings at bet365 and the grading of all models after the matches on 29 December.

### 2026-12-28 - Lås vinsten: one side early, the other when the price has moved, a model of its own

Status: `VERIFIED` by tests and live. Published as `155c8b6` with the owner's yes 2026-12-28 15:16 UTC. Whether it wins is `UNPROVEN`: nothing is graded.

Objective: the owner wants a paper model that only bets this way. 218 and every other model are untouched.

- Tested first on old matches (test 375 in the research log). A lock makes no profit by itself. With the rule below, 15.4 percent of the bets on shots on goal since July could be locked at 4.2 percent safe, corners 4 to 10 percent, shots 1.7. All bets together, by the last price without margin: shots on goal -4.8 percent with locks and -5.3 without, corners -4 to -5 either way. bet365's old prices do not exist and were made up from Unibet's and today's measured cost, so real ones may differ. The owner had decided to build it whatever the answer.
- `ev_model/lock_model.py` holds the rule, written before the first bet. First bet: the earliest stored decision of 218 at Unibet or bet365 with a bet on the line nearest an even chance, shots on goal and corners, odds 1.5 to 4, once per match and statistic. Lock: the first later reading of either bookmaker where the other side gives at least 1 percent safe of all that is staked, on a line where both bets cannot lose. Over 15 percent is taken for a wrong price. Never sold at a loss: without a lock the first bet runs.
- Judged on every bet at 300, beside the same bets without locks. The locked ones alone say nothing, since they are the ones that went well. A figure with less luck stands beside it: the worth by the last odds without margin.
- `place_locks.py` last in the job for other bookmakers, no calls of its own. Grading in `settle_count_bets.py` looks through the last odds before kickoff too, by the same rule. `/api/v1/bets/locks` and the view Lås vinsten. New collections: `lock_tips`, `lock_finds`, `lock_results`. Matches with such a bet, corners as well, now go before others for the late bet365 reading, within the same number of calls.
- Dry run 2026-12-28 on 29 and 30 December, nothing stored: 28 first bets (19 at Unibet, 9 at bet365; 15 on shots on goal, 13 on corners), no lock yet. All 28 were on odds older than 3 hours and would be marked as added afterwards, never counted towards the 300.
- Tests: 1,279 Python tests (328 + 269 + 316 + 340 + 26), 18 of them new. 297 frontend tests, 4 of them new. Types, lint and build pass. The read API starts without numpy, pandas and scipy. Looked at 320, 375 and 1280 px with made-up locks and results.
- FAILED and corrected before the full run: two of the new tests were wrong themselves, the model was not changed.
- After publishing the job for other bookmakers was started by hand (run 52324068982): 28 first bets, the same as in the dry run, all marked as added afterwards, no lock yet, no calls made. API and view seen live.
- Seen live at about 850 px and not corrected: the buttons Ej spelade and Rättade stretch to the height of the list of views beside them. Only looks.
- Next justified test: the first real locks when bet365 is followed on 29 December, then the share locked and the worth by the last odds at 100 graded bets.

### 2026-12-28 - 218 told about the weather and new coaches, a model of its own

Status: `VERIFIED` by tests and a dry run on real matches. Published as `cbd3cd7` with the owner's yes 2026-12-28 14:17 UTC. Whether it wins is `UNPROVEN`: nothing is graded.

Objective: the owner wants the ideas from tests 373 (weather) and 374 (new coach) as a paper model beside the others. 218 and every other model are untouched.

- Neither idea passed its test on old matches. The weather left a trace on shots, the coach was rejected at the size locked beforehand. The page says that the idea is not proven.
- `ev_model/conditions_model.py` holds the rule with its numbers, locked before the first decision. Per 10 km/h more wind and per 2 mm more rain than a normal day there (rain counted to 5 mm): shots -1.3 and +2.5 percent, shots on goal -1.5 and +1.4, corners -1.6 and +3.2. A new coach counts on shots only, match 2 to 20 after the change, learned from the team's own matches and held back (spread 5 percent).
- It uses the odds that Bästa pris (shots, shots on goal) and the bet365 model (corners, counted without a bet) already judged, so the only difference from 218 is the weather and the coach. With nothing known it gives exactly the bet of 218 (tested).
- `train_conditions_model.py` last in the nightly average job, `place_conditions.py` last in the job for other bookmakers, grading in `settle_count_bets.py`, `/api/v1/bets/conditions` and the view Väder och tränare. New collections: `conditions_tips`, `conditions_results`, `match_conditions`. Its bets also get the late bet365 reading.
- One call per match for stadium and coaches (RapidAPI keys already in use), one per run to Open-Meteo, which gets coordinates only.
- Old match details show today's coach, so changes come from a list since April 2026 (73 teams) and from now on from what we have seen ourselves. 64 of the 73 count today and move shots 2.4 percent on average, at most 5.7.
- Dry run 2026-12-28 on 29 December, nothing stored: 28 decisions, 10 bets, 218 had 11 on the same odds. The weather moved shots on goal -1.7 to +3.6 percent and corners -2.3 to +7.7. No coach entered, since no match had odds on shots yet.
- FAILED and corrected: 12 of 16 matches first got no decision, because the shared reader calls a match detail missing until a referee is named. `fetch_venue` in `lineups.py` waits only for the stadium. `fetch_details` for the referees is unchanged.
- Bets on odds older than 30 minutes are marked as added afterwards and never count towards the 300. All decisions for 29 December would be such.
- Tests: 1,261 Python tests (310 + 269 + 316 + 340 + 26), 23 of them new. 293 frontend tests, 5 of them new. Types, lint and build pass. The read API starts without numpy, pandas and scipy. Looked at 320, 375 and 1280 px with partly made-up results.
- After publishing the average job was started by hand (run 52313355025: `conditions_v1:2026-12-28`, 290 teams, and the first `lineup_v1` model, 170 teams), then the job for other bookmakers (run 52314617609): 28 decisions and 10 bets for 29 December, the same as in the dry run, all marked as added afterwards. API and view seen live.
- Next justified test: whose count was nearer, per statistic, at 100 graded matches, and profit at 300 bets.

### 2026-12-28 - 218 at the bookmaker that pays most, a model of its own

Status: `VERIFIED` by tests and read only on real odds. Published as `1d34fd2` with the owner's yes, the API seen live 2026-12-28 11:56 UTC. Whether it wins is `UNPROVEN`: no decision is stored and nothing is graded.

Objective: the owner wants a separate paper model, "Bästa pris", that takes the best odds of Unibet and bet365. 218 is not touched.

- `ev_model/best_price_model.py` holds the rule, written before the first decision. One chance for both bookmakers: the average of the count 218 lands on at each one's odds, with the same goal odds. Then the highest odds on the same line and side. At most one bet per match and statistic, shots and shots on goal, odds 1.5 to 4, worth more than it costs. No number was tuned. Decided the day before, with both read at most 30 minutes apart.
- Judged on profit at 300 bets. Beside it, on the bets both bookmakers sell: what the same bets gave at the other one's odds. That difference is what the best price is worth.
- `place_best_price` in `collect_other_books.py` stores in `best_price_tips`, `settle_count_bets.py` grades into `best_price_results` against the last odds of the bookmaker the bet was made at. No extra calls. `/api/v1/bets/best-price` and the view Bästa pris on the bets page. The view that was called Bästa oddset is now called Jämför odds, so that the two are not mixed up.
- Read only on the 21 matches with a stored reading of bet365, with only what was known at the time: 20 decisions, 16 bets, 13 at bet365 and 3 at Unibet (first written as 17 and 14, a miscount). Both sold 8 of the 16, and there the best odds were 14 percent above the other one's on average. That is more than on all lines (4 to 11 percent), since the rule seeks out the largest gaps. A large gap may also mean that the higher odds are right and we are wrong, which only results can tell. Nothing was stored.
- FAILED and corrected: a bet on the whole match at Unibet never got a last price when graded, since the captures say "total" and the bets "all" (`closing_odds`). 9 graded bets of 218 lack it for that reason. They are left as they are, only coming ones get it.
- Tests: 1,237 Python tests (250 + 282 + 334 + 272 + 99), 11 of them new. 287 frontend tests, 4 of them new. Types, lint and build pass. The read API starts without numpy and pandas. Looked at 320, 375, 560 and 1280 px with made-up bets. At 320 px the eight view names did not fit, now two beside each other.
- By the owner's order after publishing, the unchanged rule was run once on every match with a stored reading of bet365 from the day before (21), with the odds, goal odds and model of that moment. 20 decisions and 16 bets were stored 2026-12-28 11:59 UTC, all with `placed_late: true`, the reading's `observed_at` and the true `created_at`. 5 of the bets were on matches already played, 11 on 29 December.
- The 5 played were graded at once: 1 won, -3.09 units. On the 2 that both bookmakers sold: -0.09 at the best odds, -0.22 at the other one's. Five bets say nothing either way. No rule was changed after seeing this.
- Then the owner changed their mind: everything already graded was taken out, 8 decisions with 5 bets and their results. A copy was saved first, and the result above stays here so that the loss is not forgotten. Left: 12 decisions and 11 bets on 29 December, none graded.
- Bets placed late never count towards the 300. The page shows them in its figures, marks each one as added afterwards and leaves them out of the count to 300. Tested (1,238 Python and 288 frontend tests, types, lint, build) and published as `25feff2`.
- Next justified test: the first stored decision, then the last odds at 100 graded bets and profit at 300.

### 2026-12-28 - bet365 is read every time Unibet is, to see who follows whom

Status: `PARTIAL`. Published as `23444b1`. The job ran live, but no such reading is stored yet, since no match had Unibet read close to kickoff. That bet365 is slow is `UNPROVEN`.

Objective: the owner wants bet365's odds read more often. Until now each match was read at most twice, a day before and 10 to 150 minutes before, so nothing could be said about how those odds move.

- `odds/bet365_track.py`: bet365 is read right after each reading of Unibet from eight hours before kickoff: about five hours before (in the job that follows the odds job), and by the closing watch when the line-ups are known, 35 and 10 minutes before. At most 25 matches a day in a fixed order, so that a match is followed all the way. Only while more than 60 calls are left. Stored with the moment `track`, which no model, bet, grading or page reads.
- `odds/price_lag.py`, written before the first reading: when Unibet has moved, how much of the move does bet365 make afterwards? The test is read at 100, 200 and 400 matches. Shown under `price_lag` in `report_other_books.py`. A yes would not be a profit, only a reason to build a model with a test of its own.
- My first version of the measure would have called bet365 slow from rough odds alone. It was changed before any data. On made-up matches with a known answer it finds 0.6 when bet365 makes 60 percent of the move later, and nothing when only the odds are rough.
- Calls: nine accounts give 198 a day. Simulated with real matches 10 to 20 December and 60 calls a day for the corner leagues: 131 of 131 matches still get both ordinary readings, 4.5 readings per match instead of 2.0, 74 matches with at least three followed readings, at most 191 calls a day. 25 calls were refused by an account's limit and went on to the next account, against 8 without this.
- FAILED and corrected: whole-match lines from Unibet's ordinary captures were never set beside bet365 or Pinnacle, since the captures call them "total" and the rest "all". The late comparison had 0 whole-match lines, now 6 on shots on goal, 6 on corners and 4 on shots. The disagreement and Pinnacle models get those lines from their next decision. No stored decision is changed.
- Tests: 1,226 Python tests pass. Read-only on the real database, set back to 26 December 13:52 UTC, 12 matches would have been read, found in 0.5 seconds. The frontend is unchanged.
- FAILED live, found when this was published: the job that reads the other bookmakers had not run since 08:17 UTC. GitHub lets no workflow follow a run that github-actions[bot] started, and the schedule guard had started the odds job at 09:20 and 10:20. Started by hand at 11:19 UTC (run 52283996855, succeeded).
- VERIFIED live 2026-12-28 12:51 UTC: run 52298602645, started by github-actions[bot], ran `read-other-bookmakers` itself and succeeded. Nothing was due then (0 calls, 0 readings), so a run that both starts this way and reads odds has not been seen yet.
- Correction, published as `cc8241c`. The next odds run was started by hand and the ordinary way worked (runs 52287233036 and 52287868566). The way for runs started by the bot is not yet seen live: `v2-odds-scheduler.yml` runs `collect-other-books.yml` as a job of its own when the bot started it. No new permission. A first version that needed `actions: write` broke three contract tests and was thrown away. 77 tests of the workflows, the job and the guard pass.
- Next justified test: an odds run started by the guard that reads the other bookmakers, the first stored `track` readings on 29 December, then the measure at 100 matches with a move.

### 2026-12-28 - The line-up model plays on paper as a model of its own

Status: `PARTIAL`. Published as `ed8e937`, page and API seen live. No stored model and no bet of its own yet. The idea itself is `REJECTED` on old matches (test 371) and `UNPROVEN` forward.

Objective: the owner wants the model from test 371 to place paper bets beside the others, to see whether it changes as more line-ups are stored. 218 is not touched.

- `ev_model/lineup_model.py` holds the rule, written before the first decision: the forecast of 218, multiplied by what the starting players change for the team's own shots and the shots it concedes. Then the rule of 218: over on shots and shots on goal, odds 1.5 to 4, one bet per match and statistic. Judged at 300 graded bets, against 218 on exactly the same odds.
- `lineup_training.py` and `train_lineup_model.py` learn the players every night after 218, from the forecasts it leaves on disk (about 15 seconds). Stored in `count_models` as `lineup_v1:<date>`. Teams with fewer than four stored line-ups in 180 days get no bet.
- Owner's rule, added before the first decision: no bet until everything is known. Both elevens confirmed, earlier line-ups of both teams, the forecast of 218 and the goal odds. A match that lacks any of it is left out of the comparison with 218 too.
- `place_lineup_bets.py` runs in the closing watch when the first odds after a confirmed line-up are stored. No new requests. It is tried again on every tick for 15 minutes, and a failure can neither stop the watch nor touch the other models.
- Own collections `lineup_tips` and `lineup_results`, graded by `settle_count_bets.py`. Own view "Med startelvor" on the bets page, which says that the idea failed on old matches. It is not in `MODELS`, so no figure of the two old models changes.
- Training dry run on the tables of 26 December: 1,387 matches with line-ups and forecast, 3,697 players, 170 teams. Largest number for one player 4.6 percent.
- FAILED and corrected before anything was stored: the first run lowered shots by 10 to 15 percent for both teams in nearly every Premier League match. My first explanation, a month with few shots, was wrong and its change was removed. The cause was 13 matches that had not been played when those tables were built and stood with zero shots. Matches without a result are now left out. The nightly job reads its tables the same night, so it would not have met this. After the correction the mean change is +0.4 percent (shots on goal) and +0.2 percent (shots).
- Replay of the 22 matches with odds after the line-up: 31 decisions in 21 matches (one had no forecast of 218), 9 bets with line-ups and 7 without. All 22 odds were read after the line-up was seen. The players had been learned partly from the same matches, so the result of the replay (-3.95 against -1.95 units) says nothing and is not stored.
- Limits: about an hour before kickoff, only Unibet. Total shots are only sold in Premier League of the leagues with line-ups so far.
- Tests: 1,218 Python tests, 283 frontend tests, types, lint and build pass. The read API still starts without numpy and pandas. The page was looked at with the replayed bets, on a computer and at phone width. A dry run of the placing script against the real database found no fresh line-up and stored nothing.
- Live 2026-12-28 11:06 UTC: `/api/v1/bets/lineups` answers and the page has the view. Training rehearsal in GitHub Actions (run 52281414302, stores nothing) succeeded in under 6 minutes: 1,407 matches, 3,697 players, 170 teams.
- Next justified test: the first nightly `lineup_v1` model and the first stored decision.

### 2026-12-28 - The bets at bet365 are labelled safer or weak too

Status: `VERIFIED` in production for the label on the page, `UNPROVEN` for what it is worth.

Objective: the same label at bet365 as at Unibet, ordered by the owner. No decision, odds or stake is changed.

- `average_model.safe_ev` now handles under as well as over. `bet365_model.decide` stores `safe_ev` with every new bet. The bets placed before get it in the read API from their own chance; nothing in the database is rewritten.
- On the 24 bets there are, that derived number lies at most 0.0002 from the exact one with the model's own spread, and none changes label. 19 safer (12 over, 7 under) and 5 weak (4 over, 1 under). None is graded, so the label was set before any result.
- `/api/v1/bets/bet365` takes `safe=1`, and "Bara säkrare" on the page now covers both bookmakers.
- The table of safer and weak results on the model page is still Unibet only.
- Tests: Python 1,207 passed, frontend 280 passed, types, lint and build clean, page looked at in 1280 and 374.
- Unproven: that the label means anything at bet365. Next: read it with the first graded bets.
- Published with the owner's go-ahead: `ca095f2` on `main`, Vercel success at 09:32 UTC, pages and bet routes 200, all 24 bets labelled live and 19 shown as safer.

### 2026-12-28 - Every bet can be counted once, and the safer ones shown alone

Status: `VERIFIED` in production.

Objective: the owner saw the same bet three times on the bets page and asked for a choice between all of them and one per row, and for the safer bets of 218 alone.

- Cause: a bet is placed at every time odds are fetched, by design, to compare the times. The totals added them all, so wins and losses looked larger than they were.
- API: `/api/v1/bets` takes `once=1` (the first bet on each model, match and statistic) and `safe=1` (only bets labelled safer). Without them the answer is as before.
  `safe` is applied first, so with both the first bet that was labelled safer is kept. Placed and graded bets are not changed.
- Page: "Ett spel per rad" is the default, "Alla spel" shows every time. "Bara säkrare" is there for model 218. The choice between one and all is hidden when one time has been picked.
- Graded bets read through the new code from the production database: 218 28 bets -4.66 units, once 11 bets -1.92; safer only 17 bets +3.64, once 7 bets +2.08. The other model 42 bets +5.19, once 17 bets +0.42.
  Far too few bets to conclude anything, also about the label.
- Insight: the bets at bet365 have no label (0 of 24). "Bara säkrare" therefore shows Unibet only, and says so.
- Tests: Python 1,206 passed, frontend 280 passed, types, lint and build clean, page looked at in 1280 and 374. In a first run with everything at once 7 page tests hit the 5 second limit; all passed when run with fewer at a time.
- Also checked: Adelaide United - Central Coast Mariners 27 December. Our 3-0 is right for the men. The women of the same clubs played the same day and it ended 2-1.
- Published with the owner's go-ahead: `da560c7` on `main`, Vercel success at 09:16 UTC, pages and bet routes 200, and the four combinations give the same numbers live as above.

### 2026-12-28 - The three corner leagues are live

Status: `VERIFIED` that they are collected in production, `PARTIAL` for Pinnacle and grading there.

- `73fc69f` on `main` with the owner's go-ahead. Vercel success at 07:44 UTC, pages and the three bet routes answer 200, the new groups are in the API and in the page.
- First run on the new code (07:41 UTC) succeeded in 54 seconds: 30 matches stored, bet365 read 4 Portuguese matches with 5 calls, Unibet the same 4, 4 decisions and no bet.
  No document of these leagues in `fixtures_canonical`, `market_snapshots`, `count_tips` or `other_book_tips`.
- Pinnacle gave nothing for them in that run, as expected: the match list did not exist when the call was made. The next run is the first that can.
- The night before it: the two models that compare bookmakers have run by themselves. `disagreement_tips` 9 decisions with 5 bets, one of them placed late by order; `pinnacle_tips` 8 rows, no bet.
  6 matches graded in the comparison of Unibet and bet365.
- Second run (08:18 UTC) succeeded. Ordinary leagues: 18 decisions and 5 bets where the bookmakers disagree, 21 decisions and the first 4 bets with Pinnacle as the judge.
  In 3 matches the two models took opposite sides of the same line. bet365 used three accounts in that run, 12 calls for the ordinary leagues and 4 for the new ones.
  No bet365 corners in the one match asked for in League One and the one in League Two, about 35 hours before kickoff. Pinnacle was not asked: under 110 minutes since the last call.
- Unproven: a graded bet in these leagues, and bet365 corners in League One and Two.

### 2026-12-28 - League One, League Two and Primeira Liga, for corners only

Objective: more graded bets for the two models that only compare bookmakers, without touching 218. Ordered by the owner.

Status: `VERIFIED` by tests and by passes on real sources with a database in memory. `UNPROVEN` in production: not published.

- Which leagues: Unibet and Pinnacle must both price corners and SofaScore must count them. League One (Pinnacle 12 of 12 matches with corners), League Two (12 of 12) and
  Primeira Liga (5 of 8) passed. Scotland and Saudi Arabia did not: Pinnacle had no corners there. Nothing was added for them.
- Changed: `support/corner_leagues.py` (the list, and `Aside`, which shows the new collections under the ordinary names), `odds/corner_leagues.py` (matches, odds, counts),
  `collect_other_books.py` (`corners_aside`, after everything else), `settle_count_bets.py`, `count_bet_rules.closing_odds` (window as an argument, default unchanged),
  `other_books._goals` (more leagues in the same Pinnacle call), the read API and the page (two more groups, no link to a match page that does not exist).
- Four new collections: `corner_matches`, `corner_prices`, `corner_snapshots`, `corner_counts`. Fixtures, training, 218, alarms and the match pages read the ordinary ones and
  never see these leagues. The rules of both models are unchanged. The bets go into the same collections as before, with `league_key`.
- Calls: none extra to Pinnacle. bet365 at most 60 a day, and never the last 30 of the day. SofaScore: one list per country and day every eighth hour, corners only for matches with a bet,
  six matches a run.
- Closing odds: Unibet and bet365 both 10 to 150 minutes before kickoff here (5 to 30 for Unibet in the ordinary leagues), so do not compare the two groups on this without care.
- Tested: Python 1,205 passed (250+282+333+272+45+23), frontend 278 passed (72+96+110), types, lint and build clean, the API imports no numpy or pandas. Page looked at in 1280 and 374.
- Read-only on real sources, window stretched to 60 hours: 29 of 29 matches found at both Pinnacle and Unibet, 3 bets of 2.1 to 4.8 percent on Pinnacle odds that were stored earlier.
  bet365 had corners in 5 of 5 Portuguese matches and in none of the matches asked for in League One and Two, about 43 hours before kickoff.
  With the real window of 36 hours: 3 Portuguese matches, 9 decisions, no bet. Six finished matches, two per league, got score and corners.
- Found on the way: names differ more here ("Sporting Braga", "S.C. Braga"), so pairing asks for league, kickoff, and a word of its own. The page for a single match gave nothing from any
  provider after 15 calls, so scores come from the day's list. Two equal lists got the same key and one was lost; the key now holds the question.
- 18 answers from bet365 made by these trials are stored in `raw_other_books` as kind "look", so that the quota is right.
- Next: after publishing, read back `corner_leagues` in the metrics of `collect_other_books`, and see whether bet365 opens corners in League One and Two within 36 hours.

### 2026-12-28 - Pinnacle as the judge of corner odds, a model of its own

**Status.** `VERIFIED` by tests and read only against real odds. Published on 28 December with the owner's yes. Whether it wins is `UNPROVEN`: no decision is stored and nothing is graded.

- What each source has: Unibet over on shots and both sides on corners, bet365 both sides on shots and corners, Pinnacle corners and goals but no shots, Betfair result and goals only.
  So Pinnacle can judge corners, and Betfair can judge none of what we bet on. Pinnacle's margin on stored corner odds is 6.0 %.
- `ev_model/pinnacle_model.py` holds the rule, written before the first decision, no result looked at: a paper bet when Unibet or bet365 pays at least 2 % more than the corner bet is worth at Pinnacle's
  odds without its margin. Odds 1.5 to 4, same line, 36 hours to 1 hour before kickoff, both read at most 60 minutes apart. The first bet stands, at most one per match and bookmaker.
- Changed before the start because of coverage, not results: on stored odds only 9 matches could be compared and gave 1 bet. Of 26 matches with Pinnacle corners in the window, 14 had Unibet read
  more than 30 minutes apart and 8 not at all. So `collect_other_books.py` now reads Unibet beside Pinnacle for matches 18 to 36 hours away that Unibet has not been compared on. No extra calls to paid sources.
- Tried read only on real odds: Unibet asked for 16 matches, corners for 13, 13 decisions, 4 bets (2.5 to 4.9 %). In that trial Pinnacle's odds could be up to 3 hours old, so the count is only a hint. Nothing was stored.
- Stored in `pinnacle_tips`, graded into `pinnacle_results` against the last odds of the bookmaker the bet was made at. `/api/v1/bets/pinnacle`, and Pinnacle som domare under Oense bolag.
  The disagreement model is unchanged.
- Tests: Python 1,189 passed (250 + 282 + 333 + 272 + 45 + 7), 7 of them new. Frontend 277 passed, 1 new. Types, lint and build clean. Looked at 320, 374 and 1280 px with made-up bets.
- Next justified test: against the last odds at 100 graded bets, profit at 300.

### 2026-12-28 - Disagreeing bookmakers as a model of its own

**Status.** `VERIFIED` by tests and read only on stored odds. Published on 28 December with the owner's yes. Whether it wins is `UNPROVEN`: no decision is stored and nothing is graded.

- `ev_model/disagreement_model.py` holds the rule, written before the first decision. The odds of two coming matches had been looked at, no result had.
  A paper bet is made when Unibet or bet365 pays at least 2 % more than the bet is worth at the other one's odds without its fee. Odds 1.5 to 4, half lines, at most one per match and statistic,
  the day before, both read at most 30 minutes apart. No forecast of ours decides anything.
- Unibet sells no under on shots, so its fee is unknown there: on shots the model can only bet at Unibet. On corners it bets at both.
- Stored beside each bet, never deciding it: whether 218 and, on corners, Pinnacle agree.
- `collect_other_books.py` stores decisions in `disagreement_tips`, also those without a bet. `settle_count_bets.py` grades them into `disagreement_results` against the last odds of the bookmaker
  the bet was made at. No extra calls. `/api/v1/bets/disagreement` and the view Oense bolag on the bets page show them apart from 218.
- Read only on the 6 matches with odds from the day before: 14 of 14 pairs read within 30 minutes, 3 bets (4.0, 14.4 and 6.9 %). They are not counted or backfilled.
- By the owner's order after publishing, the unchanged rule was run once on the two matches not yet started whose odds were read on 27 December: 3 decisions, 1 bet
  (bet365, under 5.5 home corners at 1.909). They carry `placed_late: true`, the odds and `observed_at` of the reading and the true `created_at`. These odds had been seen before the rule was written,
  so leave them out when the model is judged at 300 bets.
- Tests: Python 1,182 passed (250 + 282 + 333 + 272 + 45), 10 of them new. Frontend 276 passed, 3 of them new. Types, lint and build clean. Looked at 320, 374 and 1280 px with made-up bets.
- Next justified test: read the model at 300 graded bets, first against the last odds, then profit and the groups with and without a vote.

### 2026-12-28 - Every match read at bet365, the day before and close to kickoff

**Status.** `VERIFIED` by tests and a simulated week. Published on 28 December with the owner's yes. `UNPROVEN` live: no run had been made with all accounts when it was published.

- Measured first: of 25 matches on 26 and 27 December, 6 have a reading at bet365 and none a decision. Every match bet365 had listed was paired with ours, so names are not the fault.
- Causes: the job read bet365 through one account, the calls ran out, and the rules were written for 24 calls a day.
- Changed in `odds/other_books.py`: close to kickoff every match is read, not only those with a bet or an earlier reading. A match without shots or number 18 hours before may be read until
  150 minutes before kickoff. bet365's list is asked for again after 8 hours, not 23.
- The rule for which matches get a decision is wider than what was written on 26 December. Noted in `collect_other_books.py`. No result of a decision had been looked at.
- `report_other_books.py` counts matches read per league. The data alarm reports a match from 29 December without any reading, and a job that has not succeeded for 6 hours.
- Simulated week, 81 real fixtures, the real times between runs and 9 accounts: 81 read the day before, 76 close to kickoff, at most 39 calls a day, none refused. With 1 account: 79 and 44.
  The simulation assumes that bet365 sells shots on every match. The 5 missed fall where GitHub starts no run for more than 140 minutes.
- Tests: Python 1,172 passed (250 + 282 + 333 + 272 + 9 + 26), 4 of them new. Frontend untouched.
- Next justified test: after publishing, read `bet365_coverage` in the job's report for 29 and 30 December (24 matches).

### 2026-12-28 - Unibet and bet365 compared line by line, and a table of who is best at what

**Status.** `VERIFIED` locally on real data, read only. Published on 28 December with the owner's yes. Who is best at what is `UNPROVEN`: 6 matches of the 300 needed.

- `odds/book_comparison.py`: the same line, both read at most 90 minutes apart, a match counted once with the day before first. The rules were written before the table was looked at.
  The day before, Unibet is read in the same run as bet365, so those pairs are 0 minutes apart. The late ones were 16 to 79 minutes apart.
- `settle_count_bets.py` stores each match with its result in the new collection `book_comparisons`, one document per match, once. `/api/v1/bets/compare` gives the matches to come and the table.
- Bets page: the new view Bästa oddset marks the highest odds on every line. No bet is decided by it, and no model has changed.
- First picture, 6 matches, not evidence of value: over on shots bet365 highest on 12 of 13 lines, odds 12.4 % higher on average (5 matches); over on target 9 of 16, +1.1 %;
  over on corners 10 of 16, +2.1 %; under on corners 8 of 16, -0.7 %. Whose count was nearest the result: 3 to 4 matches each, about even.
  An earlier look the same night allowed three hours apart and gave +5.6 % on target and +3.6 % on corners. Most of that is gone with the stricter rule.
- Unibet sells no under on shots or shots on target, so its count there rests on an estimated fee.
- In bet365's stored answers (11, no extra calls): tackles and offsides for teams and match, over and under, in 7 of 11. No goal kicks or throw-ins. Players' shots in all 11.
- Tests: Python 1,168 passed (259 + 281 + 333 + 269 + 26), frontend 273 passed, types, lint and build clean. 6 and 3 of them are new. Looked at 320, 374 and 1280 px.
- Next justified test: read the table at 300 matches. Before that, whether tackles and offsides can be forecast at all on past matches.

### 2026-12-28 - The bets at bet365 beside those at Unibet, and three more accounts

**Status.** `VERIFIED` locally on real data. Published on 28 December with the owner's yes. No bet at bet365 has been graded yet, so that path is proven by tests only (`UNPROVEN` live).

- Accounts: three that got 403 the night before now answer, one call each: 9 of 15, 216 calls a day. No change in the code was needed. Checked with the local keys;
  that the job on GitHub has the same keys is seen when its first run with several accounts is read back.
- `/api/v1/bets/bet365` (`read_api/bet365_bets.py`): bets, result, over and under apart. The answer for Unibet and its figures are unchanged.
- `settle_count_bets.py` also grades the bets at bet365, once, into the new collection `bet365_results`. The last odds are the late reading's on the same line, otherwise none.
- Bets page: a choice of Båda, Unibet or bet365. Båda shows each match with one column per bookmaker, green for Unibet and yellow for bet365, and under Rättade both results beside each other.
  The match page has the same columns when there is a bet at bet365. The start page still shows Unibet only. If bet365 cannot be read, Unibet is shown anyway.
- Unibet's figures count a match once per time it was played, bet365's once per match. The page says so.
- Looked at 320, 374 and 1280 px, nothing wider than the screen. Graded bets at bet365 were looked at with invented ones on a local server, nothing stored.
- Tests: Python 1,162 passed (253 + 281 + 333 + 269 + 26), frontend 270 passed, types, lint and build clean. 3 and 5 of them are new.
- Next justified test: compare the page after Melbourne Victory - Wellington on 29 December with the stored statistics.

### 2026-12-28 - bet365 read through every account that has BetsAPI

**Status.** Published first: `aa4f09c`, Vercel success, the first run (27 December 23:20 UTC) `VERIFIED`: 3 decisions in `bet365_tips` for one match, 2 of them bets.
The use of several accounts is `VERIFIED` locally and published after that with the owner's yes. Its first run is not read back yet.

- One call per key, 27 December 23:19 UTC: 6 of the 15 accounts answered, 9 got 403. So 144 calls a day instead of 24, 132 when two are left on each.
- `odds/other_books.py`: `Accounts` asks the next account when one is used up, has made nine calls in the hour or is refused. Each keeps its own limits. A refused account
  rests a day. An error of the provider stops the run and does not move on. The database gets a short hash of the key, never the key. Only bet365; the other sources are as before.
- The owner decided this after hearing that providers may forbid it. The terms of RapidAPI and BetsAPI could not be read (empty page, 403), so what they say is unknown.
- The simulation in the entry below with six accounts: 579 of 582 matches read the day before, 570 also late, the 300th match with both on day 31.
- Real check, nothing stored: a refused key was passed over and the next one answered. No match was due, so no odds were read.
- Tests: Python 1,159 passed (250 + 281 + 333 + 269 + 26), 3 of them new.
- Next justified test: see two accounts in `raw_other_books` after a weekend and a late reading for a match without a bet.

### 2026-12-28 - Paper bets at bet365, over and under, and its last price also for matches without a bet

**Objective.** The owner's main target is bet365; Unibet came first because its odds are open. Same forecast for both, a price step of its own for bet365.

**Status.** `VERIFIED` locally on stored odds, nothing written, no outside call made. Published on 28 December with the owner's yes. That 218 beats bet365 is `UNPROVEN`: no decision
is stored yet and no result was looked at.

- `ev_model/bet365_model.py`: the rule, written before the first decision. bet365's margin is read from both sides, 218's weight on the gap is borrowed from Unibet, no level
  correction, over and under, at most one bet per match and statistic, odds 1.5 to 4. Corners are stored without a bet. Goals from Pinnacle and Betfair, otherwise no decision.
- `collect_other_books.py` stores the decisions in the new collection `bet365_tips`, once per match. Unibet's odds are not needed, so A-League shots are covered too.
- `odds/other_books.py`: the late reading was made only for a bet on shots on target. Now matches with a bet on either shot statistic go first, then every match with a reading
  from the day before. A match without a bet leaves calls for bets later the same twelve hours. 218 and the variant are unchanged.
- `report_other_books.py`: the part `bet365`, with the test in its heading. Counts against bet365's own at 300, 600 and 1,000 matches, z 2.3; price moves from 100; money from 300 bets.
- Simulated on 582 real kickoffs in 60 days with invented answers, the measured limits and the odds job's finish times repeated by week, 60 % of matches with a bet:

| Code, calls kept for late | Read the day before | Both readings | With a bet, late too | Without a bet, late too |
|---|---|---|---|---|
| Published, 6 | 380 | 179 | 179 of 238 | 0 of 142 |
| This, 6 (kept) | 371 | 247 | 180 of 233 | 67 of 138 |
| This, 9 | 308 | 265 | 179 of 194 | 86 of 114 |
| This, 11 | 274 | 257 | 162 of 172 | 95 of 102 |

  Six is kept: the main test needs the first reading only. 300 matches take about 49 days at that pace, not 40. The free calls, 24 a day, are the limit at weekends.
- The rule on the six matches with a stored early reading: 18 decisions, 10 bets on 12 shot decisions, 6 over and 4 under. Not stored, since some have been played.
- Tests: Python 1,156 passed (250 + 281 + 333 + 266 + 26), 4 of them new. The frontend is not touched.
- Not checked: that BetsAPI's odds are the ones shown on Swedish bet365. One line per market in every answer so far.
- Next justified test: publish with the owner's yes, then read back the first run: decisions in `bet365_tips` and a late reading for a match without a bet.

### 2026-12-27 - Published: the corner bets on the match page

Status: `VERIFIED` live. Published with the owner's yes, which is used up.

- `git push origin HEAD:main`, `78c5ff7..a0a55e0`, one commit. Nobody else had pushed in between. Vercel: success. No fetching, writing or rebuild was run.
- Live, Ipswich Town - Chelsea at 374 px: all six choices under Hörnspel and all eight under Målspel show rows, the first row of each equal to the local run. Nothing wider than the screen at 374 and 846 px.
  "Stämmer det?" has 71 claims with the one about the corner handicap.
- Next justified test: `test_corner_bets.py` unchanged after 300 more matches with odds, with the page's one setting (0.02, 15) judged on those alone.

### 2026-12-27 - Corner bets on the match page: what each ought to pay

Status: `VERIFIED` locally on real odds, reading only. Not committed, not published. No kind of corner bet gave a profit.

- `read_api/corner_bets.py`: `cornerBets` in the prices answer, only before kickoff and only with a line on the total and on each team. `domain/corner-bets.ts` works out the chances;
  `CornerBetsPanel.tsx` shows total, each team, most corners, handicap and each half under Odds on matches not started. The table is now shared with the goal bets (`FairOddsTable.tsx`).
- The test chose its spreads on each half of the matches, (0.04, 15) and (0.02, 15). The page needs one: the same list and the same measure on all 611 matches gives (0.02, 15). So the exact setting
  on the page was not itself judged on matches it had not seen. The kinds were judged in the test above.
- Ten chances in the page's code equal the script's code to four decimals. Claim 71 "Hörnhandikapp är ett bra hörnspel" (78 back of 100).
- Real database: 22 of 40 matches on the page of matches had corner bets, the same number as goal bets; every chance between 0 and 1.
- Tests: Python 1,152 passed (345+429+378), frontend 265 passed, types, lint and build clean. Looked at 320, 374 and 1135 px, nothing wider than the screen. No fetching, writing or rebuild is needed.
- Next: publish with the owner's yes, then check one coming match live.

### 2026-12-27 - What the corner bets ought to pay, from Unibet's own most even corner lines

Status: all seven kinds `VERIFIED` offline as chances. Nothing is built or published. Read only, nothing written. No kind gave a profit.

- `scripts/offline_v2/test_corner_bets.py`, rules written before the only run, limits of test_goal_bets.py. SHA-256 `d44542cf05cc...` was the same before and after. Before the run only labels,
  parsing and speed were checked on 60 stored readings; no result was read. The run took 71 seconds.
- 0.470 of the corners fall before the break, from 519 matches before 2026-07-29. Judged on 611 later matches.
- Worst fifth in points (limit 5) / log score against Unibet's own odds, z (limit -2) / back of 100: total 0.7 / 0.40 / 90.1, one team 0.5 / 0.70 / 89.1, most corners 2.5 / -0.17 / 85.2,
  handicap with three outcomes 1.0 / 5.87 / 77.8, total in a half 1.0 / -0.70 / 90.5, one team in a half 1.4 / -0.53 / 89.5, most in a half (578 matches) 1.7 / 0.30 / 82.0. All `PASSED`.
- By the model Unibet keeps 21.9 of 100 on the handicap, 17.6 on most corners and 10 on over/under. The z of 5.87 is against odds with the fee taken off evenly. It is not an edge: 77.8 came back.
  A fee that is spread unevenly over the three outcomes could explain it; that was not tested.
- Weaknesses: the spread of the share came out as 15 in both parts, the lowest value on the list, so a lower one may fit better. The list was not widened after the run.
  Over/under has both sides in the fifths, so its middle fifth is 50/50 by construction.
- Next: show these chances under Odds on matches not started, as for the bets on each half.

### 2026-12-27 - Published: the bets on each half, the first quarter of an hour, and two more claims

Status: `VERIFIED` live. Published with the owner's yes, which is used up.

- `git push origin 78c5ff7:main`, `a377b86..78c5ff7`, three commits. Nobody else had pushed in between. Vercel: success. No fetching, writing or rebuild was run.
- Before the push, on that commit: Python 1,151 passed (281+332+262+250 in `tests/v2`, 26 outside it), frontend 260 passed, types, lint and build clean.
- Live, reading only: the prices answer had `halves` for 22 of 40 matches on the page of matches, one opened (Norwich City - Charlton Athletic) and all three new choices show rows.
  "Första kvarten" is a column in the list of shooters over all leagues. "Stämmer det?" has 70 claims with both new ones. Checked at desktop width only; phone widths were looked at before publishing.
- The computer's Python has no pytest. The suite was run with Python 3.13 in a temporary environment (uv, the versions in `pyproject.toml`, pytest and PyYAML).
- Next: `scripts/offline_v2/test_corner_bets.py` (corners per half) is written but neither committed nor recorded as run; its status is `NOT STARTED`.

### 2026-12-27 - What the bets on each half ought to pay, from the same two odds as the other goal bets

Status: nine of ten kinds `VERIFIED` offline, the score at the break `REJECTED`; built locally, not published. Read only, nothing written. No group gave a profit.

- Found by listing what Unibet offers: 167 of 167 matches had the bets on halves, and the site had no number for any of them.
- `scripts/offline_v2/test_half_goal_bets.py`, rules written before the only run, the limits of test_goal_bets.py. The goal rates from 1X2 and total goals are split in
  two by one number, 0.435 of the goals before the break, from 519 matches before 2026-07-29. Judged on 645 later matches.
- Worst fifth in points (limit 5) / log score against Unibet's own odds, z (limit -2) / back of 100: goals in a half 0.5 / 1.56 / 89.4, one team's goals in a half
  0.6 / 1.66 / 88.2, break and full time 0.9 / 1.59 / 68.0, goal in both halves 1.2 / -0.04 / 90.7, both score in a half 1.6 / 0.76 / 88.4, result at the break
  2.6 / 1.79 / 87.1, result of the second half 3.7 / 0.56 / 89.1, first goal 4.8 / -0.11 / 87.8 and win at least one half 4.8 / 2.09 / 87.2 (both barely).
  `FAILED`: score at the break 1.5 / -2.88 / 61.0, so it is not shown.
- `read_api/goal_bets.py`: `halves` in the prices answer; `domain/goal-bets.ts`: `fitRates`, `halfGrid`, `halfRows` (seven chances equal to the script to three
  decimals); three new choices under Målspel on matches not started; claim 70 "Paus/fulltid är ett bra sätt att få högre odds" (68 back of 100).
- Checked on the real database, reading only: 22 of 30 coming matches had goal bets and all 14 fields of `halves` in each. No fetching, writing or rebuild is needed.
- Tests: Python 1,151 passed (392+206+258+295), frontend 260 passed, types, lint and build clean. Looked at 320, 374, 785 and 1135 px, nothing wider than the screen.
- Next justified test: the two that barely passed, unchanged, after 300 more matches with odds.

### 2026-12-27 - A player's shot on target in the first quarter of an hour holds as a chance, before the break does not

Status: first 15 minutes `VERIFIED` offline; before the break `FAILED`; built locally, not published. Read only, nothing written. Not a profit.

- `scripts/offline_v2/test_player_early.py`, rules written before the only run. One share for all players on top of the chance the site already shows, fitted on 2,192
  players before 2026-09-15, judged on 10,524 in 704 matches. Limits: every fifth within 3 points, z >= 3.
- First 15 minutes: share 0.154, said/was 2.7/2.9 3.6/3.2 4.7/4.6 6.2/6.2 10.1/11.7, z 7.0: `PASSED`. Before the break: share 0.463, z 12.3 but the top fifth was
  said 27.4 and was 31.7: `FAILED`, no chance is shown. The limit was not moved.
- Unibet, over 0.5, last stored reading, players who came on. Back of 100: whole match 69.0 [67, 71] in 636 matches, before the break 65.3 [59, 72] in 172, first
  15 minutes 78.6 [55, 103] in only 23. Players in the starting eleven: 78.8, 84.6 [77, 93], 78.6. Names not found: 5,804, 276, 7 (void bets and unlinked names together).
- Pages: a column "Första kvarten" in the lists of shooters when "På mål" and over 0.5 are chosen (statistics, team, match), one line on a phone, long odds in whole
  numbers; claim 69 under "Stämmer det?". Uses the chance already in the profiles, so no rebuild is needed.
- Tests: frontend 258 passed, types, lint and build clean. Looked at 320, 374 and 1135 px on live data, nothing wider than the screen. Python code of the site is unchanged.
- Goalkeeper saves were looked at again: already `REJECTED`, not rerun.
- Next justified test: the return on the 15-minute bet once 150 matches have it (25 finished so far, the first on 2026-12-20).

### 2026-12-27 - Published: what the referee test found, and a nightly job that asks for fewer referees

Status: the pages `VERIFIED` live; the new nightly step `UNPROVEN` until its first run. Published with the owner's yes, which is used up.

- `git push origin HEAD:main`, `304c3b1..a377b86`, two commits. Nobody else had pushed in between. Vercel: success.
- Live at 374 and 1085 px: the page of referees (24 now) says what the test found, and "Stämmer det?" has 68 claims with the one about the referee. None wider than the screen.
- Next justified check: the first nightly run of `update-teamstats-and-teamprofiles.yml` after this. `known` in the summary of `capture_match_referees.py` should be close to all, `asked` close to none.

### 2026-12-27 - Referees fetched for 1,500 matches, and they do not help to forecast cards or fouls

Status: publishing `VERIFIED`; the fetch `PARTIAL`, 1,500 stored and 410 of the oldest left; the forecast `FAILED`. The changes after the fetch are local, not published.

- With the owner's yes: `git push`, `3867454..304c3b1`. Then only `scripts/forward_v2/capture_match_referees.py --write --days 0` from this machine, not the whole nightly job: first 20, then 1,486 asked,
  1,480 stored, 1 without a referee (sofascore:16541565), 5 errors, stopped by itself. `match_referees`: 1,500 matches, 208 referees, no career counts.
- Why it stopped: the quota. `sport-api-real-time` gives 500 calls a key and about a month. 11 of 15 keys answer, most were down at the reserve of 150, four are refused (403). About 1,700 calls left in all;
  one key is renewed within a day, one within three days, the rest after 27 to 30 days. The lineup watch shares them (125 polls for 22 matches so far) and has a second provider. The margin until late January
  is thin. This was not foreseen when the yes was asked for. The 410 should wait for the renewal.
- `scripts/offline_v2/test_referees.py`, rules committed (`f9a6c00`) before any count per referee was seen. Judged on 677 matches from 2026-09-15, five earlier matches per referee in the middle.
  Yellow cards: gain -0.031 a match, z -2.60, `FAILED`. Fouls: +0.0016, z 0.95, `FAILED`. The levels hold (worst 2.4 and 1.8 standard errors).
- Weakness: only 27 matches were there to choose the pull on. So every pull was tried after the verdict, deciding nothing: best z 1.33 for cards and 2.74 for fouls, none reaches 3.
  Strictest fifth against mildest, given the teams: cards 1.070 [0.959, 1.193], fouls 1.074 [1.019, 1.131]. A small effect on fouls is possible.
- Decision: no own list of cards per referee, since the number did not last. The page of referees says what the test found, and one claim is added ("Domaren avgör hur många kort det blir", cannot be told).
- Changed so that the quota lasts: the nightly step uses the referee the closing watch has already saved before kickoff and only asks for the rest (`known` in the summary).
- Tests: Python 1,150 passed (392+205+258+295), frontend 257, types, lint and build clean. Looked at in 374 and 1120 px; at 320 px no page scroll once the desktop scroll bar is taken out.
- Next justified test: the same script unchanged when the 410 are in and 600 more matches are played. It will be the second look.

### 2026-12-27 - The fetch of referees for finished matches is built, not run

Status: code and tests `VERIFIED` locally; the fetch itself `NOT STARTED`. Not published, nothing written. The fetch and the publishing need the owner's yes.

- New: `match_referees.py`, `scripts/forward_v2/capture_match_referees.py`, collection `match_referees` with a unique match key, `tests/v2/test_match_referees.py`.
  `missing_matches` in `player_stats.py` can now look at any collection. The nightly profile job gets a step after the profiles, at most 60 matches from the last 14 days.
- Decision: own collection, not `raw_match_details`, since that one means "as it stood before kickoff". Only id, name and country are stored. The career counts of an answer about an old match
  include matches played since, so they are left out and cannot leak into a test.
- The script run for real against three matches without `--write`: 3 asked, 3 named, 0 stored. A full run would ask for 1,910 matches (not 1,926 as counted below: this counts by the script's own rule).
- Tests: Python 1,149 passed (391+205+258+295), five of them new. The workflow file parses and renders in both modes.
- To run after a yes and a push: `gh workflow run update-teamstats-and-teamprofiles.yml --ref main -f referee_matches=2000 -f referee_days=0`.
- Next justified test: unchanged, see the entry below.

### 2026-12-27 - Referees back in time: 1,926 calls, and the source names them for old matches

Status: the size and the source `VERIFIED` on a sample; the fetch itself `NOT STARTED`, it needs the owner's yes. Nothing was stored.

- Counted read only in `ullebets_v2`: 1,966 finished matches, 23 with a referee's name in `raw_results` (`sportapi7-event`, 25 of its 89 rows). 1,926 of the other 1,943 have cards or match events stored:
  Brasileirao 303, Championship 252, La Liga 252, Serie A 250, Premier League 248, Ligue 1 207, Bundesliga 191, Eredivisie 135, A-League 88. One call a match.
- Probe: 18 calls to `sport-api-real-time` `/matches/details`, two finished matches per league between 2025-11-30 and 2026-11-21. 18 of 18 named a referee with an id. A sample this small cannot rule out
  that some 15 % of the matches lack one.
- Insight: the career counts in the answer are as of today and leak the future, which is why this was called `BLOCKED`. The name does not: cards and fouls per referee can be counted from our own earlier matches.
- At the pace of run 52008379936 (1,540 calls in 39 minutes) about 50 minutes. `statistics` in the profiles would not change.
- `UNPROVEN`: whether a referee's earlier matches help to forecast cards. With few matches per referee it may not show.
- Next justified test: after a fetch, cards in the match against the referee's own earlier matches with us, beyond the league and the two teams, with the rules written first.

### 2026-12-27 - Published: offsides per player, new starters, shots after throw-ins, seven claims and the shorter page of claims

Status: `VERIFIED` on the live site. Published and rebuilt with the user's yes to exactly that; the yes is used up.

- `git push origin HEAD:main`, `12bd40d..3867454`, four commits. Nobody else had pushed in between.
- `gh workflow run update-teamstats-and-teamprofiles.yml --ref main -f profiles_only=true`: run 52095048490 on `3867454`, success in 2 min 39 s, 376 profiles.
- `/api/v1/habits` live: 170 teams, all dated 2026-12-27; 2,604 players, all with offsides; new starters for 170 teams (Celta Vigo 4.99, Wellington Phoenix 0.50), shots after throw-ins for 128
  (Brentford 1.58, Leeds United 1.54). The other 42 teams have no value for throw-ins.
- Live pages: 32 addresses at 374 and 1240 px, none wider than the screen, no console errors. Looked at: offsides with the chance on Coventry - Chelsea, the twelve claims with "Visa alla 67",
  and the style table with new starters first.
- `UNPROVEN`: real phones, any value against odds on offsides, "best site".
- Next justified test: as in the entry below.

### 2026-12-27 - Offsides per player with the opponent, new starters, shots after throw-ins, and five more claims

Status: offsides per player `VERIFIED` offline, also with the opponent; new starters and shots after throw-ins last `VERIFIED`. Local, not published. The pages show the new numbers only after
a publishing and a rebuild of the profiles, both of which need the user's yes. `statistics` in the profiles, which the models read, is unchanged (test).

- `scripts/offline_v2/test_player_kinds.py` (new, read only, rules written before the only run), 17,098 players in 688 later matches, over 0.5: headers z 13.5, beyond the number of shots z 12.4,
  worst fifth 3.5 points off, `FAILED` on the limit of 3; outside the box z 16.0 and 9.8, worst 5.1, `FAILED` (over 1.5 passed); before the break z 12.2 but only 1.1 beyond the number of shots, `FAILED`;
  offsides z 6.5, worst 1.5, `PASSED`. So only offsides got a place among the player counts. The gate was not moved. That headers and long shots last is told as claims, with the fifths.
- `scripts/offline_v2/test_player_offsides.py` (new, one run), 22,574 players in 948 matches: the opponent adds z 4.03, worst fifth 1.5, `PASSED`. Hardest against easiest fifth of opponents 9.1 and 15.2 %
  real, 7.3 and 14.1 % forecast. Under 30 minutes a match 12.4 against 9.2: no chance shown. The 40 highest a week 46.5 against 40.6: no chance in the list over all leagues, only on the match page.
- `scripts/offline_v2/test_squad_habits.py` (new; the weight of the team's own mean was added after the first run, before its own): new starters z 12.2, trust 7; shots after throw-ins z 7.9, trust 10;
  different shooters per shot z 9.9 but it follows how much the team shoots, so not shown; starters off before minute 60 z 2.6 `FAILED`.
  Rest: 101 teams, +0.77 new starters [+0.49, +1.06] after 4 days or less against 6 to 8 (3.16 and 2.29). League matches only, so European weeks are not seen.
- Changed: `teamprofiles/players.py` (`offsides`, `new_starters`), `teamprofiles/habits.py` (`throwInShots`, `newStarters`), `service.py`; `player-meeting.ts`, `PlayerCountTable.tsx`, `MatchHabits.tsx`,
  `StatisticsPage.tsx` (a link can ask for one habit, `forst=elvan|inkast|offside`, which is then first and sorted by), `habits.ts`, five claims in `beliefs.ts`, `docs/basta-sidan.md`.
- Checked with the new numbers worked out from the database, read only: 152 teams, 2,347 players. Most new starters Celta Vigo 5.0, fewest Wellington Phoenix 0.5; most shots after throw-ins Leeds United and Brentford 1.6.
  Five addresses at 320 and 1240 px, looked at at 374 and 1140: none wider than the screen, no console errors.
- Tests: Python 1,144 passed (386+205+258+295), frontend 257 passed, types, lint and build clean.
- Unproven: any value against odds on offsides. Next justified test: headers and shots from outside the box again unchanged, fitted on more early matches, when 600 new matches are stored.

### 2026-12-27 - "Stämmer det?" shows twelve claims first

Status: `VERIFIED` locally, not published. No numbers changed.

- The page with all 62 claims was 18,539 px high on a phone (320 px), the longest on the site. It now shows twelve and a button, "Visa alla 62"; the same limit applies within a topic.
  After: 4,405 px at 320 px and 1,779 px at 1240 px (6,414 before). `frontend/src/components/Beliefs.tsx`.
- Looked at with live data at 320, 374 and 1140 px: no sideways scroll, the button shows all 62 and goes away. The two claims from the entry below were looked at too, which closes that gap.
- Tests: frontend 254 passed (one extended), types, lint and build clean. No Python code changed.
- Next justified test: none for this change; it follows the next publishing, which needs the user's yes.

### 2026-12-27 - Players in form, the missing shooter with real line-ups, and the live site at desktop width

Status: hot players `REJECTED` for fouls and being fouled, open for the rest. Missing shooter open: too few matches. Two claims added locally, not published. No model, data or API change.

- Live site at 1240 px: 29 addresses, none wider than the screen, no console errors. This closes "not checked live: desktop width" in the entry below. Real phones still `UNPROVEN`.
- `scripts/offline_v2/test_hot_player.py` (new, read only, rules written before the only run): 5,426 rows in 567 matches, judged on 2,722 in 225. Does the last three matches say more than the last ten?
  No count passed (z -1.88 to 0.16, limit 3). Hottest fifth, last three over the ten, then more than expected in the next match: shots +69 %, +3.1 % [-5.6, +12.6] `OPEN`;
  on target +124 %, +5.5 [-11.0, +23.4] `OPEN`; fouls +67 %, -2.6 [-11.5, +6.8] `NO`; fouled +75 %, -4.3 [-14.1, +6.6] `NO`; tackles +61 %, +5.0 [-4.6, +13.5] `OPEN`;
  passes to a shot +79 %, +2.1 [-9.5, +14.7] `OPEN`. The site already counts the ten matches alike, so nothing needs to change.
- `scripts/offline_v2/measure_missing_shooter_lineups.py` (new, read only, same shooter and limits as the blocked `measure_missing_shooter.py`): 72 matches without the shooter, 49 shooters, 650 with.
  Ratio to expected: shots 0.949 [0.866, 1.041], on target 0.942 [0.824, 1.076], xG 0.983 [0.856, 1.128], goals 1.055 [0.852, 1.308]. All `OPEN`.
  The others together 14.5 shots against 12.5 expected, z 3.09, but partly because one more player is counted, and no match lies before the split, so the rule gives `OPEN`.
  The next shooter 2.15 against 2.08 `OPEN`. The placebo found nothing beyond 2 z.
- Goalkeeper saves were looked at again: already `REJECTED`, not rerun.
- Tests: frontend 254 passed, types, lint and build clean. Python tests not rerun: two offline scripts added. The two claims were not looked at in a browser.
- Next justified test: the missing shooter again unchanged at about 250 matches without one; hot players when 600 more matches are stored.

### 2026-12-27 - Published: 8 commits, team profiles rebuilt, checked on the live site

Status: `VERIFIED` on the live site. The user approved publishing and rebuilding the profiles. "Best site" `UNPROVEN`: no visitor's use has been looked at.

- `main` went from `dd3c870` to `12bd40d`. No one else had pushed in between. Before: Python 1,142 passed in four parts, frontend 254 passed, types, lint and build clean.
- Run 52086525926 of `update-teamstats-and-teamprofiles.yml` with `profiles_only=true`: success in under three minutes, 376 profiles built. No match data was fetched.
- `/api/v1/habits` on the live site: 170 teams, all dated 2026-12-27; 2,475 players, all with passes to a shot and assists; all teams have the opponent numbers for fouls.
- 29 addresses, and the odds and backtest tabs of two matches, opened on the live site at 374 px: none wider than the screen, no console errors. Seen: "Chans nu" on the list and the match,
  assists, Översikt with one card per match, and the corrected notice about missing shot data. Backtest for Coventry - Chelsea 3,330 px, 42,507 before.
- Not checked live: desktop width, and real phones.
- Next justified test: unchanged, the player price check once readings within an hour of kickoff exist for 300 matches.

### 2026-12-27 - The notice about missing shot data speaks only of the teams it concerns

Status: wording `VERIFIED` by test, not published and not looked at in a browser. No data, model or API change.

- On the shooters list the notice said that we show no chance, above a list with chances: 42 of 170 teams lacked shot data. It now says "Deras siffror ... för dem visar vi ingen chans" when only some of the teams lack it.
  The text is unchanged when every listed team does. Same component on the match and team pages. Changed: `frontend/src/components/habits/ShooterTable.tsx`.
- Tests: frontend 254 passed (one made stricter), types, lint and build clean.
- Next justified test: unchanged.

### 2026-12-27 - The players' chances against the next opponent in one list over all leagues

Status: the list `VERIFIED` offline and on live data locally, not published. No price has been compared, so it is no evidence of +EV. "Best site" `UNPROVEN`. No model, data, API or profile change.

- `/statistik?visa=fouls` now opens on over 1.5 and shows "Chans nu" for fouls and being fouled, highest first, for teams whose next match is within seven days. Other lines and counts are as before.
  Same rule as on the match page (`frontend/src/domain/player-meeting.ts`). The line-up is not in the list, and the page says so. The claim about at least one foul links to over 0.5.
- `scripts/offline_v2/test_player_meeting.py` test 5, rule written before its only run: a list with the highest first shows the exaggerated chances first, so its top was checked on its own.
  Blocks of 63 later matches in time order, 15 in all. The 40 highest in each (600 rows): fouls forecast 40.7 %, real 45.0; fouled 55.0 and 55.3. Limit was at most 4 points too high: both ok.
  The ten highest (150 rows, decides nothing): fouls 44.9 and 48.7, fouled 63.1 and 64.7. Same matches as tests 3 and 4, so a check of the list and not new proof.
- Phone: name and match get the whole width beside the ten bars in all player tables but cards. The fouls list went from 7,115 to 6,643 px at 320.
- Measured at 320, 768 and 1240 px: fouls, shooters, cards, one match, one team. No page wider than the screen, no new faults.
- Tests: frontend 254 passed (one new), types, lint and build clean. Python tests not rerun: only an offline script changed.
- Next justified test: unchanged, the player price check once readings within an hour of kickoff exist for 300 matches.

### 2026-12-27 - The opponent counted into a player's chance to foul, and the match page's other tabs measured

Status: the chance `VERIFIED` offline for fouls and being fouled at 1.5, `REJECTED` for shots, tackles and the 0.5 lines, not published. No price has been compared, so it is no evidence of +EV.
"Best site" `UNPROVEN`. No model, data, API or profile change.

- `scripts/offline_v2/test_player_meeting.py`, read-only, 1,534 matches, rules in the docstring before each part was run once.
  Test 1, does a team concede shots to one position in particular: defenders z 0.02, midfielders z -2.23, forwards z 0.12 (946 matches). All `FAILED`.
  Test 2, does the opponent improve a player's chance (24,174 player rows, 946 matches): fouls 1.5 z 3.62 and fouled 1.5 z 5.33 passed.
  Fouls 0.5 (z 2.54) and tackles 1.5 (z 2.85) fell on z; fouled 0.5, tackles 0.5, shots 0.5 and shots 1.5 had z 4.5 to 8.0 but were 3.2 to 4.4 points off in a group.
  Test 3, the same with the numbers the page has (fitted on 1,580 rows, checked on 24,155 in 945 matches): fouls z 6.8, worst group 2.1 points, 16.9 % against the easiest fifth of opponents and
  22.7 % against the hardest. Fouled z 5.61, worst 1.4, 15.8 against 22.1 %.
  Test 4, by minutes a match: written after a player with 36 minutes was seen with 25 % on the page, before its own run. Fouls under 30 minutes: forecast 15.7, real 11.1, so no chance is shown there.
  The other nine groups were within 1.2 points. Test 4 reuses the same matches as test 3, so it is a check of the display and not new proof.
- Match page, Fouls panel: column "Chans nu" for fouls and being fouled before the match, none for finished matches. Two rows in the list of claims.
- The tabs Odds and Backtest and three finished matches measured at 320 and 1240 px on live data (Backtest also at 374). No page is wider than the screen. Two faults found and fixed:
  Backtest for Coventry - Chelsea was 42,507 px high at 374 px because of 180 cards; now two lists of five with the rest behind a button, 4,834 px at 320.
  Cards showed "0,0 %" EV because the old formula had only turned Unibet's odds around (EV about 1e-14); now "EV saknas" and no chance of ours.
- Insight: a value of exactly zero from the old formula means that it has no view. The API still sends it; only the page hides it.
- Tests: frontend 253 passed, types, lint and build clean. Python tests not rerun: only an offline script changed.
- Next justified test: unchanged, the player price check once readings within an hour of kickoff exist for 300 matches. The opponent on shots and tackles only when there are more early matches to fit on.

### 2026-12-27 - Every page measured the same way at four widths, and the faults that turned up fixed

Status: design review `VERIFIED` for the measured points below, not published. "Best site" `UNPROVEN`: no measurement can show it. No model, data or API change.

- Measured on live data: 28 addresses at 320, 374, 768 and 1240 px (every page, all 13 statistics views, one match, one league, one team), the not-found page at 320 and 374.
  Checked: page wider than the screen, content outside the screen, text under 12 px, contrast under 4.5, controls under 24 px, heading order.
- No page is wider than the screen at any width. Found and fixed: contrast on table places and the "Svagt" label (4.2 to 4.5), 11 px text and skipped heading level on Översikt,
  controls of 17 to 22 px, team name cut off at the bottom. Remeasured the eight affected pages at 320 and 1240: clean. The remaining hit is false: the line's number
  stands above its white mark, on dark. The search field itself is 21 px but lies in a taller label that takes the press. Only the first tab of a match was measured.
- Contradiction fixed on the match page: "En jämn match" stood above odds giving Chelsea 57 % (the teams' earlier goals say 1.4 against 1.6). The headline now follows the odds when we have them
  and says when the teams' own goals point elsewhere. The limits (10 points apart, 60 % for a clear favourite) are wording, not a tested rule.
- Översikt: one card for each match and side, the rest folded, because one match held 13 of 20 cards. 9,287 px down to 2,046 at 320 px. Nothing is removed.
- A bet says "35 tim före" instead of "1 dag före, 35 tim före".
- Tests: frontend 248 passed, types, lint and build clean. No Python file changed.
- Next justified test: unchanged, the player price check once readings within an hour of kickoff exist for 300 matches.

### 2026-12-27 - The last older pages begin with the answer: Modell & proof, Systemstatus, Watchlist and the older models on the match page

Status: built and looked at on live data `VERIFIED`, not published. "Best site" `UNPROVEN` and cannot be proven; the comparison table is the nearest thing. No model, data or API change.

- Modell & proof: starts with "Ingen av 20 strategier klarar kraven", three tiles per test, all formulas in one table, the shared filter folded away. 12,573 px down to about 4,300 at 374 px.
  On the page now: 0 of 20 formulas are plus, together -5.9 % on 557,767 paper bets in 375 matches; 0.25 is what always guessing 50 % gives in Brier, and several formulas are worse.
  The filter on formula family is gone from the page (the address still takes it), and a lower bound under -100 % is shown as -100 %.
- Systemstatus: one row for each job in plain words, problems first, instead of 90 rows. A job that runs for one match at a time shows its worst latest run, so a failure is never
  hidden by a later run for another match (`domain/system-status.ts` with a test). Known English messages are translated, unknown ones shown as they are.
- Watchlist: kickoff on every match, no zero badge, already watched matches leave the list below. Match page: "3 dagar före" instead of "83 h 9 min till start", no seconds.
- Removed `StatusBadge` and `EvidenceBadge`, both unused, and dead CSS for the old tables.
- Comparison: assists and passes to a shot are not something only we have. FootyMetrics states both, Football Stat Sheets states assists, StatPair and Corner-Stats state neither.
- Tests: frontend 247 passed, types, lint and build clean. Python not rerun, no Python file changed since 1,142 passed earlier today. Looked at 320, 374 and 1240 px, nothing wider than the page.
- Next justified test: unchanged, the player price check once readings within an hour of kickoff exist for 300 matches.

### 2026-12-27 - Passes to a shot foretell the next assist, assist bets pay back 41 of 100, and the older pages say each bet in one sentence

Status: assists and passes to a shot last `VERIFIED`; chance of an assist, and of a goal or an assist, for a starter by Unibet's odds `VERIFIED`; own chance of
"goal or assist" `FAILED`; profit on both bets `REJECTED`. Built locally, not published. Read only, nothing written to the database.

- `scripts/offline_v2/test_assists.py`, rules written before the first run (test 1c added later, before its own run, with the gate from `test_player_fouls.py`): 1,534 matches,
  fitted on 1,731 player matches, checked on 22,708 in 965 later matches. An assist: z 8.4, at most 0.8 points off in every fifth, top fifth 14 % against 3 %, `PASSED`.
  Passes to a shot over 0.5 / 1.5 / 2.5: z 16.9 / 18.9 / 15.5, at most 2.8 points off, `PASSED`. They say more about the next assist than earlier assists do (z 5.7 between them).
  Goal or assist: 2.4 points off against the limit 1.5, `FAILED`, so our own chance is not shown.
- Unibet, last stored reading, 621 matches, void bets out. Back of 100: assist 41.3 (started 47.7, came on 21.9; 12,287 bets), goal or assist 52.6 (60.5 / 27.1; 14,180 bets).
  Our chance x odds > 1.05: assist 94 bets, 41.1 back, z -3.54; goal or assist 399 bets, 67.4 back, z -3.86. Both `FAILED`. 3,844 and 4,596 prices had no single fitting name.
- A curve on the odds for a player who starts, fitted on half the matches: assist at most 2.0 points off, z 6.30; goal or assist 2.0, z 9.77. Both `PASSED` and shown.
- Read API: `goalBets` also carries `assists` and `involved`. Team profiles: `habits.players` also counts `keyPasses` and `assists` (not model input). The two new counts show only
  after the profiles have been rebuilt, which writes to the database and needs a yes. Until then the choice is hidden.
- Pages: "Vem gör mål eller assist?" with three choices, passes and assists per player on match, team and statistics, two claims. Spel & resultat and Historik share one row
  (`OldBetList`), the bet as a sentence instead of five columns, result and closing in words, four small number tiles. Översikt: plain claims, no empty boxes, no zero lists,
  a link to the next day. Removed `ResultsLoopPage` and `ForwardResultTable`, both unused, and about 21 kB of dead CSS.
- Tests: frontend 246 passed, types, lint and build clean; Python 384 + 205 + 258 + 295 = 1,142 passed. Looked at 320, 374, 560, 600, 640, 1240 and 1300 px, the new numbers
  through a local copy of the answers worked out from the database.
- Unproven: how assist odds pay after the lineup is known. Next justified test: the price check once readings within an hour of kickoff exist for 300 matches.

### 2026-12-26 - Players' fouls and tackles last, Unibet's foul bets cannot be compared with our count, and bets on players who come on pay half

Status: fouls, fouls won and tackles last `VERIFIED` (eight of nine lines); scorer chance for a starter `VERIFIED`; profit on player bets `REJECTED`;
why Unibet's foul lines are higher `UNPROVEN`. Built locally, not published. Read only, nothing written to the database.

- `scripts/offline_v2/test_player_fouls.py`, rules written before the only run: 1,534 matches, 24,321 player matches in 965 later matches. The count over the last ten
  against position and minutes alone: z 10.8 to 17.9, at most 2.6 points off in every fifth. Tackles over 1.5 `FAILED` (3.1 against the limit 3). No chance is shown.
- Unibet's fouls: 15,343 linked prices in 278 matches gave 49.7 of 100. Beside the odds our chance adds z 5.06, but that curve was up to 7.4 points off. The rule for profit
  found 10 bets, return -70.1 %: `FAILED`. 4,173 prices had no player who came on with one fitting name, so void bets and unlinked names cannot be told apart.
- Checked because 49.7 looked wrong: the match and team lines need no names and gave 27.8 and 37.9. Unibet's evenest match line was 29.3 on average, our count 23.1, and
  14.8 % went over at 54 % by the odds. Free kicks and fouls plus offsides do not explain it. So the numbers above say little about the price; likely another way to count.
- `scripts/offline_v2/player_bet_returns.py` and `test_shooter_prices_exact.py`, with minutes known for the first time (void bets out). Back of 100, started against came on:
  a shot 87.6 / 46.5 (551 matches), on target 77.1 / 35.6, goal 54.9 / 23.1 (621 matches), goal at odds under 3 79.4 / 36.7. The old value rule on the same gate:
  shots 38 picks, 84.2 back, `FAILED`; on target 468 picks, 72.7 back, z -3.71, `FAILED`. The earlier span (-23 % to +9 %) is settled: a clear loss.
- The odds are the last stored reading, median 4.2 hours before kickoff, 91 of 621 within an hour. So this does not prove that waiting for the lineup pays.
- Chance to score for a player who starts, rule written after the lines above but before its own run: fitted on 5,470, checked on 5,488, at most 1.4 points off, z 9.83, PASSED.
  It replaces the chance that also counted players who never came on (odds 2.00: 34 % to 43 %). Capped at what the odds say for very short odds.
- Pages: new scorer chance and text, foul note that warns against comparing with Unibet, three claims under "Stämmer det?" (one changed, two new), shortcut "Fouls" on the
  match page, and nine shortcuts on two rows instead of three on a phone (the heading was hidden behind them at 320 px).
- Tests: frontend 245 passed, types, lint and build clean; Python 10 passed (player counts and stats; only a comment changed there). Looked at 320, 374 and 560 px on live data.
- Next justified test: the same price check once readings within an hour of kickoff exist for 300 matches, to see whether starters pay better after the lineup is known.

### 2026-12-26 - Published: 21 commits, statistics per player fetched, team profiles rebuilt

Status: `VERIFIED` on the live site. The user approved the publishing, about 1,540 requests, the writes and the profiles.

- `main` went from `c5c3cf7` to `dd3c870`. No one else had pushed in between.
- Run 52008379936 of `update-teamstats-and-teamprofiles.yml` (`player_matches` 1540, `player_days` 0): success in 39 minutes. Asked 1,540, usable and stored 1,534,
  errors 0, not stopped by the quota. Rejected: sofascore 15238001, 16421065, 16416337, 16416335, 15235439, 16310935. 376 profiles built, nine league tables stored.
- Data check, sums per player against the team's own number in `match_stats_canonical`, 3,068 team matches: fouls equal in 100 %; tackles equal in 95.9 %, within
  one in 98.4 %, mean -0.01, most 6 off. 340 stored profiles hold players.
- Live: ten match pages nobody had opened answered in 0.49 to 0.63 s, again in 0.17 to 0.26 s, odds in 0.19 to 0.23 s. `/api/v1/referees` 200. 13 routes, all nine league
  pages and two team pages opened at 374 px without error or overflow. Odds tab with model history at 320, 374 and 900 px; fouls on match, team and statistics pages.
- `UNPROVEN`: Championship results the same evening, the calendar file on a phone, and whether fouls and tackles last from match to match. No chance is shown for them.
- Next justified test: whether a player's fouls, fouls won and tackles last, rules written first, before any chance or price is shown.

### 2026-12-26 - The odds tab of a match: Unibet's odds first, shortcuts, and the older bets in plain words

Status: `VERIFIED` locally. Not published. Display only: no chance, model or stored row changed.

- Measured first at 374 px: the tab was 3,591 px tall and Unibet's odds on shots and corners began 1,455 px down, under the two new goal panels.
- Changed: `MatchDetailPage.tsx` puts Unibet's odds before goal bets and scorers, and shows the shortcuts of the statistics tab (`SectionNav`) for the parts the
  match has. One part alone gives no shortcuts. The panels for model history and older bets are left out when they are empty.
- `OlderBets.tsx` (new): a bet and its result are one row, "Under 4,5 hörnor, Brighton", instead of "UNDER cornerKicks, away, ALL" and a second row "open".
- Tested: frontend 243 passed (2 new), types, lint and build clean. Shortcuts land under the row at 374 and 900 px, no overflow at 320, 374 and 900 px. No Python changed.
- "Modellhistoriken kunde inte hämtas" was seen locally: `/api/v1/forecasts/` is not on the live site until the local commits are published. The model history panel
  itself was then looked at with real rows: `read_forecasts` was run read only on 20 matches (12 coming, 8 played) and the answers were shown locally.
  0 to 966 rows, 0.06 to 1.97 s, up to 424 kB. Five matches had no rows and then have no panel. Seen at 320, 374 and 900 px without overflow.
- Corrected at the same time: a lost older bet had the green edge of a won one.
- Next justified check: the time for the first unopened match with many rows on the live site after publishing.

### 2026-12-26 - Who scores: the chance by Unibet's odds, and what the bet costs

Status: the chance `VERIFIED` on later matches. That our own xG sharpens the odds: `FAILED`. No profit found. Not published.

- `scripts/offline_v2/test_scorer_odds.py`, read only, rules written before the only run. "To Score", last reading before kickoff, 636 matches, 19,386 prices,
  18,315 linked to a player, 1,415 scored. Curve on log(odds - 1) fitted on the earlier half (9,009 rows), checked on the later (9,306).
- Test 1, forecast/real per fifth: 2.4/3.1, 3.6/3.7, 5.7/4.2, 9.9/9.8, 19.4/17.9, top twentieth 28.7/29.8. Worst 1.5 points (limit 3), z 9.22 (limit 3) `PASSED`.
- Test 2, xG per match over ten matches added to the odds: z 2.6, limit 3, `FAILED`. The page makes no such claim. The limit was not moved.
- Back of 100, low (all who did not score lost) to high (those never seen in the match left out): odds 1-3 61.5-69.4, 3-5 46.6-57.0, 5-8 36.4-51.6,
  8-15 35.0-60.5, above 15 46.4-92.7, all 40.8-59.8. The truth lies between, since Unibet gives the stake back for players who take no part and line-ups were not stored.
- Checked because the figures are so low: goals in the shot maps equal the results (1,870 of 1,870), and of 258 prices under 2.2 the bet names well-known forwards, 37 % scored.
  271 of 1,686 scorers had no price or no linked name, most of them Brazilian short names. They are outside the test.
- Built: `scorers` in `goalBets`, `scorerChance` in `domain/goal-bets.ts`, `ScorersPanel.tsx` under Odds on matches not started, and a claim under "Stämmer det?".
- Tested: 11 of the next 12 matches gave 18 to 31 players. Python 374 + 205 + 258 + 295 = 1,132 passed. Frontend 241 passed (2 new), types, lint and build clean. Seen at 320, 374 and 900 px without overflow.
- Unproven: the chance for a player known to start. Next justified test: test 2 unchanged after 300 new matches, and the chance split by starters once line-ups are stored.

### 2026-12-26 - Goal bets: what they ought to pay by Unibet's own 1X2 and total goals

Status: chances `VERIFIED` for seven kinds, `FAILED` for two. That one bet pays better than another at the same odds: `UNPROVEN`. No profit found. Not published.

- `scripts/offline_v2/test_goal_bets.py`, read only, rules written before the first run. 631 matches from 2026-07-29 to 2026-12-26, last reading before kickoff.
  A grid of scores is fitted to 1X2 and the most even line on total goals with the fee taken off evenly. No result is used.
- Worst fifth, points off (limit 5): total goals 0.2, one team's goals 0.6, correct score 0.8, both score 1.2, handicap with three outcomes 2.2, win to nil 2.6,
  double chance 5.0 (barely). `FAILED` and not shown: draw no bet 5.3, win and both score 5.8. Log score no worse than Unibet's own odds on any kind.
- Fifths of the bets in a match by chance x odds, odds below 20: expected back 62.1 / 82.5 / 92.0 / 94.5 / 96.3, real 61.2 / 77.9 / 90.7 / 93.9 / 96.0.
  Highest minus lowest 34.8, z 14.0, halves 32.9 and 36.6 `PASSED`. The best fifth still loses, z -4.4.
- Check added after the first run: inside the same size of odds the better half gave more only at 7 to 20 (z 3.6). At 1.2 to 7 z is between -1.4 and 1.6. So the
  difference is mostly the kind of bet and long odds. The page therefore gives no advice on which bet to take.
- Changed after the first run: one suspended score no longer throws away the whole correct score bet (114 -> 631 matches). First run: 24.3, z 7.2, same verdicts.
- Equal stake on every correct score gave 47 of 100 back. New claim "Rätt resultat är ett dyrt spel".
- Built: `read_api/goal_bets.py` (`goalBets` in the prices answer), `domain/goal-bets.ts` (same chances as the script to three decimals),
  `GoalBetsPanel.tsx` under Odds on matches not started: chance, what the odds ought to be, Unibet's odds and what Unibet keeps.
- Reviewed the same day and corrected: the panel now says when the odds were read (median 12 hours old, at most 25, on 19 coming matches), and a team's goal lines
  are found when the bet names it otherwise than the match ("Hull " and "Hull City", "Leeds" and "Leeds United"; 5 of 19 matches lacked lines). The script skipped those
  lines too, so team goals rest on slightly fewer bets. Teams stand in the same order as ours in all 19. The answer took 0.13 s with and 0.14 s without the goal bets.
- Tested: 11 of the next 12 matches gave odds, the last has none stored. Python 374 + 205 + 258 + 295 = 1,132 passed (1 new). Frontend 239 passed (6 new), types, lint and build clean. Seen at 320, 374, 500 and 900 px.
- Next justified test: the check inside each size of odds again after 600 new matches.
### 2026-12-26 - Fouls and tackles per player: the whole chain built, nothing fetched

Status: `PARTIAL`. Built and tested on branch `spelarstatistik`, on top of `nya-stats`. Not published, nothing stored.

- Correction: the capture from 2026-12-25 only fetched. Nothing counted or showed the numbers, so running it would not have closed the gap to other sites.
- Built: `teamprofiles/players.py` (fouls, fouls won, tackles and minutes in the last ten matches the player took part in; at least five, one of the team's
  last three, and eight of the team's last ten matches fetched) into `specials.habits.players`. `statistics`, which the models read, is unchanged (test).
- Shown by `PlayerCountTable.tsx` on match and team pages and under Statistik, Spelare. Hidden until the data exists. History only, and the page says so.
- Nightly job: fetches at most 60 matches from the last 14 days before the profiles are built, and a failure never stops them. Found before use: without the
  14 days the about 50 matches that are always rejected would have been asked for every night. A full fetch is a manual run with `player_matches` and `player_days` 0.
- Tested: all 35 sampled real matches usable, 11.8 fouls and 16.7 tackles per team. Python 384 + 204 + 258 + 295 = 1,141 passed, frontend 235 passed, types,
  lint and build clean. Seen at 320, 374 and 900 px with invented counts, no sideways overflow.
- UNPROVEN: how many requests the keys have left, the real numbers on the page, whether the counts last to the next match, and anything against odds.
- Next, after the user's yes: publish, fetch about 1,540 matches, rebuild the profiles. Then test whether fouls and tackles last, before any chance is shown.

### 2026-12-26 - Penalties and red cards: the league matters, no pattern found for the teams

- Objective: a chance for two events people bet on, from incidents already stored. `scripts/offline_v2/test_penalties.py`, rules written before the run.
- 1,502 matches in seven leagues, 415 penalties, 320 scored (77.1 %). Incidents and shot maps hold the same number in all 1,503 matches with both.
  - VERIFIED: a penalty in 23.1 % of the matches, from 33.2 % (66 of 199) in Ligue 1 to 18.4 % in the Premier League and 11.2 % (10 of 89) in A-League. Random
    deals of the matches spread the leagues as much in 2 of 10,000; rank correlation before and after 2026-09-15 0.82.
  - VERIFIED: a red card to a player in 17.5 %, La Liga 25.8 %, Serie A 11.6 %. Random deals 6 of 10,000 (9 in the first run), rank correlation 0.82.
  - REJECTED for teams, 2,238 team matches: penalties for z 0.7, against -0.1, red cards for 1.1, for the opponents -2.4.
- A chance per league, rule added after the first run and before its own: the share pulled toward the mean of the leagues. From the matches before the
  split, squared error on 715 later matches lower than with one share by 0.00247 [0.00033, 0.00468] for penalties, 0.00094 [-0.00085, 0.00271] for red cards. Both
  pass (mean above 0), but for red cards it can be chance, and the page says so.
- Built: "Straff och rött kort i matchen" under Statistik, Ligor (`RareEvents.tsx`, `rare-events.ts`), the same two chances on matches not yet finished,
  and the claim "Det blir lika ofta straff i alla ligor" (no). Shown with fair odds.
- Tested: frontend 233 passed (2 new), types, lint and build clean. Seen at 320, 374, 700 and 900 px, no sideways overflow. No Python in use was changed.
- UNPROVEN: against bookmakers' odds, which we do not store for these bets. Championship and Eredivisie are left out for lack of matches. Not published.
- Next justified test: the script again in the spring, with the two added leagues.

### 2026-12-26 - The statistics menu folds into one row on a phone

- Objective: on a phone the statistics page showed little but menus. Six other kinds of page were looked at beside it at 374 px and start their content in time.
- `GroupedChoice`: at 640 px or less, once a view is chosen, the four groups (285 px) become one row (48 px) with the group, the view and "Byt statistik".
  The start view keeps all of it open. The focus goes to the row after a choice. Wide screens are unchanged.
- VERIFIED locally: frontend 231 passed (1 new), types, lint and build clean. Seen at 320, 374 and 414 px on six views, open and folded, no sideways
  overflow. The filters end 237 px higher than before. Not published.
- The four gaps left in `docs/basta-sidan.md` are BLOCKED on the owner: fouls and tackles per player, more bookmakers, referees back in time, alerts sent out.
- Next justified test: none here.

### 2026-12-26 - Why the yellow cards are shown: the score changes the reason, not the number

- Objective: a new statistic from a field that was stored but never used, the reason of each card.
- `scripts/offline_v2/test_card_reasons.py`, rules written before the only run. Cards to coaches left out. 1,212 matches without a red card, 4,629 yellow
  cards: fouls 77.0 %, arguing 16.8 %, time wasting 4.5 %, no reason 1.7 %. Against what the same team gets in the same minutes, 99.5 % intervals:
  - VERIFIED: arguing 1.25 [1.06, 1.45] behind (1.34 before 2026-09-15, 1.16 after) and 0.66 [0.53, 0.81] ahead (0.64, 0.69).
  - VERIFIED: time wasting 2.08 [1.62, 2.58] ahead (2.36, 1.79) and 0.04 [0.00, 0.12] behind, only 3 cards. 155 of 206 went to the team ahead.
  - No difference passed for fouls in any state, or for arguing and time wasting when level. All cards together 1.00, 1.01 and 0.99, in line with the earlier test.
- As team habits, 2,238 team matches: cards for fouls last, for the team z 5.0 and against it z 6.0. REJECTED: arguing (z 3.0 and 0.3) and time wasting
  (z 0.5 and -0.7). No list of teams that argue or waste time is shown. Nothing was added to the profiles or the models.
- Built: Statistik, Kort has three parts, players, reasons and referees (`del=orsaker`, `del=domare`), since the last two lay under a list of 25 players.
  `CardReasons.tsx`, `card-reasons.ts`, two new claims, a link on the start page, and messages while the referees load, fail or are missing.
  A short choice no longer stretches to the height of the grouped one beside it.
- Tested: frontend 230 passed, types, lint and build clean. Seen at 320, 374 and 900 px, no sideways overflow. No Python in use was changed.
- Unproven: the value against the odds, which was not tested. The referee list was seen with real data only in its old place, since the live API lacks it
  until this is published. Here the test covers it.

### 2026-12-26 - Substitutions per shooter: history shown, forecast rejected, and a warning for the bench

- Objective: a new statistic from data already stored. The site said a zero "can mean that the player rested" while 2,461 matches have the substitutions.
- `scripts/offline_v2/test_playing_time.py`, rules written before the run, 2,192 player matches before 2026-09-15 and 10,412 after. As forecasts all three are
  REJECTED, for the limits had to hold in both parts:
  - Came on in 4 of 10: again next match 38.2 % [35.4, 40.8] against 9.2 % for the others after the split, 30.4 % [24.0, 36.0] against 12.2 before. The
    limit was a third at the lower end.
  - Taken off before minute 85 in 5 of 10: 41.8 % [38.7, 44.6] against 20.4 after, 37.0 % [31.9, 41.8] against 20.9 before.
  - The minute: a player's usual minute is no better than that of the position (8.65 against 8.46 minutes of error).
- Shown as what has happened, never as what will: "inhoppare i 7 av 10", "utbytt i 5 av 10", a dot under the bar when the player came on, the minute in
  the label. Of 1,167 listed shooters 233 often came on and 239 often went off. `cameOn`, `wentOff`, `changesKnown` in `habits.shooters`, no model input.
- The bench (rule added after the first run, before its own): the match page gives the full chance to a substitute. Among players who came on the chance of a
  shot was 3.8 points too high [1.6, 5.9] after and 6.9 [3.0, 10.8] before, on target 6.5 and 4.8. Under the limit of 10, so the chance stays. The page
  now says "Räkna med lägre chans för den som sitter på bänken" when a listed shooter is a substitute.
- Also seen, no fault by the rule: after the split the chance is 3.6 points too low for players who neither often come on nor go off (z 6.0), 2.4 too high before.
- Tested: Python 374 + 204 + 258 + 295 = 1,131 passed, frontend 229 passed, types, lint and build clean. Seen at 320, 374 and 900 px on live pages with
  the new numbers put in locally.
- Unproven: on the live site, until published and the team profiles are rebuilt. Old profiles show the pages as before.
- Next justified test: the bench with real lineups, when a few hundred matches have them (50 stored lineups now).

### 2026-12-26 - Health check of the stored data, and the start page says when the odds were fetched

- Objective: look for gaps behind the pages (results, statistics, odds, ungraded bets) after the late Championship results.
- Status: VERIFIED by reading the live database (read only) and in the browser on live data. Nothing written, nothing published.
- Results and statistics: all 326 matches of the last 30 days that kicked off more than 30 hours ago have both, in all nine leagues.
- Match events and shot maps: missing only for the older Championship (60) and Eredivisie (34) matches. Known, needs the user's yes (requests and writes).
- Bets: 50 count forecasts have passed kickoff, 20 are not graded, three of them with a bet. All 20 are today's Championship matches: the fault already corrected.
- Odds times: no odds are read between about 35 and 6 hours before kickoff. The 12-hour reading exists but is excluded from the hourly job by the decision
  of 2026-07-31, so it was left alone.
- FAILED, found through that: the start page said "Oddset är nu" about odds that can be a day old. It now says when: "Oddset var 1,70 lör 26 dec. 10:12, vår EV
  är då +8,8 %", or "Oddset hämtades ..." when they are the same. The match page already gave the time.
- Tested: frontend 227 passed (three new), types, lint and build clean; seen at 320 and 374 px.
- Unproven: whether a reading 12 hours before kickoff would give bets worth having. It would cost about one more round of odds requests per match.
- Next justified test: none here before publishing.

### 2026-12-26 - All unpublished changes run together; Championship and Eredivisie results no longer wait for the next morning

- Objective: run the eight unpublished commits together on every page before a publish, and correct what is found.
- Status: pages VERIFIED locally on production data (read only). The result fix is tested and its choice of matches read from the live database, but no
  hosted run has used it: UNPROVEN until published. Nothing written, nothing published.
- Pages: 34 addresses at 320 and 1180 px: no script errors, nothing wider than the screen, no failed texts. Slowest 5.1 s (`/auto`).
- FAILED, found by looking: twelve Championship matches from the same afternoon still said "Väntar", four to seven hours after kickoff. The hourly job
  takes a match without older bets only when the stored status is finished, and that status is from the morning. So such matches waited for the morning
  jobs. Premier League got its results after 3.4 to 3.9 hours the same day.
- Corrected in `load_unresolved_journal_targets` (`scripts/forward_v2/ingest_match_enrichment.py`): any match of the last day, three hours after kickoff.
  The fetcher already reads the live status and stores nothing before the match is finished. Matches with prices first, still at most six per run.
  Against the live database it picks exactly the twelve that lack a result.
- Cost: four requests per extra match, at most 24 per run as before. The morning job still fetches the same matches again, so about four more per match.
- Also: the line on the start page is "Modellen vill ha minst 1,97 i odds.", one row on a phone instead of two.
- Tested: Python 374 + 204 + 257 + 295 = 1,130 before the fix, the part with the changed test again after it (269 passed); frontend 224 passed, types,
  lint and build clean.
- Next justified test: after publishing, that Championship results arrive the same evening.

### 2026-12-26 - What becomes of a team's shots hardly lasts: accuracy and blocked shots fall back to the league

- Objective: a new statistic from what is stored: not how many shots, but what becomes of them.
- Status: test VERIFIED (read only). One of ten tries passed the gate. Two claims added to "Stämmer det?", not published.
- Changed: new `scripts/offline_v2/test_shot_outcomes.py`, `domain/beliefs.ts`.
- Rules set before the run: z >= 4, same sign before and after 2026-09-15, at least 1,000 team matches. 1,907 matches, all nine leagues.
- REJECTED as habits: share on target, own z 2.82 (6.4 more of 100 before, 0.7 in the next match) and against 2.13; share blocked -0.11 and 1.19
  (5.5 to 0.1); corners per shot 3.12 and 0.60; yellow cards per foul 3.48 and 3.95; shots per touch in the box, opponents 0.68.
- PASSED: shots per touch in the box, own, z 12.53, slope 0.55. Not shown: it needs a profile run, and no use for a bet is known.
- Added after the run, for the text only: next match's shots on target rise 0.68 (+-0.09) per standard deviation of the team's earlier shot volume and
  0.21 (+-0.09) per standard deviation of its earlier accuracy.
- Tested: frontend 224 passed, types, lint and build clean. Python source not touched. Seen at 320, 374 and 820 px.
- Insight: a team with many shots on target from few shots is mostly due to fall back.
- Then `scripts/offline_v2/test_accuracy_lines.py`, gate written before its only run: does Unibet's line trust accuracy too much? OPEN, no fault shown.
  1,200 lines on shots on target. Per ten points of own accuracy +1.0 points over [-5.1, +7.1], z 0.31, halves +5.9 and -4.9; accuracy allowed by the
  opponent -0.8 [-6.9, +5.2]. Over for the fifth with the lowest accuracy: 96 kr back of 100 [84, 107], all teams 97. No bet comes out of this.
- Next justified test: none on this data. The lines again at about 4,000, when an effect of three points could be seen.

### 2026-12-26 - A reminder before the match, in the visitor's own calendar

- Objective: close part of the alert gap without any personal data.
- Status: built and VERIFIED locally, not published. Opening the file in Google, Apple and Outlook calendars is UNPROVEN: only the file itself was read.
  Alerts about new bets sent out to visitors remain NOT STARTED and need the owner's decision.
- Changed: `domain/calendar.ts` (RFC 5545 file, reminder one hour before kickoff, link to the match), `AddToCalendar.tsx`, "Påminn mig" in
  `MatchHeader.tsx`, all coming matches of the followed teams in `MatchesPage.tsx`, `habits.css`, `docs/basta-sidan.md`.
- Rules: only before kickoff; nothing is sent to us. The page says that a moved match does not change the calendar by itself.
- Tested: frontend 224 passed (2 new), types, lint and build clean, build again after the last style edit. Python not touched. In the browser on
  production data (read only): one match and five matches gave the right times in UTC. Seen at 320, 374, 600 and 900 px, nothing wider than the screen.
- Found by looking and fixed: the button touched the points of the away team at 320 px.
- Next justified test: open the file on a phone with Google Calendar and one with Apple Calendar after publishing.

### 2026-12-26 - Referees: list of those who show most cards, and each match's referee beside others from the same country

- Objective: use the referee data that is already saved. Earlier entries called referees `BLOCKED`; that still holds for the effect on cards, not for showing them.
- Status: built and VERIFIED locally on production data (read only), not published. Coverage PARTIAL: 20 matches with 20 referees named before kickoff
  (England 19, Australia 1). Whether the referee helps to forecast cards is BLOCKED until a few hundred matches have one.
- Changed: `read_referee` and new `read_referees` in `read_api/lineups.py`, `/api/v1/referees` in `http.py`, `Referees.tsx` under Statistik, Kort,
  `MatchLineups.tsx` (sendings-off per match, and the mean of the same country), `lineup.ts`, `habits.css`, `docs/basta-sidan.md`.
- Rules: at least 50 career matches to be listed, at least 10 referees from a country to compare, and a difference is only pointed out from a tenth of the mean.
  Career counts are read before kickoff. `raw_results` also names 9 referees, but after the match, so they are not used.
- Tested: Python 374 + 204 + 257 + 295 = 1,130 passed (1 new; part 2 rerun after the last edit), frontend 222 passed (2 new), types, lint and build clean.
  Seen at 320, 374, 440 and 1140 px. Two faults found by looking and fixed: the last column was cut at 320 px, and 3.7 against a mean of 3.7 was called more.
- Insight: English referees range from 2.8 to 4.8 yellow cards per match, but those with most cards also have the fewest matches, and may have
  refereed in lower divisions. The career mean covers all competitions, so the list describes and is no betting tip.
- Next justified test: referee mean against the next match's cards, when a few hundred matches have a saved referee.

### 2026-12-26 - Odds from other bookmakers shown: bet365 beside Unibet, and the market's chance of each result

- Objective: show what `other_book_prices` already holds. The yardstick written earlier today said "only Unibet": wrong, corrected in `docs/basta-sidan.md`.
- Status: built and VERIFIED locally on production data (read only), not published. Coverage PARTIAL: Pinnacle 64 matches, Betfair 33, bet365 6.
- Changed: `read_api/other_books.py` (newest reading before kickoff; opening and closing prices left out), `otherBooks` in the match answer and
  `otherLines` in the prices answer. `BookComparison.tsx` under Odds: same line, same side, and the odds where the bet breaks even by 218.
  `MarketView.tsx` in "Matchen i korthet": home, draw, away and over 2.5 goals from Pinnacle, else Betfair with enough money, margin taken off evenly.
  Start page: the lowest odds the model wants, at any bookmaker.
- Rules: Pinnacle and Betfair have no Swedish licence, so only chances are shown, never their names, odds or a link. No one is said to pay more when
  the two were read more than three hours apart. No bet at bet365 is suggested: nothing is known of how 218 does there, UNPROVEN.
- Tested: Python 374 + 203 + 257 + 295 = 1,129 passed (3 new), frontend 220 passed (4 new), types, lint and build clean. Crystal Palace - Arsenal: 12, 19 and
  69 %, 60 % for three goals. Seen at 320, 374, 440 and 760 px, nothing wider than the screen.
- Insight: in five of the six matches Unibet's saved odds were 4 to 17 hours older than bet365's, so only one table can name who pays more.
- Next justified test: when 100 matches have both within three hours, how often each pays more on the same line.

### 2026-12-26 - New since the last visit: bets made after the visitor was here are counted and marked

- Objective: part of the gap "alerts" in `docs/basta-sidan.md` without an address, a permission or anything stored on our side.
- Status: built and VERIFIED locally against the live answers, not published. Alerts that are sent out are NOT STARTED and need the owner's decision.
- Changed: `frontend/src/data/last-visit.ts` (kept in the browser, counted from `generatedAt` of the answer, back within 30 minutes is the same visit),
  `StartPage.tsx` (a line with the number), `StartPicks.tsx`, `BetRow.tsx` and `BetsPage.tsx` (the mark "Nytt" on coming bets only).
- Tested: frontend 216 passed (3 new), types, lint and build clean. Python not run, nothing changed there. With a last visit 14 hours back: 5 new bets,
  the same number on the start page and among all bets, nothing wider than the screen at 320, 374, 440 and 1140 px. First visit marks nothing.
- Seen in passing on live bets: model 218 has 6 settled bets, 3 won, in only 2 matches. Its own chances expected 2.85. Says nothing yet: UNPROVEN.
- Next justified test: none here. The speed test of the match page after publishing comes first.

### 2026-12-26 - Published: 34 changes on main and team profiles computed again; slow first match visits found and corrected locally

- Objective: the owner's "Publicera allt": everything to main and the team profiles again in the database.
- Status: published and profiles VERIFIED live. The speed correction, following teams and the yardstick are local only (2 commits).
- Before: main unmoved, Python 371 + 203 + 257 + 295 = 1,126 passed, frontend 209 passed, types, lint and build clean.
  Pushed `84941ee..c5c3cf7` to main, Vercel success. Workflow run 51993215374 (profiles only, not a dry run) success, 376 profiles.
  Live `/api/v1/habits`: 170 teams, all dated 2026-12-26, all with takers, goals, rankLow and shotMaps, 127 with players' cards.
- Live, first calls after the deploy: model 1.3 s (20.7 s locally before), habits 5.1, league 1.5, team 0.7, schedule 0.2. Second time 0.1 to 0.6 s.
  18 addresses opened in a browser: no error text, nothing wider than the screen.
- FAILED live: a match nobody opened before can take long. Seen 0.4 to 25 s, the limit is 30. During the profile job 5 to 22 s, after it one finished
  match 25.3 s and six coming ones 0.6 to 6.6 s.
  Cause: the older models' forecasts (`formula_observations`, then `formula_results`), 414 to 504 rows shown and up to 1,478 stored a match, only
  shown under the tab Odds. Matches without them take 0.3 to 0.5 s. Now `/api/v1/forecasts/<match>`, asked for when the tab is opened.
  Locally on matches not read before: 0.30, 0.48, 1.01, 1.37 and 3.75 s (the last one includes connecting) without them, the forecasts alone up to
  5.2 s. The effect on Vercel is UNPROVEN until published.
- Following teams: `data/my-teams.ts`, `FollowTeam.tsx`: a button on the team page, "Mina lag" on Matcher, and each team's next match first among the
  matches on the start page. Kept in the visitor's browser, nothing is sent. Seen at 320, 374 and 1140 px.
- `docs/basta-sidan.md`: "best" as fourteen points that can be checked against four competitors' own pages, read again today. Open gaps: fouls and
  tackles per player, odds from several bookmakers, referees, alerts. Each needs the owner's decision or more requests.
- Tests after: Python 1,126 passed, frontend 213 passed, types, lint and build clean.
- Next justified test: after publishing, time ten matches nobody opened; none should take more than 10 s.

### 2026-12-26 - Shots by score: being two down is the same as one down, and a favourite that trails does not react more

- Objective: more evidence for the owner's own example, shots when leading, level or trailing. Known since 2026-12-25: true for all teams together, a
  single team's own reaction does not last. Not asked before: does it matter who trails, and by how much?
- Status: two questions answered SAME, two OPEN. Page VERIFIED locally against the live API, NOT published. Commit 34 on `nya-stats`. Read only.
- `scripts/offline_v2/test_state_strength.py`, rules written before the only run. 867 matches without a red card and with a strength from earlier
  matches, 24,204 shots without penalties. Pace against the pairing and the clock, divided by the same group's pace when level.
  All teams: trailing 1.100 [1.065, 1.139], leading 0.796 [0.771, 0.824].
  Two or more goals against one, trailing 1.014, 95 % [0.957, 1.074] -> SAME; leading 0.961 [0.907, 1.020] -> SAME (limit 10 %).
  Favourite against underdog, trailing 0.868 [0.756, 1.001], halves 0.805 0.903 -> OPEN; leading 0.890 [0.766, 1.030] -> OPEN.
  Shots in 30 minutes, favourite / opponent: favourite trails 7.48 / 2.97, level 5.86 / 3.07, favourite leads 5.32 / 4.27. Against level:
  favourite trailing 1.067 [0.969, 1.182], leading 0.744 [0.693, 0.797]; opponent trailing 1.229 [1.123, 1.345], leading 0.837 [0.738, 0.949].
- Insight: most of what a trailing favourite seems to do is the clock. The match page's forecast by score uses one league-wide reaction for all teams.
  Nothing here is sure enough to change that. Not tested against live odds, which we do not store.
- Pages: "Vad händer när ställningen ändras?" under Klara favoriter (`Favourites.tsx`, `FAVOURITE_STATES`), two claims under "Stämmer det?" (47 now).
  Seen at 320, 374 and 780 px, no table wider than its box.
- Tests: frontend 209 passed, types, lint and build clean. Python not run again: only the new offline script was added.
- Next justified test: the same script unchanged when favourites have trailed in about 200 matches (89 now).

### 2026-12-26 - "Matchen i korthet" at the top of every coming match; meetings between two habits cannot be judged yet

- Objective: let a reader understand a match in a few seconds, and test whether a team gets more than its own average when it meets an opponent
  that lets a lot through.
- Status: page VERIFIED locally against the live API, NOT published. Commit 33 on `nya-stats`. Read only, no database writes. The test: OPEN.
- Page: `domain/match-brief.ts` + `match-detail/MatchBrief.tsx`: who is stronger with the expected goals, at most two habits a team, who shoots the
  most (at least 5 matches, with the lineup's word about them), and the one count that differs 10 % or more from the league. No new numbers: all of
  it stood further down. The steps are the measured thirds of `measure_match_kinds.py`, run again today: even up to 0.29 goals, clear from 0.69.
  Habits only among the five highest or lowest in the league (it first said "ninth lowest"). "Det här sticker ut" is now shown only after the match,
  so that nothing is said twice. `Finding` also carries `place`.
- Checked: 25 coming matches at 320, 374, 820 and 1140 px: the summary is there, nothing wider than its box; a finished match does not have it.
  A match being played was not available to look at: UNPROVEN.
- Test: `scripts/offline_v2/test_meetings.py`, rules written before the only run. Team clearly high meeting an opponent clearly generous (or both low),
  against the team's own usual. Nine of ten questions have fewer than 40 cases (shots 33 and 9, on target 22 and 9, corners 6 and 15, goals 9 and 12,
  fouls high 12) -> OPEN. Fouls low: 81 cases, 9.85 against the usual 9.55, z +0.8 -> NOT SHOWN. Nothing of this is on the site.
- Tests: frontend 209 passed, types, lint and build clean. Python not run again: only the new offline script was added.
- Next justified test: the same script unchanged when shots high has 40 cases, in the spring.

### 2026-12-26 - Walk through every page before publishing: model page 20.7 to 1.4 seconds, bet table readable on tablet and laptop

- Objective: find faults in the 31 unpublished commits before they go out.
- Status: VERIFIED locally against the local API, NOT published. Commit 32 on `nya-stats`. Read only, no database writes.
- Scenario: 36 addresses at 320, 768 and 1140 px (108 views): sideways scroll, tables wider than their box, missing headings, double ids, error
  texts, NaN/undefined, script errors. Afterwards 36 views again, and three phone views after the last correction.
- Found: no crash, no error text, no page that scrolls sideways. Four faults, all corrected:
  1. `/api/v1/model` took 20.7 s the first time: five counts of about 4 s each only to know that the list of model ids was complete.
     `_indexed_values` now asks for a value between two known ones, which the index answers at once; the total is `estimated_document_count`.
     Same five ids and 122,680 scores. 1.4 s after a restart of the API. The database was warm then, so the first call live is UNPROVEN.
  2. `/auto` ("Spel & resultat") needs 1,320 px but had 712 at a 1,140 px window: line, odds and result lay outside. At 768 px a bet was 350 px
     high with the numbers scattered. Now two lines a bet, by the room the table has (container query). Phones are unchanged.
  3. League tables, model tables and the team habits were 9 to 26 px too wide at 320 px.
  4. Two test databases lacked `estimated_document_count`.
- Changed: `read_api/service.py`, `habits.css`, `test_recent_matches.py`, `test_read_api.py`, `test_read_api_contracts.py`.
- Tests: Python 1,126 passed, frontend 204 passed, types, lint and build clean.
- Insight: ask an index for the gaps between known values instead of counting documents.
- Next justified test: time the first call of `/api/v1/model` live after publishing.

### 2026-12-26 - Unibet's lines in matches with a clear favourite

- Objective: do Unibet's team lines miss what a clear favourite gets more and less of?
- Status: VERIFIED locally, NOT published. Commit 31 on `nya-stats`. Read only, no database writes.
- Changed: `scripts/offline_v2/test_favourite_lines.py` (rule written before the run; the line averages were added after it and are no test),
  `test_team_lines.py` (`load` also gives count, line and odds), `Favourites.tsx` + test, `favourites.ts`, `beliefs.ts` (one more, 45), `habits.css`.
- Result, favourite's miss less opponent's, points, 95 % interval; in brackets the gap had Unibet not known the favourite:
  shots -1.7 [-13.6, +10.3] (+21.5) PRICED IN, 162 matches; shots on target -2.9 [-14.0, +8.2] (+18.8) PRICED IN, 168;
  corners -3.4 [-14.0, +7.3] (+12.8) OPEN, 168; yellow cards -6.9 [-17.5, +3.7] (-11.5) OPEN, 150; offsides +4.3 [-6.6, +15.2] (+6.3) OPEN, 155.
- Back of 100 kr, blind: favourite over shots 89.3 [75, 104], over on target 101.6 [87, 116], over corners 92.8 [79, 107], under cards 106.8
  [92, 122] (halves 121 and 93), over offsides 65.8 [51, 80]; opponent under corners 84.9 [71, 99], over cards 88.8 [74, 104]. No profit shown.
- Unibet's average line / what it was: favourite shots 17.7 / 17.7, opponent 10.7 / 11.0.
- Tests: Python 1,126 passed, frontend 204 passed, types, lint and build clean. Viewed at 320, 374 and 800 px, no sideways scroll.
- Insight: the favourite pattern is useful for understanding a match, not as a bet on shots.
- UNPROVEN: corners, cards and offsides. Historical returns, not forward evidence.
- Next justified test: the same script unchanged at about 400 favourite matches with lines. Do not search for sub-groups before that.

### 2026-12-26 - Clear favourites: what they get more and less of; even matches, weekdays and evenings

- Objective: find out whether the kind of match (even or not, weekday, evening) changes goals, shots, corners and yellow cards.
- Status: VERIFIED locally, NOT published. Commit 30 on `nya-stats`. No database writes.
- Changed: `scripts/offline_v2/measure_match_kinds.py`, `scripts/offline_v2/measure_favourite_counts.py` (rules written before each run),
  `frontend/src/domain/favourites.ts`, `components/Favourites.tsx` + test, `StatisticsPage.tsx` (`/statistik?visa=favoriter`),
  `ExpectedCounts.tsx`, `MatchHabits.tsx`, `beliefs.ts` (three more, 44), `habits.css`.
- Match kinds, both teams together, against what the two teams usually have: even against uneven shots +0.41 and corners -0.11 (NO), goals -0.25
  and cards +0.36 (OPEN). Weekday shots +0.38, corners -0.17 (NO), goals +0.14, cards -0.48 (OPEN). Evening shots +0.23, corners -0.19 (NO),
  goals -0.11, cards -0.30 (OPEN). No question reached TRUE. 1,892 matches read, 1,368 with a strength.
- Clear favourites (0.69 expected goals or more, 453 matches), favourite less opponent against the league at the same venue, 99 % interval:
  cards -0.47 [-0.66, -0.27], fouls -0.87 [-1.51, -0.23], corners +1.56 [+1.03, +2.12], shots +4.57 [+3.54, +5.63], on target +1.74
  [+1.31, +2.17]: TRUE. Offsides +0.15 [-0.13, +0.43]: NOT SHOWN, marked so on the page. Beyond the teams' own habits cards -0.33, corners
  +0.87 and shots +1.84 hold; fouls, on target and offsides do not.
- Caveat: the raw cards of favourites had been seen in the first script before the second was written; stated in the script.
- Tests: Python 1,126 passed (371 + 203 + 257 + 295), frontend 204 passed, types, lint and build clean. Viewed at 320, 374, 800 and 1140 px
  against the live API, no sideways scroll. First phone version hid the bar outside the edge and was rebuilt.
- Insight: how even a match is moves shots and corners between the teams, not the total.
- UNPROVEN: whether Unibet's odds miss any of this. Not compared with odds. Away favourites rest on 79 matches only.
- Next justified test: favourite cards and corners against Unibet's saved lines, rule first; weekday and evening cards again in spring.

### 2026-12-26 - Where a team shoots from

Status: `VERIFIED` locally. Not published. Nothing written to the database.

- `scripts/offline_v2/test_shot_places.py`, same gate as the other team habits (z 3 or more and the right sign before and after 2026-09-15), 2,251 team
  matches in seven leagues. A team's own shots: left z 4.2, right 4.9, close to goal 3.6, 22 m or further 5.1, distance 6.5, all `VERIFIED`; slope 0.20-0.35,
  so about a quarter of the difference to the league shows in the next match. Shots given away: far 3.9 and distance 3.8 hold; left 0.0, right 1.4 and
  close 1.0 are `REJECTED`. "Weak on one flank" is therefore not a tip.
- Team page: "Varifrån skotten kommer", the shots of the last ten matches on half a pitch, own or given away, with shares against the league
  (constants per league in `domain/team-shots.ts`). The side of shots given away is seen in the picture but never given as a number.
  Files: `read_team_shots` in `read_api/match_shots.py`, `read_api/recent.py`, `components/TeamShotMap.tsx`. At least five whole maps are needed.
- New belief: "Laget är svagt på ena kanten", no. 41 in all.
- Reads: the context of the team page took 0.2-0.5 s with ten matches of shots, about 13-16 kB more before packing.
- Checks: Python 1,126 passed, frontend 201 passed, types, lint and build clean. Looked at with the local API at 320, 800 and 1140 px, the belief at 374 px.
- Not proven: that Unibet's odds miss any of this. Not tested, no claim on the site.

### 2026-12-26 - How a played match went, shot by shot

Status: `VERIFIED` locally. Not published. Nothing written to the database.

- The match page of a finished match opens with "Så gick matchen": every shot on a pitch (size by xG, goals filled), xG over time, xG, shots, shots on
  target and shots in the box, red cards, the five biggest chances and on request every shot. Leagues without xG get the map and the goals.
  Files: `read_api/match_shots.py`, `domain/match-shots.ts`, `pages/match-detail/MatchShots.tsx`, `habits.css`, block `shots` in the match answer.
- Only a map with every goal of the final score is shown. Of the last 260 results 186 have one, 74 have no map, none was incomplete.
  Shots per team against the official count: 371 of 372 equal. On target without shots cleared off the line: 322 of 372. The extra read takes 0.06 s.
- Fault found: an own goal lies in the shot map as a goal of the team that gained, by a player of the other team. `build_team_habits` counted it as a
  shot, so an opponent could stand among a team's shooters. Left out now. A shot cleared off the line counts as on target, as in the official count.
  The site shows this after the next profile run. No code under `ev_model` or `training_exports` reads this block.
- `check_shooter_count.py` (gate: every tenth with 200 rows at most 3 points off, matches from 2026-09-15): on target worst 3.2 before, 2.4 now, `HOLDS`.
  A shot at all: worst 3.2 both before and now, said 83.5, came 86.7, 301 rows, `FAILED` by 0.2. The site says too little there, not too much.
  The rule and the gate were not touched.
- `REJECTED`, not on the site: `test_deserved.py`, the chance of a win from the shots of the match. 1,408 matches; when it said 89 % the team won 81 %,
  8.5 points off against 5 allowed. The first run counted own goals twice and lost 137 matches; corrected, same verdict.
- Not run: blind returns of over against under. 626 matches are too few, and Unibet sells no under on shots.
- Checks: Python 1,125 passed, frontend 199 passed, types, lint and build clean. Looked at with the local API at 320, 374, 800 and 1140 px: a match with
  an own goal, one with a red card, one without xG. No sideways scroll. A red card the source puts at minute -5 is left out (tested, not looked at again).
- Next test: the chance of a shot again when the top band has about 600 rows.

### 2026-12-26 - Two libraries less to download

Status: `VERIFIED` locally. Not published. No numbers on the pages changed.

- `recharts` was used for one picture, the 30 bars on the team page. They are drawn with plain elements now (`TeamLeagueComparisonChart.tsx`,
  `.team-bars` in `habits.css`): same bars, scale, colours and labels. The hover box is a plain title. Team page code 356 -> 12 kB (106 -> 4 kB packed).
- `motion` was used to lift one card two pixels under the mouse. One line of CSS does it, and only for those who have not asked for less motion.
  `domain/motion.ts` and its test are gone. The overview page is loaded when it is opened, like the others.
  Code every page loads: 472 -> 328 kB (150 -> 104 kB packed).
- Both are out of `package.json` and the lock file. `npm ci` in an empty folder installed 299 packages without them, and the build passed.
- Checks: frontend 195 passed (one test removed with its function), types and lint clean. Team page looked at before and after at 1530 px, and at
  1190 and 374 px; the overview at 330 px; the three new beliefs share the page with the others. No sideways scroll.
- Not proven: the gain in seconds on the live site.

### 2026-12-26 - Equalisers, goals before the break, and the missing shooter

Status: two read-only measurements run, rules written before the only run of each. Three beliefs added locally. Not published.

- New `scripts/offline_v2/measure_goal_timing.py`. Four numbers, z 3, two halves of the season (split 2026-09-15).
  - Equaliser up to minute 80, 346 in 296 matches against 2,388 other level moments: shots after it -0.02 [-0.59, +0.56] beyond the expected, `NO`.
    Goals after it -0.09 [-0.23, +0.04] z -1.4, `OPEN` by the rule since a loss of 0.2 goals is not ruled out; a gain above 0.04 is.
    The team that equalised won 30.1 %, drew 35.8 %, lost 34.1 %.
  - Goal from minute 41 to the break, 183 of 867 matches, same half-time score: goals after it -0.08 [-0.30, +0.14], shots +0.77 [-0.06, +1.59]. `OPEN`.
    The check that had to be large was: +1.74 shots before the break, z 5.1.
  - Most xG in the match: won 58.4 %, drew 22.9 %, lost 18.7 % of 1,409 matches. Described, not predicted: the xG holds the goals themselves.
- New `scripts/offline_v2/measure_missing_shooter.py`: `BLOCKED` on data. Being away is read as no trace in three matches in a row. Only 10 absences and
  38 matches, all after the split. Shots x 0.87, on target x 0.89, xG x 0.83, goals x 0.76, all `OPEN`; the shots interval could not even be
  drawn. Not on the site, and the rule is not loosened now that the number is seen.
- Next justified test: the missing shooter again with real lineups (saved from 2026-12-26), or at once if the player statistics are ever filled in, since
  they say who played. That needs the user's yes.
- Statistik > Stämmer det? has 40 beliefs. Checks: frontend 196 passed, types, lint and build clean. No Python product code changed.

### 2026-12-26 - A shorter match page on a phone

Status: `VERIFIED` locally, looked at during a live match. Not published.

- The page of Ipswich - Brentford was 13,919 px tall at 374 px width. It is 12,794 px now, with nothing taken away.
- The table of every time a bet was placed is folded on a phone behind "Lagt 3 gånger, odds 2,20–2,60" and open on wider screens. Bets on
  different lines say "på olika gränser", because an odds range over two lines would look like a price that had moved.
- "Utfall: Väntar" is gone from an open bet: the badge above already said it. A settled bet still shows what it became.
- Players who get cards take two lines each instead of four. "Senaste 5" is left out there, as the squares beside it show the same matches.
  Same list under Statistik, where the page is 3,641 px.
- Checks: frontend 196 passed (one new), types, lint and build clean. No Python changed. Looked at 340, 374 and 1140 px, no sideways scroll.

### 2026-12-26 - The match list on a phone, and what counts as one bet

Status: `VERIFIED` locally, looked at during live matches. Not published.

- On a phone a match took a row of 70 to 100 px with the crests above the names. Now the time stands first and the teams under each other, as on the
  start page: about 61 px a match. The page for 92 matches went from 8,975 to 7,440 px (at 374 and 390 px width). Same row on the league page.
- "6 spel" beside a match counted every time a bet was placed, by both models. Two bets placed three times each read as six, and Ipswich - Brentford
  read as nine while it had two. `read_schedule` now counts one bet for each statistic in a match, and the match page says "2 spel på papper, lagda 9
  gånger". The start page still counts only the open bets of model 218 shown beside it.
- "Väntar på resultat" is "Väntar" in the narrow row, in full elsewhere.
- Checks: Python 1,121 passed, frontend 195 passed (one new), types, lint and build clean. Looked at 320, 360, 390 and 760 px, no sideways scroll.
- Not proven: the new number on the live server. The local page read the published API, which still counts the old way.

### 2026-12-26 - After a double change there are more shots, but no more goals

Status: `VERIFIED` as description, cause and betting value `UNPROVEN`. Local, not published. Read only against the database.

- `scripts/offline_v2/measure_substitutions.py`, rules written before the only run: a team's first change of two players or more in the same minute,
  from the break to minute 75, injuries left out. 1,140 changes in 866 matches without a red card, seven leagues. The 15 minutes after, against what
  the minute, the score, both teams' strength, the shots in the 15 minutes before and earlier in the match, and the other team's change say.
- Own shots 2.41 against 2.23, x1.081 [1.037, 1.126] z 3.7. Shots against 2.12 against 2.28, x0.929 [0.889, 0.970] z -3.3. Both the same way before and
  after 15 September. Goals x1.02 [0.90, 1.15] and goals against x1.00 [0.89, 1.13]: no, by the rule written first.
- The check before the change: own shots x0.86, shots against x1.17. Coaches change when the team is under pressure, so without the shots before in
  the count the effect would have been mistaken. What a coach sees beyond shots is not in the numbers, hence no claim about cause.
- Page: "Efter dubbelbyte" under Statistik, Under matchen (`?visa=ledningar&fraga=byte`), and one new claim, 37 in all.
- Checks: frontend 194 passed (one new), types, lint and build clean. Looked at 340 and 1170 px. No Python product code changed.
- Next justified test: whether live shot odds move after a double change, if live odds are ever saved.

### 2026-12-26 - The waiting changes reviewed on real data; teams with the same number share the place

Status: `VERIFIED` offline on the real rows, nothing written. Local, not published.

- Built all 376 team profiles from the same 1,929 results and 516,643 numbers with the code on main (`84941ee`) and with the local code, and compared
  every field. Under `statistics`, the input to model 218, only `leagueRank` is added; every old value and `rank` is identical. No other number in
  `specials` changes, only places. The trainer reads no place from `specials`. The largest profile was 558 kB and became 587 kB, before the fix below.
- Fault found, also live today: a place was handed out in order even when two teams had exactly the same number. 16,411 of 89,682 places (18.3 %) are
  shared: corners 115 of 680, yellow cards 166 of 680. For habits (108 of 3,276) the order even changed from one build to the next, because it came
  from a Python set: 140 differences between two builds of the same data.
- Fix: `teamprofiles/places.py`, used for `leagueRank`, habits, the comparison and the specials. Equal numbers share the place, the next is counted
  from how many lie above. Habits also get `rankLow`, so two teams that share the last place are both "minst i ligan". `rank` under `statistics` is
  left as it is, it is model input.
- Two builds now give the same answer to the last character. The match page's rows for 3,122 pairs of teams in nine leagues can all be written as JSON;
  places are missing only for rare numbers (red cards, saved penalties, running distance).
- Checks: Python 1,121 passed (two new), frontend 193 passed, types, lint and build clean.
- Not proven: the answers on the server after a publish. The shared places show only after the profiles are rebuilt.

### 2026-12-26 - An unusual first half is hardly repeated after the break

Status: `VERIFIED` as description for eight of nine numbers, corners `UNPROVEN`. Local, not published. Read only against the database.

- `scripts/offline_v2/measure_half_carry.py`, rules written before the only run: both teams together, first half against what the two teams usually
  have (their other matches), and how much of the difference comes back in the second. 1,789 matches in nine leagues (fouls 1,777).
- Of each one more than normal before the break, so many more after it: shots +0.162 [0.110, 0.211] z 6.2, shots on goal +0.079 z 3.2, goal kicks +0.158
  z 6.4, throw-ins +0.155 z 6.3, fouls +0.182 z 7.4, tackles +0.112 z 4.3, offsides +0.095 z 4.0. All above 0 before and after 15 September.
  Corners +0.056 [0.010, 0.102] z 2.3, open. Yellow cards -0.035 [-0.099, 0.027], no.
- The fifth with most corners before the break: 8.26 against a normal 4.69, then 5.51 against 5.42. Shots 18.42 against 12.75, then 16.27 against 15.27.
- Insight: a live count should lean on what the teams usually do in a second half, not on doubling the first. Whether Unibet's live odds move too far
  is `UNPROVEN`: no live odds are stored.
- Page: "Efter paus" under Statistik, Under matchen (`?visa=ledningar&fraga=halvtid`), `HalfCarryTable`, `domain/half-carry.ts`; the choice of question is a
  list on a phone; one new claim, 36 in all.
- Checks: frontend 193 passed (one new), types, lint and build clean. Looked at 320, 360, 820 and 1160 px. No Python product code changed.
- Next justified test: corners again when about 1,000 more matches are in, same rules.

### 2026-12-26 - Walk through every page before a publish, and the team page's match list showed wins as losses

Status: `VERIFIED` locally against live data. Not published.

- Opened 34 addresses at 320, 390 and 1000 px: no sideways scroll, no broken numbers, no script errors. Two apparent faults came from the test setup
  (a missing team answered as if it existed) or from pages still loading.
- Fault, also on the published site: the list of matches at the foot of the team page wrote the home team's goals first without saying so. Coventry City-Aston Villa stood as
  0-6 on Villa's page while the list higher up said 6-0. New `components/PastGames.tsx`: own goals first, V/O/F, home or away, ten matches and the rest on request.
- Key numbers on a phone: whole match, first or second half is now a choice, 10 rows in place of 30. The team page went from 9,324 to 7,268 px at 375 px.
  The chart with 30 bars on wide screens is unchanged.
- Lineups: "Borta" for a missing player is now "Saknas", since the same word means away in the tables below.
- "Över 11,5" and numbers such as 1 232 no longer break over two lines; the table of when we bet fits 320 px.
- Checks: frontend 192 passed (three new), types, lint and build clean. No Python product code changed.
- Next justified test: after publishing, open the team page and compare the two match lists.

### 2026-12-26 - Waiting times on the published site, and showing a stored answer while a newer one is fetched

Status: `VERIFIED` in tests, `UNPROVEN` on Vercel until it is published. Local, not published. Read only against the database.

- Measured once per address on the live site, not in the edge cache / in it: model 21.4 s / 0.13, one match 4.9 / 0.18, league 2.2 / 0.17, system 1.4 / 0.14,
  dashboard 0.6 / 0.16, team 0.5 / 0.13, schedule 0.3 / 0.13, bets and plus 0.2 / 0.13. Habits was served from the cache both times, 0.24 s.
- Cause: a match was kept 2.5 minutes, so most visits to a match page waited for the whole answer to be built. The queries behind it are already run side by side.
  From this computer the same match took 2.2 s with 44 commands; no single query stands out. The model answer is slow because it counts scores (fixed in an earlier local commit).
- `read_api/http.py`: habits, teams, leagues and model may be served up to a day old while the edge fetches a new answer, matches and prices an hour,
  schedule, bets and plus 15 minutes, dashboard 10 minutes. System is unchanged at 30 seconds.
- New `frontend/src/data/freshness.ts`: when the edge says the answer was an old one (`x-vercel-cache: STALE`), the page shows it and asks again after 4 seconds,
  and once more after 25 if it is still old. Never more than two extra requests in a row.
- Vercel's documentation (cdn-cache, cache-control-headers, cache-status): the old answer is served while the new one is built, the limit is a year, answers are
  stored per region and per deployment, and rarely used ones can be thrown out early. The first visitor after a publish, or to a match nobody opened for an hour, still waits.
- Tests: three new for the page, one for the time limits. Python 1,119 passed, frontend 190 passed, types, lint and build clean.
- Next justified test: after publishing, open the same match twice ten minutes apart and check that the second answer is quick and is replaced within seconds.

### 2026-12-26 - Do teams come in types: late scorers, draw teams, second-half teams, giant killers, teams with many goals

Status: four types `REJECTED`, two `VERIFIED` to last. Local, not published. Read only against the database.

- `scripts/offline_v2/measure_team_types.py`, rules written before the first run: every other match of a team against the rest, home and away apart, league mean
  taken away, 20 matches or more. YES needs the whole interval above 0 and z 2.6, NO the whole interval below 0.3.
- NO: share of goals after minute 75, correlation +0.03 [-0.16, 0.21] (94 teams); the same conceded 0.00; second half minus first -0.17 [-0.33, -0.01]
  (102 teams); draws -0.03 [-0.21, 0.14] (125 teams); against the better half of the league +0.06 [-0.17, 0.29] (67 teams).
- YES: goals by both teams a match +0.33 [0.09, 0.51] z 3.7, but only +0.18 of +0.66 is left; shots by both +0.45 z 5.3, +1.4 of +2.9 is left.
- Run a second time only to print the leagues: 125 teams from six of the seven leagues with timed goals (not A-League) and Championship. No rule changed.
- Insight: do not build team statistics on when a team scores, on draws or on results against top teams. They would look telling and say nothing.
- Page: five claims under "Stämmer det?" with both halves in the figure (35 claims in all); the topic is now called "Lag och form".
- Checks: frontend 187 passed, types, lint and build clean; looked at 360 and 1150 px. No Python product code changed.
- Next justified test: none before the summer; the halves then hold twice as many matches.

### 2026-12-26 - Search for a team, a match or a league from every page

Status: `VERIFIED` locally with live data. Not published.

- Found: the 170 teams could only be reached through a match or a league; the search on /matcher filters matches only.
- `QuickSearch.tsx` in the header of every page, also with / and Ctrl+K. `domain/quick-search.ts`: every word must start a word in the name, accents do not
  matter, initials count (PSG). Shows up to 6 teams, 5 coming matches and 4 leagues; with nothing typed all nine leagues. Enter opens the first, arrows move.
- Uses the stored answers of /habits and /schedule, fetched when the search is opened. No new endpoint. /habits took 6.3 s on one call and /schedule 0.5 s today, so
  teams with a coming match are found first and a line says that the rest are on their way.
- The header stays on one line at the widths where it did before, except 1366 on the older pages, which had two lines before as well. The badge "Live" is
  hidden on the older pages between 1101 and 1500 px to make room.
- Checks: frontend 187 passed (3 new), types, lint and build clean; looked at 360, 560, 780 and 925 px; keys tried in the browser. No Python changed.
- Next justified test: none needed until it is live; then time the first /habits call.

### 2026-12-26 - What is lost on short and on long odds at Unibet

Status: `VERIFIED` as history. Not a forecast and no profit. Local, not published. Read only against the database.

- `scripts/offline_v2/test_odds_size.py`, rules written before the only run: last stored Unibet odds before kickoff (median 4.2 hours, 90 % within 35),
  626 matches from 29 July to 26 December 2026, every open side taken once. Return is the mean per match. The stopped match 16421065 is left out.
- Lost of 100, all kinds: 5.5 below 1.50, 5.6 at 1.50-2, 6.9 at 2-3, 13.4 at 3-5, 24.4 at 5 and up. Below 2.00 against 3.00 and up: +11.9 [6.4, 17.4], z 4.3,
  same sign in both halves: TRUE. Goals +14.5 z 3.1 TRUE, corners +11.4 z 3.3 TRUE. 1X2 +27.4 z 2.6 OPEN (322 matches), shots -2.3 z -0.5 OPEN.
- Profit rule (z 3 and plus in both halves): no cell of 24 passed. 1X2 below 1.50 gave 109.2 [99.4, 119.1] on 107 matches, which is within chance; not shown.
- Over on shots gave about 105 in the earlier half and 87 in the later: the July jump in counts (168, 350), not a rule for long odds.
- Agrees with research 168 for corners. New here: goals, and the size at 5 and up.
- Page: "Låga eller höga odds?" under Unibets avgift (`OddsSize.tsx`, `domain/odds-size.ts`), claim "Höga odds är sämre betalda än låga" (30 in all), link on the
  start page that lands on the section. First drawn as money back, where the bars looked alike; now money lost, the same measure as the fee table.
- Checks: frontend 184 passed (1 new), types, lint and build clean; looked at 360, 400 and 1140 px, no sideways scroll. No Python product code changed.
- Next justified test: 1X2 again when about 600 matches have both short and long odds.

### 2026-12-26 - A fault in one page no longer empties the site, bets that can still be placed first, shorter habits on a phone

Status: `VERIFIED` locally. Not published. The reload after a new version is `UNPROVEN` in a real publish; the limit of one a minute is tested.

- Found: nothing caught a fault in a page, so React removed the whole site and left an empty screen. Seen with a wrong address against the local test
  server, which hid the 404; the live site answers 404 and shows a message there, so that very case was not live.
- `PageGuard.tsx` shows a message in the page and keeps the menu; it is gone on the next page. Tried on the same address in the browser.
- `data/new-version.ts`: Vite's `vite:preloadError` reloads the page, at most once a minute. A tab left open during a publish asks for files that are
  gone, and `vercel.json` answers with index.html, which cannot be run as a script.
- `/spel`: matches still to come first, by day; those that have started last, under "Har börjat". Before, the page opened on matches already being played.
- Phone: habits are one name, the scale and a number on each side, 820 px high against about 1,430 before (two teams, ten habits). EV and result in the
  bet table stay on one line. The form table fits at 330 px. The kickoff date no longer squeezes the team names.
- Looked at 330, 360 and 390 px with live data: no sideways scroll, no table cut.
- Checks: frontend 183 passed (3 new), types, lint and build clean. No Python changed.
- Next justified test: keep a tab open on the live site during the next publish and go to a page not yet opened.

### 2026-12-26 - Which way Unibet's odds go during the last three days

Status: direction `VERIFIED` for shots on target, saves, goals and corners; everything local, not published. Not a profit: `UNPROVEN`.

- Script `scripts/offline_v2/test_odds_moves.py`, read only, rules written before the first numbers. 399 matches with a read at 60-84 and at 2-6 hours,
  382 with all four reads. Same line all the way. No stored reads between 6 and 30 hours, and the last read is not the closing price.
- Direction, change in the chance of over: shots on target +1.45 points [+0.90,+2.00] z 5.1 (odds -2.3 %), saves +1.40 z 5.5 (-2.4 %), one team's shots on
  target +0.99 and +1.25 (-1.4 and -2.0 %), goals +0.60 [+0.33,+0.87] z 4.4 (-1.0 %, under +1.4 %), corners -0.51 [-0.81,-0.22] z -3.4 (+1.2 %, under
  -0.9 %). None (interval within 0.5 points): 1X2, both teams to score, most corners.
- A move goes on: 1X2 slope +0.32 [+0.18,+0.46] z 4.4. Corners go back a little, -0.15 z -3.1. Saves: none.
- Changed after the first run, the rules not: the first try stopped on matches without a start time before any number was printed. Handicaps and bets on
  players were taken out, since one name holds many lines or players there, and the mean change of the odds was added.
- Weak spots: shots on target and saves are sold on one side only, so a growing fee cannot be told from a changed opinion there. The matches are the ones
  that have stored odds at both times. The drift is 1-2 % against a fee of 5.5 % on goals and 8 % on corners.
- Page: Statistik, "Spela tidigt?" (`visa=tidigt`), `WhenToBet.tsx`, `domain/when-to-bet.ts`, one more claim (29) and a link from the start page.
- Fault fixed: the grouped menu broke crookedly between 900 and 1140 px. Looked at 360, 925, 1140 and 1160 px, no sideways scroll.
- Checks: frontend 180 passed (1 new), types, lint and build clean. No Python product code changed; Python tests not rerun since the last entry.
- Next justified test: the same script in the spring, when shots (total) has 100 matches, and against the closing price where it is stored.

### 2026-12-26 - The statistics menu in four groups, and all matches on the team page

Status: `VERIFIED` locally. Not published. "Alla" on the team page is `UNPROVEN` live until the profiles are rebuilt; until then the page shows home
and away as before.

- Statistics: ten views in one block are now four named groups (Lag, Spelare, Matcher, Spel), all in sight. Three views have shorter or clearer
  names: Lag is Vanor, Kommande matcher is Kommande and Ledningar is Under matchen. The addresses are the same. `GroupedChoice` in `Choice.tsx`.
- Team page: "Alla" beside Hemma and Borta, chosen from the start when the profiles have it. The mean of the two venues, each from all matches of
  the team (`allMatchesContext`), against the teams in the league now. The match list below holds both. `read_team` sends `comparison`.
- Looked at with real Premier League numbers at 360, 560, 768 and 1300 px, no sideways scroll.
- Left as is: the standing 30-bar charts with slanted labels on wide screens, chosen by the owner on 2026-08-30. The labels still collide there.
- Checks: frontend 179 passed (2 new), types, lint and build clean. Python 365 + 202 + 256 + 295 = 1,118 passed.
- Next justified test: open a team page live after the next profile build and see that "Alla" is there.

### 2026-12-26 - A spell of shots does not lead to more goals

Status: `REJECTED` as a live signal for goals and for shots. Shown as a fact, not published. Against live odds `UNPROVEN`, they are not saved.

- `scripts/offline_v2/test_pressure_spells.py`, rules in the file before its only run. Minute 15, 25, 35, 55, 65 and 75, each team, 308 earlier and
  558 later matches without a red card. Expected from the minute, the score and the teams' strength.
- Goals: the last ten minutes made the forecast no better (z -0.97, with the shots earlier in the match too -0.90; 3 was needed). After three shots
  or more 17.0 % scored in the next ten minutes, expected 17.3 %, ratio 0.94 [0.82, 1.06], 1,308 moments. After none 14.2 %, expected 14.7 %.
- Shots: z +1.21 and +1.54, so not good enough either. After three or more 1.78 in the next ten minutes, expected 1.60, ratio 1.11 [1.06, 1.16]:
  a small rise that is there, but too small to help one forecast.
- By the rules in the file both are "no": z under 3 and the whole interval within 0.8 and 1.25. A smaller effect on goals is not ruled out.
- On the site: a fourth question under Statistik > Ledningar ("Efter tryck"), one more claim (28) and a link from the live count on the match page.
- Looked for first: which team gets the most was already rejected, so it was not run again.
- Checks: frontend 177 passed (1 new), types, lint and build clean, no sideways scroll at 360 and 920 px. No Python product code changed.
- Next justified test: the same with xG in the spell instead of shots, once there are about 400 new matches.

### 2026-12-26 - The match page compares teams on all their matches

Status: `VERIFIED` on later matches that it is closer, and locally with real numbers. Not published. On the live page `UNPROVEN` until the profiles
are rebuilt; until then the page shows the venue's matches and says so.

- `scripts/offline_v2/test_comparison_matches.py`, rules in the file before its only run. Squared error for a team's number in a match, 684 to 753
  matches from 2026-09-15 on: all matches of the team plus the level of the venue against the matches at the venue only. Better for all 19 numbers
  with the whole interval, worse for none. Shots -12.5 % [-15.5, -9.3], shots on target -9.8, corners -10.7, fouls -9.0, cards -7.4, offsides
  -11.8, xG -10.1, possession -14.9, goals -8.2 [-11.2, -4.9]. Before the split only 71 to 98 matches, not judged. Part of the gain is simply twice
  as many matches. It says nothing about odds.
- `_add_comparison` in `teamprofiles/service.py`: a new block `comparison` beside `statistics`, which is input to the trained model and is unchanged.
  Level and place among teams still in the league, so relegated teams no longer move the league average in the comparison either.
- `read_api/service.py` sends `allMatches` per row, null if any of the four numbers is missing, so that a row never mixes two ways to count.
  The match page uses it when it is there and explains it under the table. Team pages still show home and away apart.
- Read-only build on 249 Premier League matches: 46 profiles, 20 teams with a place, three relegated without. Written nowhere.
- Checks: Python 365 + 202 + 256 + 295 = 1,118 passed, frontend 176 passed, types, lint and build clean, no sideways scroll at 360 and 920 px.
- Next justified test: read a live match page after the next profile build and see that `allMatches` is filled.

### 2026-12-26 - bet365's shots, shots on target and corners without OddsPapi: published, first live run read back

### 2026-12-26 - Home strength, lunch matches, breaks and top matches

Status: strong at home `REJECTED` as a team trait. Lunch, after a break and top matches `UNPROVEN`. Not published.

- `scripts/offline_v2/measure_match_beliefs.py`, read only, 1,891 matches. Rules in the file before the numbers, with one change: the home test was
  first written as before and after 2026-09-15, but only 13 teams had enough matches before. It printed no result, so it was rewritten as two halves
  of each team's matches (every other one). The other three tests had already been printed and were not changed.
- Strong at home, 113 teams with at least 10 home and 10 away matches: the halves agree +0.01 [-0.20, +0.21] on goals and -0.02 [-0.20, +0.14] on
  shots. The quarter that looked strongest in one half was +0.51 goals above the league's home edge there and +0.00 in the other. Home itself is
  worth about +0.36 goals. The interval is over teams; the two halves share the same season.
- Goals against the average of the league: before 14:00 local time +0.12 [-0.17, +0.42], 109 matches; neither team played a league match for 12 days
  +0.02 [-0.21, +0.27], 226 matches; both teams in the best quarter +0.10 [-0.46, +0.70], 48 matches. Shots and corners the same, all intervals hold 0.
  Cup and national team matches are not in our data, so "a break" means league matches only.
- On the site: three more claims (27 in all), top matches left out as too few. The match page's team statistics (home team from home matches, away
  team from away matches) and the goal shares now say that a team's own home or away difference did not hold.
- Checks: frontend 175 passed, types, lint and build clean, no sideways scroll at 360 px on the claims and the match page.
- Next justified test: whether the match page's comparison forecasts better from all matches of a team than from only home or only away matches.

### 2026-12-26 - Which bets on the same match go in together

Status: `VERIFIED` as a description on later matches. Against odds: `UNPROVEN`, Unibet's prices for combined bets are not saved. Not published.

- `scripts/offline_v2/test_bets_together.py`, rules in the file written before its only run. 28 pairs. Expected numbers from earlier matches only, so a
  strong team is already in the chances. Factor = both in / product of the chances, from 202 matches before 2026-09-15, tested on up to 893 later ones.
- Together (factor before -> after): target + opponent's saves 1.73 -> 1.75, shots + target 1.38 -> 1.49, target + goals 1.31 -> 1.42, target + win
  1.37 -> 1.38, shots + corners 1.36 -> 1.37, match target + over 2.5 1.30 -> 1.31, match shots + corners 1.22 -> 1.26, target + corners 1.16 -> 1.25,
  match fouls + cards 1.22 -> 1.25, both teams' cards 1.08 -> 1.17, shots + win 1.06 -> 1.11. The last two barely passed (lower limit about 0) and
  with 28 pairs one or two may be chance. The page says so.
- Against: both teams' shots 0.82 -> 0.79, both teams' corners 0.99 -> 0.81.
- No connection: corners with goals, win and cards, cards with over 2.5 and with shots, offsides with shots. Nine pairs OPEN and not shown.
- New view Statistik > Kombinera spel with fair odds for two bets at 2.00 each, link on the start page, one more claim (24). Frozen numbers in
  `frontend/src/domain/bets-together.ts`.
- Checks: frontend 175 passed (1 new), types, lint and build clean, no sideways scroll at 330 to 1366 px. Python product code unchanged since the
  1,116 passed after the rebase onto `05918e1`.
- Next justified test: save Unibet's bet builder prices, if the source has them, and compare with the factors.

### 2026-12-26 - bet365's shots, shots on target and corners without OddsPapi: built, not published

**Objective.** Read bet365 through BetsAPI for matches paired with our own fixtures, so that the copy of 218 gets decisions although OddsPapi has
no calls left, inside the free 24 calls a day. Find why the job's schedule does not fire.

**Status.** VERIFIED for the collection and the new trigger in one live run, PARTIAL for the rest under Unproven. Published to main as `05918e1` at
14:27 UTC after the owner's approval. No job was started by hand.

**Changed.**
- `src/ullebets_v2/odds/other_books.py`: bet365's own list per league gives its match number (eight leagues; Brazil had no matches, so its number is
  unknown). One reading 18 to 36 hours before kickoff, one more 10 to 150 minutes before when there is a bet on shots on target. The number is stored
  in the links. OddsPapi is no longer needed for either.
- Which matches are read when the calls do not reach all: the order of sha256(match_key). This replaces "earliest kickoff first, only through
  OddsPapi" and was written down with 0 decisions stored (checked 12:28 UTC). The copy's rules, its gate at 300, 600 and 1,000 matches and 218 are unchanged.
- `other_books_format.py`: corners from the same bet365 answer, and three team names (CD Alaves, Hamburg, PSG).
- Betfair: a price up to five hours old is used again beside bet365, and nine calls a day are kept for the last hours before kickoff.
- Pinnacle: at least 110 minutes between calls, unless a match starts within 150 minutes.
- `collect-other-books.yml`: also runs when the odds job has finished on main. The cron is kept.

**Fault found in the published code.** BetsAPI names its limit `x-ratelimit-rate-limitation-*`. The code read only `x-ratelimit-requests-*`, so bet365
would have stopped after one call a day even with OddsPapi working. Never seen live, since no bet365 call has been made in production.

**BetsAPI's hourly limit.** Not in the headers. Ten calls at 11:15 to 11:20 UTC stopped the eleventh; at 12:27 five were taken and the sixth refused.
Both fit ten an hour with the hour before counted in proportion. That is a reading of two refusals, not the provider's word. The code stops at nine.

**Tested.**
- `pytest -q` over all 188 files of `tests/v2` in four parts: 269 + 296 + 227 + 269 = 1,061 passed. On the finished commit, built on main `6d11760`: 1,087 passed.
- Live dry run 12:27 UTC, writes blocked: 44 matches paired (Premier League 23, Championship 10, A-League 11), no wrong team. Five matches were
  18 to 36 hours away; two were read before the hourly refusal, both Premier League, both with shots, shots on target and corners.
  The copy would have made 6 decisions (2 matches, 3 statistics), 2 with a bet; 218 had 2 bets at the same moment. Goals from Pinnacle and Betfair.
- Two single calls at 12:46 UTC, not stored: Adelaide-Central Coast (A-League, the day before) and one Championship match (two hours before) both had
  shots, shots on target and corners for the match and both teams. So all three leagues bet365 has listed have been seen with all three statistics.
  18 of 24 calls were left after the sixth answer: a refused call does not count against the day.
- 60 days of real kickoffs through the real `collect()` with invented answers and the measured limits. "After the odds job" repeats its real
  finish times 20 to 26 December without the runs github-actions[bot] started (16.3 a day, 80 minutes apart as a median, 171 at most):

| Code and schedule | Betfair late | Betfair left a month | Pinnacle left a month | bet365 day before | bet365 late, with a bet |
|---|---|---|---|---|---|
| Published, every second hour | 97.9 % | 69, 56 | 190, 190 | 0 % | 0 |
| This, every second hour | 99.0 % | 58, 50 | 190, 190 | 70 % | 185 of 189 |
| This, after the odds job | 98.9 % | 49, 40 | 242, 238 | 71 % | 182 of 189 |
| This, after every run of the odds job | 99.4 % | 41, 31 | 185, 182 | 72 % | 181 of 189 |

  Betfair the day before is 100 % in all. Every four hours only 49 % get a late Betfair price. The price paid for the late ones: 243 of 400 bet365
  readings have a Betfair price beside them that is under six hours old, against 376 without the nine kept calls. All 400 have Pinnacle's.

**Why the schedule does not fire.** The cron line is right and the workflow is active. GitHub starts few scheduled runs in this repository: the hourly
odds job got 3 to 7 a day in October and November. Most of its runs now are started from the owner's account, in the pattern of the installed
`guard_schedules.py`, and some by github-actions[bot] (25 of 130 since 20 December). `collect-other-books.yml` is not in the guard's list. Where the installed guard
runs is not confirmed; it is not on this computer.

**Insight.** A run started by github-actions[bot] does not set off `workflow_run` here: 0 of 3 for the closing watch, against 99 of 99 for runs started
by the owner's account or by schedule. GitHub's documentation says `workflow_run` fires whatever the outcome, so a failed run or a dry run of the odds job
starts this one too. That does no harm: it uses nothing of the odds job but the time, and `inputs` is empty, so `dry_run` is false.

**First live run.** Run 51962171473, 26 December 14:36:27 UTC, success, started by `workflow_run` two seconds after the odds job had finished. Read back
from the database: bet365 numbers for 44 matches (Premier League 23, A-League 11, Championship 10), bet365 readings of 4 matches (Premier League 3,
A-League 1), all with shots, shots on target and corners. Late Betfair prices for 14 matches, Pinnacle for 50. No call was refused. Calls left: bet365 10
of 24 today, Betfair 214. The copy stored its first 11 decisions (4 on corners, 4 on shots on target, 3 on shots), 3 of them bets; 218 had 3 bets at
the same moment, 2 of them the same bet. Goals came from Pinnacle and Betfair in 9 and from Pinnacle alone in 2. No result exists yet.

**Unproven.** That the trigger keeps firing over days. A late bet365 reading, none has been made yet. The hourly rule beyond two refusals. bet365's lists for La Liga,
Serie A, Bundesliga, Ligue 1 and Eredivisie paired with live matches (the teams' names are checked). Whether the copy is better than 218.

**Next.** Nothing to change. Read `report_other_books.py` when the first matches are settled; the copy is judged at 300, 600 and 1,000 matches, not before.

### 2026-12-26 - Places in the league counted relegated teams, shots missing from the comparison, faults on the older pages

Status: `VERIFIED` locally against live answers, except the new places on the page: `UNPROVEN` until the profiles are rebuilt. Not published.

- Fault: `rank` in the team profiles is taken among every team that has a profile, relegated ones too, so Leeds stood at #22 of 20.
  Read-only check, corners at home, teams with a wrong place: Premier League 16 of 20, Bundesliga 15 of 18, Serie A 9 of 20, Brasileirao 8 of 20,
  La Liga 6 of 20, Ligue 1, Championship and A-League 2 each, Eredivisie 0. At most four places off.
- Fix: new field `leagueRank` among the teams that played in the last 45 days (`teamprofiles/service.py`); the read API shows it and falls back to
  `rank` for older profiles. `rank` is unchanged because `training_exports` feeds it to the trained model. The places for tempo and first
  goal are not model input and are now counted among current teams only. Needs a profile run before it shows.
- NOT changed: the league average on the match page still includes relegated teams.
- Fault: the comparison on the match page looked for `totalShotsOnGoal`, a name the data does not have, so the row for shots was never shown.
- On a phone the comparison hid its bars but kept their legend, so for and against could not be told apart. Each line now has its label. Even decimals.
- Odds tab: heading. Older pages: cut "Rankingpoäng", a list wider than the screen, names under the arrow, calendar icon for the day's matches.
- Checks: Python 356+202+255+295 = 1,108 passed (2 new), frontend 174 passed, types, lint and build clean, no sideways scroll at 330 to 1366 px on seven pages.

### 2026-12-26 - Free kick takers against the lineup, and three numbers per team on a phone

Status: `VERIFIED` locally in the browser against live answers. Not published.

- Fault in the unpublished "Frisparkar och straffar": it named A. Stach for Leeds while the lineup on the same page had the player as missing. The players
  now carry the same note as the shooters (startar, på bänken, borta), and a name that will not play is struck out.
- Team table under Statistik at 640 px and narrower: narrow names and wrapped headings show three numbers per team instead of one, and a light
  edge on the right tells that there is more to drag into view.
- Looked through on a phone without other faults: match page (top, form, goals, shooters), league page, statistics for teams, model page (top).
- The league table was stored today while matches were being played and holds those matches as they stood then. The nightly job replaces it.
- Checks: frontend 174 passed (2 new), types, lint and build clean, no sideways scroll at 330 to 1366 px on eight pages. Python unchanged.

### 2026-12-26 - Matches being played on the start and team page, and shorter filters on a phone

Status: `VERIFIED` locally in the browser against live answers. Not published.

- Team page: the match being played was in neither list (Leeds, away to Aston Villa, 13:30 today). It is kept under "Nästa matcher" for a day after
  kick-off, marked "Pågår" or "Väntar på resultat". An old match without a result still stays out.
- Start page: a match that has begun says "Pågår" as on the match list. Before the first compared CLV tip, the empty figures and
  columns are left out and only the test on old matches is shown, named as such.
- Bets page at 640 px and narrower: the time, type and odds filters are lists (`ChoiceOrList`). The first match starts at 560 px instead of about 648 px
  at 360 px width. The buttons remain on wider screens.
- Checks: frontend 172 passed (3 new), types, lint and build clean, no sideways scroll at 330 to 1366 px on the three pages. Python unchanged.

### 2026-12-26 - Four more beliefs measured, and a choice of subject on "Stämmer det?"

Status: early goal `VERIFIED`; 0-0 at half-time `VERIFIED` as no clear difference; after a heavy loss or win `UNPROVEN`. Built locally, not published.

- `scripts/offline_v2/measure_more_beliefs.py`, written before the only run. Goals after minute 15: 2.67 after a goal in the first 15 minutes (468 matches),
  2.43 at 0-0 (1,019), +0.23 [0.06, 0.41]. Goals after the break: 1.55 at 0-0 (427), else 1.65 (1,060), -0.11 [-0.25, 0.03]; none in 22.5 %, two or more in 47.1 %.
- Match after a loss by three or more: 0.00 goals beyond normal [-0.20, 0.20], 286 matches; minus the match before +0.19 [-0.09, 0.47]. After a win by
  three or more -0.03 [-0.22, 0.17], 294 matches; minus the match before -0.09 [-0.37, 0.18]. The rule gives no verdict, so a fourth
  one was added: "Går inte att säga".
- The page has 23 claims in four subjects, chosen in the menu and kept in the address (`amne=`).
- Goalkeeper saves were considered again: already `REJECTED` (see "Tackles, throw-ins and goal kicks to expect"), not rerun.
- Checks: frontend 169 passed, types, lint and build clean; one style line for the width of the menu was changed after that and seen in the browser.
  No sideways scroll at 330 to 1366 px. Python product code unchanged.
- Next justified test: the heavy losses again in the spring, with about twice as many matches.

### 2026-12-26 - Who takes the free kicks and the penalties

Status: free kicks `VERIFIED` against the rule; penalty taker as a forecast `FAILED`, shown as history only. Built locally, not published,
team profiles not rebuilt, nothing written to the database.

- `scripts/offline_v2/test_set_takers.py`, rules written before the only run, matches from 2026-09-15: the player with most of the team's last ten
  shots straight from free kicks took 134 of the next 277 = 48.4 % [41.3, 56.3], before the split 44.8 % of 125. Passed (lower end at least a third).
  The last penalty taker took 69 of the next 150 = 46.0 % [36.1, 56.1], before 53.3 % of 90. Failed (lower end at least 50 %).
- Left out after the split because nobody was known or the player had no shot in the last three matches: 270 free kicks and 59 penalties. The shares hold
  only for teams where a taker is shown.
- Shot maps and incidents hold the same 421 penalties, with no difference in any of 1,537 matches.
- Profile: `takers` in `teamprofiles/habits.py`, left out when the last shot maps are missing. Pages: `SetTakers.tsx` under Skyttar on match and team
  page; claim 19, "Den som slog förra straffen slår nästa" (partly, 46 %).
- In memory on real matches: free kick taker for 80 teams and penalties for 115, none in Championship and Eredivisie (no shot maps).
- Checks: Python 355 + 202 + 254 + 295 = 1,106 passed, frontend 169 passed, types, lint and build clean. No sideways scroll at 330 to 1366 px.
- Unproven: whether knowing the free kick taker helps a bet on that player. Not tested against odds.
- Next justified test: the same script in the spring, when about twice as many penalties exist.

### 2026-12-26 - Added time per league and three claims on the pages

Status: `VERIFIED` locally in the browser against live answers. Not published.

- "Tilläggstid" under Statistik, Ligor (`AddedTime.tsx`, frozen numbers in `domain/added-time.ts` from `measure_added_time.py`): minutes after 90
  since 15 September, before that, and before the break, for seven leagues. From 6.0 in Brasileirao to 3.6 in the Bundesliga, which had 5.1 before.
- Three claims under "Stämmer det?", 18 in all: close matches get more added time (true), a penalty is as good as a goal (partly, 77 %),
  substitutes shoot more than starters (true, 27 %). What gave no verdict or failed is said as such or left out.
- Checks: frontend 169 passed, types, lint and build clean. A first run had two timeouts at 5 s on the team page, not touched here; both files
  passed alone and in the second whole run. No sideways scroll at 330 to 1366 px. The notes were indented 16 px too far, fixed. Python unchanged.
- Next justified test: the same script in the spring, to see if the shorter added time in the Bundesliga stays.

### 2026-12-26 - Published to 6d11760, league tables stored, team profiles rebuilt

Status: `VERIFIED` live. A fix for the slow model page is local, not published. Added time, penalties and substitutes are measured, not shown.

- Published after the user's choice "Publicera med tabeller": 27 commits, `3949f76..6d11760`. Vercel reported success. The 404 matches in Championship
  and Eredivisie were not filled, so the input of model 218 is unchanged.
- `refresh_league_tables.py` with writes: nine leagues, 12 to 24 teams each, none failed. Profile run 51957480593 (`profiles_only=true`,
  `dry_run=false`): success at 13:58 UTC.
- Live answers in six leagues with matches: table, place and goal shares there. Nine pages at 360 px load without an error or sideways scroll.
- `FAILED` once: `/api/v1/model` gave 504 after 30.2 s on the first call, then 18.7 s, then 0.13 s from the cache. Cause: a sorted search for the
  next model id made the database read and sort every remaining score document, 0.2 to 1.3 s a step when they are in memory. `_indexed_values` now
  asks for one id at a time without sorting and stops when the counts add up to 121,600. Same answer as live.
- The fix locally: 0.9 to 1.5 s with new connections, but 15.3 and 5.1 s in the first two calls while the tests ran. So a cold first call may still
  be slow, `UNPROVEN` on Vercel. Match pages live: first calls 0.5 to 4.4 s.
- `scripts/offline_v2/measure_added_time.py`, rules written before the only run, 1,487 matches (1,407 with added time), split 15 September:
  close matches (level or one goal) get 0.66 [0.48, 0.83] minutes more than others, true. Penalties: 0.278 a match, 77.2 % scored, same in
  both periods. Substitutes shoot 1.27 [1.25, 1.30] times their share of the players on the pitch, goals 1.27 [1.20, 1.35]; they are often forwards.
  Home team chasing gets +0.16 [-0.07, 0.40] minutes, no verdict. Teams with many earlier penalties 1.26 [0.88, 1.81], no verdict.
  Forecast of added time from the second half `FAILED`: z 6.18 but the fifths are up to 0.65 minutes too high, limit 0.35.
- Checks: Python 355 + 202 + 253 + 295 = 1,105 passed in the end; one test failed first because its fake database did not know `$nin`.
- Next justified test: publish the fix and time the first call of `/api/v1/model`.

### 2026-12-26 - Goal shares per team, a comparison with competitors, and a faster match page

Status: goal shares as a forecast `REJECTED`; shown as what has happened, `VERIFIED` locally against live data. Read speed `VERIFIED` locally,
`UNPROVEN` on Vercel. Competitor comparison `PARTIAL`. Not published. Read only.

- `scripts/offline_v2/test_goal_shares.py`, rule written before the only run (z at least 3 against the league share), 1,891 matches, 969 of them
  after 15 September. All failed: over 1.5 z -0.88, over 2.5 z 1.80, over 3.5 z 1.54, both teams score z -1.30, clean sheet home z 2.31, away
  z 1.58. Where earlier matches spoke for 69 % both teams scoring it became 61 %, where they spoke for 48 % it became 57 %.
- `read_season_goals` in `read_api/recent.py`: over 1.5, 2.5 and 3.5, both score, clean sheet and no goal, for all, home and away matches of the
  season (`season_id`), beside the league. Stopped matches are left out, fewer than five matches give nothing. Takes 0.06 to 0.16 s.
- Pages: "Mål i matcherna" on the match and team page (`GoalShares.tsx`) with the test result in plain words, "Mål" in the team menu, claim 15
  under "Stämmer det?". Match and team page gave the same numbers in five of six leagues; the sixth differed only by the match itself, played today.
- Found while timing: the first read of a match with forecasts was slow, one took 19.3 s locally (limit on Vercel 30 s), 0.9 s when read again.
  One cause: `formula_results` was asked by match and read some 7,000 to 9,600 rows for 400 to 550. Now asked by `observation_key`. On seven matches
  not read before: by match first 1.75 and 3.51 s and once 0.14, by key first 0.53 to 1.1 s. Same rows in all seven. `market_snapshots` now
  fetches the nine fields used.
- The whole answer compared with the version before on five matches: equal in every field. Against live: 12 matches, forecasts equal, odds equal
  up to rounding in the fifteenth decimal. The rest of the 19 s is not explained, so a cold read can still be slow.
- Competitors whose pages could be read: FootyMetrics, Football Stat Sheets, StatPair, Corner-Stats. Refused: StatsBet, BettingStats, OddAlerts and
  earlier FootyStats, WhoScored, SoccerSTATS, FBref, WinDrawWin. We lack referee averages (`BLOCKED`, few names stored), fouls and tackles per
  player (not finished), odds from many bookmakers and alerts. Not stated on the pages read: statistics by score, a published record with
  closing line value, tests of what foretells. "Not stated" is not "missing"; nothing shows that this site is the best.
- Checks: Python 355 + 202 + 253 + 295 = 1,105 passed, frontend 169 passed, types, lint and build clean. Seen at 360 and 1366 px, no sideways scroll
  or cut table at 330 to 1366. The table was cut on a phone at first, fixed; so was a team menu in two uneven rows at 340.
- Next justified test: time cold match pages on Vercel after publishing.

### 2026-12-26 - Cards by score and by time, and what is left of a match

Status: descriptions `VERIFIED` on stored matches, the views locally in the browser. Not published. Read only. Value against live odds
`UNPROVEN`: we store no live odds.

- `scripts/offline_v2/measure_card_state.py`, 1,206 matches without a red card, 4,652 cards, rules written before the only run. Cards
  against the teams' own averages and the clock: trailing 0.976 [0.932, 1.023], level 0.999, leading 0.996. Ten percent more when trailing
  is ruled out, so the claim is shown as false. This agrees with the rejected live card rule.
- Time: 34.1 % of the cards from minute 76 on, 2.05 [1.97, 2.14] times an even spread, 14 % in the first half hour. Same before and after
  15 September.
- Seen but not in the rule, so not shown: one goal up 1.099 [1.032, 1.169], two or more up 0.826, two or more down 0.889. Needs new matches.
- 51 cards have a minute below zero, given before or after the match. They count in the totals but in no score or quarter.
- `scripts/offline_v2/measure_remaining.py`: share left at 15, 30, 45, 60 and 75 minutes. Goals 87, 74, 56, 40, 24 %; shots 87, 73, 55, 38, 23;
  shots on goal 88, 73, 55, 38, 23; cards 95, 86, 67, 53, 35. At half time corners 54, fouls 53, throw-ins 50. Rule: at most 3 points between
  matches before and after 15 September; the largest was 2.0. A first start stopped on a type error before any number was printed.
- Offsides (50 %) passed but are left out: matches without an offside are missing, so the mean is too high.
- Pages: "Kvar av matchen" as a third choice under Ledningar (`Leads.tsx`, `LEFT` in `leads.ts`, address `fraga=kvar`), and claims 13 and
  14 under "Stämmer det?".
- Checks: frontend 169 passed, types, lint and build clean. Seen at 360 and 1366 px, no sideways scroll at 340 to 1366. Bars on a phone had
  different lengths per row, fixed. Python tests not rerun, only scripts are new.
- Next justified test: cards when one goal up, with the same script and the rule "interval above 1", on matches played after today.

### 2026-12-26 - Even rows in every menu on a phone

Status: `VERIFIED` locally in the browser. Not published.

- Menus used to break wherever the words ended, often with one word left on the last row. Now: nine choices 3+3+3 up to 860 px and
  one row above, eight 4+4, three or four on one row with long names on two lines (`bets.css`, up to 620 px). The match page menu is
  4+4 up to 419 px when it has eight parts (`match-detail.css`).
- Jumps on the match page land 12 px below the menu for all eight parts at 360 px. The extra room is now only given when the menu
  really has two rows; seven parts fit on one row down to 340 px.
- "Alla plus-spel" on the bets page has a hyphen that does not break.
- Measured in frames on 14 addresses at 340, 360, 412 and 620 px, before the rule for four and eight choices; after it on four bets
  views, the statistics page and a match page at 330 to 620 px. No sideways scroll, no cut-off names.
- Checks: frontend 168 passed, types, lint and build clean. All Python tests run again on the whole branch: 354 + 202 + 253 + 295 =
  1,104 passed.
- Next justified step: the owner's yes to publish, then the same look on the live site.

### 2026-12-26 - Shots when trailing are worse, shots when leading are better

Status: the league-wide effect `VERIFIED` on stored matches, the views locally in the browser. Not published. Read only.

- `scripts/offline_v2/measure_state_quality.py`, 1,138 matches without a red card, 31,060 shots without penalties. Compared with the teams'
  own averages and the clock. Rule written before the only run: the 95 % interval leaves out no difference and matches before and after
  15 September fall on the same side.
- xG per shot: trailing 0.904 [0.881, 0.931], level 0.974 [0.951, 0.997], leading 1.135 [1.102, 1.170]. All three passed.
- xG in total: trailing 1.037 [0.999, 1.079] and level 1.020, no clear difference; leading 0.921 [0.884, 0.957], passed.
- Goals against the xG of the same shots: trailing 0.873 and level 0.913 passed, leading 1.036 did not. Not shown: the goals are also
  fewer than the xG over all states together, so the level is not only about the score.
- Insight: a trailing team's extra shots are worth little more in goals. A team's own habit here was not tried; xG per shot as a team
  habit was already `REJECTED` on 2026-12-25.
- Match page: "Hur bra är skotten?" under the shots by score (`ShotTempo.tsx`). Statistics page: a twelfth claim under "Stämmer det?".
- Also fixed there: the heading "Skott per 10 min" was squeezed to three lines on a phone, and two kinds of minus signs were used.
- Checks: frontend 168 passed, types, lint and build clean. Match page seen at 360 and 1366 px, no overflow. Python tests not rerun,
  only a script is new.
- Next justified test: whether shots so far, weighed by the score they came in, improve the live 1X2 chance. New gate needed.

### 2026-12-26 - The next goal in one match rejected, and new pages start at the top

Status: chance of the next goal per match `REJECTED`. The page fixes `VERIFIED` locally in the browser. Not published. Read only.

- `scripts/offline_v2/test_next_goal.py`: no more goal from all teams at that minute, who scores from the teams' earlier goals and xG.
  Gate written before the only run: z >= 3 against the all-teams table and every tenth with 150 rows at most 5 points off.
  632 earlier and 558 later matches. `FAILED`: z 5.52, but forecasts around 63.3 % came true 72.2 % of the time (363 rows), 8.9 points
  off. The limit was not moved and nothing is shown per match. The same later matches were used for the live 1X2 test.
- The text under "Nästa mål" in the entry below sent the reader to Räkna live, which does not answer that question. It now says that a
  chance per match was tried and failed. Räkna live links to the table at the closest minute; minute and question are in the address.
- `FAILED`, then fixed: the site never reset the scroll. From a league page to a team already fetched, the team page opened 1,980 px down.
  No scroll handling was found in the published `AppShell.tsx` either; the site itself was not tried. `ScrollToTop.tsx`: new pages start
  at the top, back keeps its place (1,980 px both times), filters and tabs do not move the page.
- Links in small notes looked like plain text. They now have the brand colour and a line.
- Checks: frontend 168 passed, types, lint and build clean. Seen at 360 px. Python tests not rerun, only a script is new.
- Next justified test: the same next goal gate unchanged on at least 300 new matches.

### 2026-12-26 - Who scores the next goal, from each score and minute

Status: the shares `VERIFIED` as stable between earlier and later matches, and the view locally in the browser. Not published. Read only.

- `scripts/offline_v2/measure_next_goal.py`, 1,486 matches in seven leagues, all teams together, red cards included. Gate written before
  the only run: shares before and after 15 September, cells with at least 80 matches on both sides, at most one in ten over two standard
  errors and none over three. `PASSED`: 54 shares, none over two, largest 1.91 (75 minutes, level, away team).
- Level at half time: home 43 %, no more goal 20 %, away 37 % of 594. Level at minute 75: 26 / 50 / 24 % of 406.
- At half time no more goal is 19 to 22 % whatever the score. Two up scores next more often than the team behind: 51 against 29 % at home,
  43 against 35 % away. Stronger teams lead more often, so this does not say that a lead helps.
- Statistics page, tab "Ledningar": a choice between "Så slutar matchen" and "Nästa mål" (`leads.ts`, `Leads.tsx`). Scores with fewer
  than 80 matches are left out as before. In 26 of 7,430 cases both teams scored in the same minute and the order is unclear.
- Checked before building: corners after the break by half-time score are already on the match page, so not built again.
- Checks: frontend 166 passed, types and lint clean. Seen at 360 and 1366 px, no overflow. Python tests not rerun, only a script is new.
- `UNPROVEN`: any value against live odds. None are stored.
- Next justified test: whether the live calculator's own goal rates give the same shares for the next goal.

### 2026-12-26 - A jump menu on the team page, and whole words in its charts on a phone

Status: `VERIFIED` locally in the browser and by tests. Not published. No data or model change.

- The team page was 8,578 px long on a 360 px phone with no way to jump. It now has the match page's menu (`SectionNav`) below the
  matches: Sticker ut, Skyttar, Kort, Vanor, Form, Nyckeltal. Parts without data get no button. Files: `TeamPage.tsx`,
  `TeamLeagueComparisonChart.tsx`, `match-detail.css`, `shell-hardening.css`, a test in `step2-drilldowns.test.tsx`.
- In the comparison charts on a phone "Skott på mål 2:a halvlek" was cut off and so was the bottom of the g in "Tacklingar". Both whole now.
- On the match page the menu took two rows just above 520 px and a jump stopped too high at 346 to 419 px. Both fixed. The frame drawn
  around the part jumped to is gone.
- Checked: jumps on two team pages and one match page at 340 to 1366 px end 8 to 12 px below the menu, except on the team page at
  340 px, where the gap was up to 52 px; its limit was then moved from 349 to 329 px and not measured again. No overflow.
- Checks: frontend 165 passed, types, lint and build clean. Python not rerun, nothing changed there.
- Left as is: the standing 30-bar charts with slanted labels on wide screens, chosen on 2026-08-30.
- Next justified test: after publishing, the same jumps on the site.

### 2026-12-26 - Everything unpublished run together against live data: one broken panel found, the old model page made faster

Status: `VERIFIED` locally with the real read API on live data, read only. Not published. No database writes.

- `FAILED`, then fixed: the entry below on the last results on the match page was wrong to call the panel verified. The served match answer
  had no `context`, so the panel would never have shown. It had been added to `drilldowns.read_match_detail`, while the address uses
  `service.read_match_detail`, and the preview had filled the field in by hand. It now sits in the served function, and a test asks the
  address itself. Checked on the local server: five results for each team and one earlier meeting for Aston Villa - Leeds United.
- `/api/v1/model` (old model page) took 10 s on the site and 22 s locally: `distinct("model_id")` read all 121,240 score documents, 14 s.
  It now steps through the existing index and reads the rest side by side: 3.3 to 3.8 s, one run 8.1 s. All eight fields equal the site's.
- The first version of that loop could run for ever on a database that ignores "greater than"; a hanging test part showed it. The loop now
  stops unless each step goes forward, and the test databases know `$gt` and `$lt`.
- 29 addresses compared with the site: no field missing in the new answers. Match, team and league answers in the same range as the site's,
  apart from single first reads of about 3 s.
- 28 routes at 360 and 1366 px in the browser: no script errors, no overflow, no broken text. Text under 12 px is only crest initials.
- Checks: Python 354 + 202 + 253 + 295 = 1,104 passed. Frontend 164 passed three times under load, types, lint and build clean. The two
  failures of the entry below did not come back, cause still unknown.
- `UNPROVEN`: table places in real answers, since no league table is stored yet.
- Next justified test: after publishing, the same 29 addresses against the site.

### 2026-12-26 - How often a lead holds, minute by minute; whether some teams are better at it cannot be told yet

Status: league numbers `VERIFIED` offline, tab seen locally, not published. Team differences `UNPROVEN`. No database writes.

- `scripts/offline_v2/test_holding_leads.py`, gates written before the only run: the lead at minute 60 against the chance that team strength,
  score and minute already give. 581 matches without a red card. Leaders won 80.0 %, forecast 81.7 %.
- Habit: only 34 and 36 matches had enough history, below the 300 the check needs. Spread between teams 0.94 (luck stays below 1.68) for
  holding and 1.22 (below 1.90) for saving, but a real difference of 8 points would have been seen in only 28 % and 19 % of the draws. By the
  rule set beforehand this is "too few matches", not "false". No team list is shown and no belief was added.
- `scripts/offline_v2/measure_leads.py`: 1,486 matches in seven leagues, red cards included. One goal up at half time: home teams win 75 %
  of 360, away teams 61 % of 267. One up at minute 75: 81 % of 334 and 73 % of 270. Level at half time: 38 / 34 / 28 % of 594.
- New tab "Ledningar" on the statistics page (`?visa=ledningar`, `Leads.tsx`, `domain/leads.ts`), five minutes to choose from. Scores with
  fewer than 80 matches are named but not shown. The text points to Räkna live for a certain match.
- Checks: frontend 164 passed in four runs in a row, types, lint and build clean. The first run, with the local preview still running,
  had 2 failures whose names were not kept, so their cause is unknown. Python tests not rerun, only two new offline scripts. Seen at 360 and 1366 px, no overflow.
- Next justified test: rerun test_holding_leads.py unchanged when a team has about three times as many matches with a lead at minute 60.

### 2026-12-26 - The team page starts with the next matches, the last results and the place in the table

Status: `VERIFIED` locally on live data read only, not published. No database writes.

- Objective: every row of the new league table links to a team page, which had no next match, no place and its results at the very bottom.
- New: `read_team_context` in `read_api/recent.py`, `context` in the team answer, `TeamMatches.tsx` (next three, last five with chances),
  `ResultRows.tsx` shared with the match page, place, points and number of teams in the header (needs a stored league table).
- Found while looking at the page: Arsenal's matches of 2025-11-08 and 2026-08-21 have no stored result and still count as `upcoming`, so
  they were shown as next. The list now goes by the clock and a test covers it. The missing results themselves are not fetched.
- The whole team answer took 0.5 to 0.7 s on live data from this computer. Not compared with the answer before the change.
- Checks: Python 352 + 202 + 253 + 295 = 1,102 passed. Frontend 163 passed, types, lint and build clean. Final version seen at 360 px, no
  overflow; at 1366 px only the version before the border, the line breaks and the clock were changed was looked at.
- Next justified test: after publishing, one team page in each league.

### 2026-12-26 - The last results on the match page, with what the chances were worth, and the place in the table

Status: `VERIFIED` locally on live data read only, not published. No database writes. Comparison with other sites `PARTIAL`.

- Objective: compare with other statistics sites and fill the largest gap. FootyStats, WhoScored, SoccerSTATS, FBref and WinDrawWin refuse
  automated reading (403), two more gave no content, so their pages were not read. One round-up found by search names tables, goals and
  home/away form for SoccerSTATS and over/under for goals, corners and cards for FootyStats. No claim that this site is better than any.
- Gap: the match page had no recent results, no earlier meetings and no table places.
- New: `read_api/recent.py`, `context` in the match answer (last five of each team, meetings from the stored seasons, places for matches not
  yet started), `RecentMatches.tsx`, `domain/recent.ts`, place and points under the team name. Stopped matches are left out. The bets, their
  results and the context are read side by side; the new reads took 0.1 s on live data.
- "Chanser" is the expected goals of each match beside the score. Only the tested claim is made: goals beyond the chances rarely last. That
  points would follow the chances was `REJECTED` earlier today, so nothing is said about points.
- Meetings are shown with the words that so few matches say little. Hit rates with meetings in them were rejected in experiment 020.
- Places need the league tables of the entry below, so they appear after the first stored table.
- Checks: Python 351 + 202 + 253 + 295 = 1,101 passed. Frontend 162 passed, types, lint and build clean. Seen at 360 and 1366 px, no overflow.
- Next justified test: after publishing, response time of a match page against today's.

### 2026-12-26 - League tables from the source, with the goal difference the chances were worth

Status: `VERIFIED` locally with a dry run of all nine leagues, not published. No database writes. The night step on GitHub is `UNPROVEN`.

- Replaces the plan in the entry below: the table is fetched, not counted from our results, so the 16 missing matches no longer block it.
- Source: `/tournaments/get-standings` at the provider the schedules already come from, one request for each league and day. It leaves 50
  requests on every key. Several keys were already used up today; the dry run still got all nine.
- Checked against the ESPN tables of the same day: 150 of 150 teams in eight leagues equal in matches, wins, draws, losses, goals and points.
  Brasileirao has 38 matches for every team and was not compared. Southampton has a deduction of 4 points, which our own count would miss.
- New: `support/tables.py` (refuses a table that does not add up; a league that fails keeps its old one), collection `league_tables`,
  `scripts/forward_v2/refresh_league_tables.py`, last step of `update-teamstats-and-teamprofiles.yml` (a failure warns, never stops the
  job), `table` in `/api/v1/leagues/<league>`, `StandingsTable.tsx` and `domain/standings.ts` on the league page. The team cards are left out
  when there is a table, since it links every team.
- New number: "Väntat", expected goals for minus against over the season, beside the real goal difference. The page names the team furthest
  over and under its chances. Largest today: Hull +13, Manchester United -13. That goals beyond the chances rarely last is the tested goal
  luck habit; no claim of value against odds.
- Without a stored table the page looks as before. The first table needs one run of the script with writes, or the first night job.
- Checks: Python 350 + 202 + 253 + 295 = 1,100 passed. Frontend 161 passed, types, lint and build clean. Seen at 360 and 1366 px, no overflow.
- Next justified test: after publishing, that the night job stores nine tables and the page shows the date of that night.

### 2026-12-26 - A league table is not possible yet: 16 played matches missing and one stopped match saved as 0-0

Status: table `BLOCKED` on 16 results. Stopped match kept out of the profiles `VERIFIED` locally, not published. No database writes.

- Objective: a plain league table, which the site lacks. Compared our results team by team with the public tables on ESPN, read 26 December.
- Exactly equal: Serie A 20 of 20 teams, Bundesliga 18 of 18, Ligue 1 18 of 18. Not equal: Championship 13 of 24 teams right (7 matches
  missing), Eredivisie 10 of 18 (4), La Liga 12 of 20 (3 missing, 1 wrong), Premier League 18 of 20 (1), A-League 10 of 12 (1).
  Brasileirao was not compared; its season began before our first match, so no table can be right there.
- Championship and Eredivisie, 11: the same number as the matches the history filler rejected on 26 December (`half_sum`). The filler drops
  the result together with the statistics. One of them, Queens Park Rangers-Swansea 5-0, was seen in the saved schedules; the others were
  not checked one by one.
- La Liga 3 and Premier League 1: 16 to 21 August, before the first saved result on 24 August. The fixtures still say `notstarted`.
  A-League 1: a match that is `postponed` in the saved schedule, taken to be the missing one.
- Wrong: Rayo Vallecano-Athletic Club (sofascore:16421065) stopped on 10 October, saved as 0-0 with 2 shots and no full-time signal; the
  fixture says `canceled`. The public table fits 0-5. The only one of 1,525 matches with incidents that lacks the full-time signal.
  Since 20 December the enrichment refuses a match that is not finished, so it cannot come in that way again.
- Nine stored bets of the old v6 policy are settled on it, 4 wins and 5 losses. Not touched: settled outcomes are not changed without a
  decision. A match that is not played out is normally void; Unibet's rule was not looked up. No bet of 218 is on it.
- Changed: `teamprofiles/service.py` `load_canonical_rows` leaves out matches whose fixture is canceled or abandoned, with a test. On live data,
  read only: 1,928 of 1,929 matches kept, only that one gone. The training of 218 reads results by itself and was not changed.
- `scripts/offline_v2/test_expected_points.py` (new), gate written before the only run: do points by expected goals say more about the next
  match than real points? 398 matches to fit, 967 to check. Error 5.870 against 5.975, z 1.35, needed 2. `REJECTED`, no such column.
- Checks: Python 343 + 202 + 253 + 295 = 1,093 passed. Frontend unchanged since 160 passed.
- Next justified test: with the 16 results stored (needs a yes), compare again; show a table only for a league that is equal for every team.

### 2026-12-26 - Bets on cards and offsides are settled when neither team had any

Status: `VERIFIED` locally on stored matches, not published. No database writes. Effect on a real bet `UNPROVEN`, no such bet exists yet.

- Fault: with no row for the statistic, `settle` gives `missing_actual` and the bet stays open for ever. Such matches are nearly always unders
  that won, so the record would lean against unders. It is the settlement half of the fault in the entry below.
- `settlement/cards.py` `add_zero_stats`, called from `enrichment/replay.py` and `enrichment/backfill.py` before the card count. Adds rows
  with 0 for the full match when corners and fouls are there. For cards the incidents must also show that no player got a yellow. The rows
  carry `zero_from_absence`. Only matches from 2026-12-26, the same date as the card rule, so stored outcomes are not touched.
- Tried read only on all 1,929 played matches with the date limit off: 38 of 55 matches without a card row get a count, 17 have no incidents
  and stay open. In 3 of the 38 there was a straight red, which Unibet counts as 2, so a plain zero would have been wrong. Offsides: 100.
- Offsides cannot be checked against incidents. Support for zero: no stored total is 0, and the spread of the other matches gives about 80.
- Model input: the ratings code already reads a missing card or offside as zero (`ratings.py`, `ZERO`), so new rows say the same.
- 35 stored forward bets are on cards or offsides, none on a match without a row.
- Also looked at: shots by score state. The team's own reaction and the adjusted history are already `REJECTED` (test_state_habits, 086) and
  the expected shots by state are on the match page, so nothing new was run.
- Checks: Python 343 + 202 + 252 + 295 = 1,092 passed. Frontend unchanged since 160 passed.
- Next justified test: that the first match without a yellow card after publishing gets a card row and settles its bets.

### 2026-12-26 - The leagues side by side, and matches without a card counted as zero

Status: league table and zero fix `VERIFIED` locally, not published. The live site shows neither until the team profiles are rebuilt. No database writes.

- Fault found: the source leaves out yellow cards and offsides when neither team had any. No match has a stored total of 0, though 32 and 48
  would be expected by chance. 55 of 1,929 played matches lack cards (38 of them have incidents, all without a yellow card, 17 have no
  incidents) and 100 lack offsides; all have corners. Means were therefore too high, in Eredivisie 3.40 cards against 3.12.
- `teamprofiles/habits.py` `with_zeros` fills the zeros in for matches that have statistics. It covers the habits block only. The means in the
  older team profile (`statistics`) and so the model inputs are unchanged and still too high; changing them is a separate decision.
- `test_match_counts.py` run again with the zeros, same gate: simple sum z 8.78 fouls, 7.45 offsides, 4.04 yellow cards (needed 3) on 969
  later matches. The expected counts on the site still hold. The run is a check of a data fix on more matches, not a new independent test.
- `measure_beliefs.py`: away 2.12 and home 1.94 yellow cards (was 2.18 and 1.99), 1,486 matches. Text on "Stämmer det?" changed.
- Settlement: a card bet in a match without cards has no row to settle against and would stay open. No stored bet on such a match was found
  under `match_key` and `stat_key` today, so nothing is wrong yet. Not fixed.
- New tab `/statistik?visa=ligor`: ten numbers for nine leagues. Coloured only at three standard errors from the mean of the other leagues.
  `teamprofiles/leagues.py` counts them in the nightly profile job; `/api/v1/habits` sends them once per league. Counting them in the request
  was tried first and took 17.5 s, too slow.
- Clear gaps: goals Eredivisie 3.68 and Bundesliga 3.37 up, Brasileirao 2.65 down. Cards Brasileirao 4.66 and La Liga 4.55 up, Eredivisie 3.12 down.
  Home wins, draws, both teams scoring and corners do not differ clearly between any leagues.
- The numbers span two seasons for the seven older leagues and one for Championship and Eredivisie. No claim of value against odds.
- The league page now says Nederländerna.
- Checks: Python 343 + 202 + 252 + 287 = 1,084 passed, frontend 160 passed, tsc, eslint and build clean. Looked at 360, 820 and 1366 px with the
  numbers put into the live answer by a local preview, since the live API lacks them.
- Next justified test: after the next approved profile build, compare the table on the site with the numbers above.

### 2026-12-26 - Red card in the live shot count, and the statistics on the start page

Status: red card rule `FAILED` and not used. Text and start page `VERIFIED` locally, not published. No database writes.

- `scripts/offline_v2/test_live_red_card.py` (new), read only, gate written before the only run. Two factors on top of the live rule after a
  single sending-off, fitted on 39 earlier matches and checked on 82 matches (540 rows) from 2026-09-15.
- Shots: log loss 2.6322 to 2.4188, z 4.48 (needed 3), thirds at most 5.1 points off (limit 8). Side that is short: real / forecast 0.827
  [0.689, 0.972], limit 0.85 and an interval that holds 1. So `FAILED`. Side with eleven: 1.113 [0.987, 1.238]. The gate was not moved.
- Shots on goal: z 2.52, short side 0.704 [0.524, 0.896], `FAILED`.
- Insight: the rule without the card is far off, real / forecast 0.666 for ten men and 1.409 for eleven on the later matches. The factor from
  39 matches was too weak (0.805); on all 121 matches it is 0.713 and 1.453.
- The live count now says how wrong it is after a red card (29 % fewer, 45 % more) and that the correction did not pass. It is not applied.
- `test_live_shots.py`: `rows_for` got `one_red`, off by default. Its rows without the flag are unchanged in content except for the new field `men`.
- Start page: `components/StartFact.tsx` shows one claim a day from `domain/beliefs.ts` and links to shooters, cards, luck and fees. It fills the
  empty room beside a long list of matches. The start page did not mention the statistics at all before.
- Checks: 159 frontend tests passed (one new, one changed since it lists the parts of the page), tsc, eslint and build clean. Looked at 360,
  820 and 1366 px.
- Next justified test: the same script on matches after 2026-12-26 only, with 0.713 and 1.453 frozen, once 40 new matches have a red card.

### 2026-12-26 - Common beliefs measured on our own matches, page "Stämmer det?"

Status: measured `VERIFIED` (read only), page `VERIFIED` locally, not published. Describes played matches, no forecast. Value against odds `UNPROVEN`.

- `scripts/offline_v2/measure_beliefs.py` (new), 1,486 matches in seven leagues whose goal events add up to the result. The measures were
  written before the numbers were seen, except shots by the state of the score, which was added after the first results. No split in time.
- Scores first: 69.9 % win, 18.0 % draw, 12.2 % lose (1,390). Has led by one: 71.0 % win. Has led 2-0: 92.2 % win, 1.8 % lose (618).
- Goals from minute 76, stoppage time included: 24.3 % of 4,273. Yellow cards away 2.18, home 1.99, gap 0.19 +-0.09.
- Shots against the team's own level, the opponent and the clock, no red card: trailing 1.143 [1.116, 1.171], level 1.037, leading 0.805
  [0.784, 0.825]. The two teams of a match are counted as separate rows, so the intervals are somewhat narrow.
- Goal by the other team within five minutes of a goal: 167 against 245.9 expected, 0.679 [0.568, 0.781]. The same team: 0.849 [0.747, 0.954].
  Both are low, so part of it is the pause after a goal.
- Red card in minute 15-75, 136 matches: ten men 0.580 [0.515, 0.653], eleven men 1.455 [1.359, 1.556], both together 1.039 [0.986, 1.094].
- Most corners: 39.8 % win and 36.7 % lose, not distinguishable. Most shots: 47.3 and 29.7. Most shots on goal: 60.5 and 17.7.
- Page: `domain/beliefs.ts`, `components/Beliefs.tsx`, tab `/statistik?visa=myter`, eleven claims with verdict, number and sample. Two come from
  earlier tests (`test_team_lines.py`, `test_goal_luck.py`). For records against the line the page says that offsides did hold.
- Fixed on the way: the first run failed since `load()` only returns four statistics; shots are now read separately.
- Looked at 360 and 1366 px, no overflow. 158 frontend tests passed (one new), tsc, eslint and build clean.
- Next justified test: whether live shot odds after a red card or a goal follow these numbers, once live odds are stored.

### 2026-12-26 - Championship and Eredivisie lack every goal, card and shot; empty panels removed

Status: the gap `VERIFIED`, the filling `NOT STARTED` (writes to the database, needs a yes). Page fix `VERIFIED` locally, not published.

- Read only: `raw_incidents` and `raw_shotmaps` hold 0 of 257 Championship and 0 of 147 Eredivisie matches. The seven other leagues are at
  1,542 of 1,542 and 1,536 of 1,542. Statistics are complete everywhere. So shooters, cards, first goal, shots by score and shots per ten
  minutes are missing in the two leagues, and the live 1X2 rule cannot be tested there.
- Cause: the history of 26 December brought results and statistics only. The daily jobs have no league filter and take new matches, but never
  look back, so the 404 old matches will not fill by themselves.
- No stored odds there before 26 December is expected: the leagues were added that night. This answers the open point in the entry on fees.
- Dry run `scripts/forward_v2/fill_match_events.py --limit 8`, without `--write`: 16 of 16 answers usable, none rejected or absent. All 404
  need about 808 requests. Side effect of a real run: model 218 gets half-time scores for those matches at its next training.
- Page: panels that would hold only dashes are left out on the match page, together with their shortcuts, and one line says what is missing.
  The old text claimed that the numbers came from older matches, which do not exist. Same correction on the team page and `/statistik`, where
  the luck list said that no team stood out in a league that was never measured.
- Checks: 157 frontend tests passed (one new), tsc, eslint and build clean. Queens Park Rangers - Bristol City went from three panels of dashes
  to none; Aston Villa - Leeds United keeps all 13 parts. No overflow at 360 px on nine views.
- Next justified test: after filling, the live 1X2 gate and the shots by score on the two leagues.

### 2026-12-26 - Which team gets the most, and what Unibet keeps on each kind of bet

Status: most counts `REJECTED`. Fee per kind of bet `VERIFIED` locally, not published. No database writes.

- `scripts/offline_v2/test_most_counts.py`, read only, gate written before the first run, nine statistics, 969 later matches (693 goal kicks,
  914 offsides, 932 cards). Only corners passed on fairness (z 6.07, worst fifth 4.7 points off). Failed on fifths more than 5 points off:
  shots 9.6 (z 9.06), shots on goal 8.0, fouls 10.5, offsides 5.7, cards 6.3, tackles 7.8, throw-ins 7.7, goal kicks 7.2. Cards, tackles
  and throw-ins also had z under 3.
- With `--odds`, corners against Unibet's last stored price for most corners, gate added before that run: 376 matches, margin 13.9 %. Log loss
  ours 0.9515, Unibet 0.9274 (z -1.99 for ours). 200 picks with chance * odds > 1.05 returned -12.9 % (z -1.27). So it is not shown.
- Insight: a chance that is fair on average can still be worse than the price. The over and under calculator for tackles and throw-ins said
  that higher odds than ours are on the bettor's side. That text is now changed to say that they are not a good bet in themselves.
- New `scripts/offline_v2/measure_unibet_margins.py`, read only: last stored odds before kickoff, 174 matches, seven leagues, at most 25 a
  league, even line only. Kept of 100 kr: 1X2 3.8, goals 5.5, corners 8.0, cards 8.7, most corners 12.4, most cards 15.3, most shots on
  target 15.7. 1X2 by league: 2.2 to 2.7 in the five big ones, Brazil 6.7, Australia 7.7. Left out: Full Time 2UP, where two outcomes can
  win, and handicaps and draw no bet with money back. Shots have only over at Unibet, so no fee can be measured.
- Page: `/statistik?visa=avgift`, tab "Unibets avgift". The numbers are fixed in `frontend/src/domain/unibet-fees.ts` with the date.
- Checks: 156 frontend tests passed, then 42 rerun after a text and lint fix; tsc, eslint and build clean. No overflow at 360 or 1366 px.
- Unproven: Championship and Eredivisie, no match with stored odds and a result in the last 75 days came up there. That was not looked into.
- Next justified test: rerun the fee script when those two leagues have matches with odds.

### 2026-12-26 - Readable text and larger touch areas on all pages

Status: `VERIFIED` locally on 16 page views, not published. Styles only, plus one chart font size. No database writes.

- Measured every page at 360 and 1366 px against the live API. Before: text of 9 to 11 px on most pages, links 14 to 21 px high on the start,
  league, team, overview, history and old model pages.
- Now no text under 12 px except the initials inside a missing team crest, and every button and link that stands alone is at least 24 x 24 px
  (WCAG 2.2, 2.5.8). Links got padding taken back by an equal margin, so the layout did not move. Colour contrast was measured on the phone
  only: all text at 4.5 or more, the one hit was a wrong reading of a label drawn above its bar.
- The larger text first broke two things, both fixed: the old model page ran 28 px outside the phone screen (`1fr` without a least width of 0),
  and dates on the team page split over two lines (column 60 -> 74 px, no wrap). The second was seen in a screenshot, not by the measurement,
  so a check for short values on two lines was added and run on all 16 views.
- Files: `frontend/src/styles/*.css`, `components/TeamLeagueComparisonChart.tsx`.
- Checks: tsc, eslint and build clean, 155 frontend tests passed (before the date fix, which is styles only). No console errors on the team page.
- Known and left: two long model keys are cut with an ellipsis on the old model page.

### 2026-12-26 - Yellow cards live from the clock and the score

Status: `REJECTED`. Nothing built, no database writes.

- `scripts/offline_v2/test_live_cards.py`, read only, same steps, clocks and split as the live shots, gate written before the first run. 645
  later matches, 7,376 rows. The full rule against the forecast from before kickoff: z 0.03 (needed 3). Chance of over up to 8.7 points off
  in the bands with more than 100 rows (limit 3), because later matches had 13.8 % more cards than forecast.
- The score did not help: with it the rule was worse (z -2.93, needed 2). Pace over all matches by goals up or down, 1 is as forecast: two down
  0.93, one down 1.01, level 1.03, one up 1.04, two up 0.85. A team that trails is not booked clearly more often, unlike shots, where it
  shoots 23 % more.
- Cards so far did not help either: the best fit gave them no weight at all.
- The first run lost 257 matches where card events and statistic differed, and failed as well (z 0.35, 515 matches). Cause found: the statistic
  leaves out cards to coaches and counts a second yellow. That explains 266 of 274 team matches. The test now counts the same way, gate
  unchanged, and 5 matches are left out. The card list on the pages already counts players only, so it was not affected.
- Left out besides: 448 matches without events or statistic, 404 of them in Championship and Eredivisie.
- Next justified test: none on this data. Referee cards, when enough names are stored.

### 2026-12-26 - Chance of over and under for a team's tackles and throw-ins

Status: `VERIFIED` offline and in a local preview, not published. No database writes. Value against odds `UNPROVEN`.

- `scripts/offline_v2/test_count_lines.py`, read only: the expected counts of the match page with weights unchanged, spread fitted on 387
  matches before 2026-09-15, checked on 969 later ones (276 in Championship and Eredivisie; goal kicks 693, none there). Gate written before
  the first run: z >= 3 against the league mean, every tenth of the over chances at most 5 points off for lines three below to three above
  the forecast, and every fifth at most 5 points off at the line nearest the league mean.
- `PASSED` per team: tackles z 7.63, worst tenth 2.4, worst fifth 3.8. Throw-ins z 7.41, 2.0 and 2.6.
- `FAILED`: goal kicks per team (worst fifth 6.1). Both teams together, added after the first run with the same gate: tackles 5.9,
  throw-ins 7.3, goal kicks z 2.32. None of them is shown and the limit was not moved. Six combinations were tried in all.
- Weights and later matches are those already used for the counts themselves, so only the spread and the chances are a fresh check.
- New "Över eller under" under "Väntat i matchen" (`CountLines.tsx`, `domain/count-lines.ts`): pick tackles or throw-ins and one of the seven
  tested lines per team, see the chance and the break-even odds. Same numbers as Python to five decimals. The text says that it is not tested
  against odds and that the bookmaker may count in another way. Works with the profiles already stored; no profile job needed.
- We store no odds for tackles or throw-ins (`market_snapshots` has corners, shots, shots on goal, offsides and yellow cards).
- Tests: frontend 155 passed (35 files), tsc, eslint and build clean. No overflow at 360 or 1366 px. No change to Python that is run live.
- Next justified test: rerun unchanged after at least 300 new matches.

### 2026-12-26 - A match being played says so, and the shortcuts on the match page land right

Status: `VERIFIED` in a local preview against the live read API, not published. No database writes.

- Read back on the live site during Western Sydney Wanderers - Newcastle Jets (kick-off 08:40 UTC): confirmed lineup 07:36 UTC and referee stored;
  the 1X2 chance shows at minute 15, 60 and 75 and is hidden at 10 and 80. That rule was `UNPROVEN` live until now.
- `FAILED` and repaired: an hour after kick-off the match was listed as any coming match. Fixtures are fetched before kick-off and results hours
  later. New `frontend/src/domain/match-clock.ts`: "Pågår" for two hours after kick-off, then "Väntar på resultat" until the result is in. Used in
  the match list, the league page, the match header and the day list, whose filter "Pågår" was always empty.
- It goes by the clock only: a match that starts late is still called "Pågår". Live scores are not fetched.
- The live calculator starts at the estimated minute of a match being played and says that minute and score must be typed in.
- `FAILED` and repaired: the first tap on a shortcut on a phone missed ("Live" 841 px and "Lagen" 351 px too low), because parts are drawn on the
  way and `SectionNav.tsx` aimed only twice. It now aims until the page stands still, at most 30 frames, and a new tap ends the jump before it.
- Tests: frontend 153 passed (34 files), tsc, eslint and build clean. No overflow at 360 or 1366 px. jsdom has no layout, so the jump is only
  checked in the browser. No Python change.
- `UNPROVEN`: `report_lineup_coverage.py` counts no match yet (none had its whole window after the first poll).
- Next justified test: that report after the matches of 26 December.

### 2026-12-26 - Goals to expect use the xG of the match where there is no shot map

Status: `VERIFIED` offline, locally only, not published. No database writes. Value against odds `UNPROVEN`.

- Championship and Eredivisie have no shot maps, so their goals to expect, and the live 1X2 chance built on them, rested on goals alone. Both
  teams' xG is stored for all 404 matches (`match_stats_canonical`). In 2,888 team matches with both, the two sums differ by 0.05 on average.
- `scripts/offline_v2/test_goals_from_match_xg.py`, read only, gate written before the only run, nothing fitted. Two leagues, 294 matches:
  match xG against goals alone z 2.98 (needed 2) `PASSED`; against the league mean z 2.72 and every fifth fits `PASSED`. Seven leagues, 691
  matches: no worse, z 1.10 `PASSED`.
- `FAILED`: what is live now. Goals alone against the league mean z 0.68, top fifth 2.66 forecast and 2.06 real.
- Change: `goal_rates` in `teamprofiles/habits.py` takes the xG of the match when the shot map is missing. Works after publishing and a profile job.
- Luck in the two leagues, same gate as before (`test_goal_luck.py --added`, 388 rows, 42 teams): own goals slope 0.14 [-0.23, 0.42] `PASSED`,
  goals against 0.23 [-0.11, 0.55] `FAILED` (limit 0.5). Luck is therefore not shown there. The limit was not moved.
- `UNPROVEN`: the live 1X2 chance itself in the two leagues. No goal times or half-time scores are stored for them.
- Tests: Python 1,082 passed (343 + 202 + 250 + 287). No frontend change.
- Next justified test: luck with the same gate after 200 new matches in the two leagues.

### 2026-12-26 - The expected counts hold in Championship and Eredivisie, except goal kicks

Status: `VERIFIED` offline. Goal kicks `FAILED` there and are hidden, locally and not published. No database writes.

- `scripts/offline_v2/test_added_league_counts.py`, read only, gate written before the only run, nothing fitted: the weights chosen on the
  seven first leagues, on 257 and 147 matches. All nine counts together z 9.71 on 291 matches (needed 3) `PASSED`.
- Less squared error than the league mean: shots 16.5 %, offsides 14.9, fouls 11.4, throw-ins 10.6, shots on goal 10.4, tackles 10.1, goal kicks
  6.7, corners 4.5, yellow cards 2.2 (z 1.60 alone, so weak). Eight stay.
- Goal kicks: the lowest fifth was 6.38 forecast and 5.59 real, outside the limit. `NOT_SHOWN` in `teamprofiles/habits.py` leaves them out in the two
  leagues from the next profile job after publishing. They stay in the seven leagues, where they passed.
- `UNPROVEN` there still: goals to expect, luck, shooters and cards per player. The last three are not shown, those leagues have no shot maps.
- Next justified test: the same gate for goal kicks after 200 new matches in the two leagues.

### 2026-12-26 - The first load of a match page

Status: `VERIFIED` locally, not published. No database writes.

- Measured live: most first loads take 1.0 to 1.4 s, now and then 4 to 8 s. Timed query by query on the real database: the slow ones were
  `formula_results`, about 500 scattered rows for a match with forecasts (2.3 s cold).
- Those rows hold results and closing odds. For the 91 coming matches there are 75,352 of them and none has a result or an official closing.
  They are now read from 15 minutes before kick-off. The answer also carried every match behind every number (700 of 1,200 kB before
  compression), which the match page never reads. It is taken out of `teamProfiles`; the team page keeps it.
- Old and new answer compared for 25 coming and 12 played matches: identical apart from what was taken out. Size 1,002 to 311 kB and 512 to
  165 kB. Slowest cold read of a coming match 1.06 s.
- Not solved: a played match with forecasts can still be slow the first time (4.76 s for one of 12). An index that holds the fields
  would write to the database, so it needs the user's yes.
- Tests: Python 1,080 (342 + 1 repaired import, 202, 248, 287), frontend 150, tsc clean. New test for when the results are read.

### 2026-12-26 - Training repair published, and a second stop in the nightly check of 218

**Objective.** Get 218 trained again, with the Championship matches in it.

**Status.** Rounding repair: published (`cfb09e0`). Training of 218: `FAILED`, no model since `average_218:2026-12-25`. Second repair: VERIFIED on
local data, not published when this was written.

**What happened.** Runs 51926013859 (schedule, without the repair) and 51926220906 (with it) both passed the fits and stopped in
`same_as_research`: "The stored forecasts differ from the research chain by 5.4e-02". No model was stored, as intended.

**Cause.** The check, not the model. Goal odds for Championship matches between two teams outside the team list had arrived for the first time. 146 reads
them, the odds tables of the chain leave such matches out, so the check compared a forecast with goal odds against the stored relation
without. A dry run on the same day: 7 of 91 matches differ (21 of 273 rows, 0.4 to 5.4 %), all of that kind, the rest at 1e-10.

**Changed.** `scripts/forward_v2/train_average_model.py`: `goals_known()` gives the check, and the goals shown before the first capture, the odds of those
matches too. The limit 1e-3, the forecasts and the bet rule are unchanged. One new test in `tests/v2/test_added_leagues.py`, which also
shows that a relation that is really wrong still stops the night.

**Verified.** On the tables of the dry run the largest difference is 1.8e-10 over all 91 matches. `tests/v2`: 1,053 passed (496 + 557).

**Not proven.** A complete run on GitHub with the second repair. 218 has not placed a bet in the Championship. The seven bets stored there
belong to `count_model_v1`. A model of 218 is valid for three days, so without a new one it stops betting in every league about 28 December.

**Next.** Publish, start `train-average-model.yml`, read back `average_218:2026-12-26` and its Championship matches.

### 2026-12-26 - New statistics published and profiles rebuilt

Status: `VERIFIED` live.

- Published to main as `4ce7f76` after the user's yes: luck, chances, cards, more counts, the new rule for live 1X2, phone faults, chat removed.
- Profile job 51925821586 (`profiles_only=true`, from the user's yes) succeeded: 376 profiles. Live: 170 teams, 116 with `luck`, 127 with
  `booked`, all with goal rates and the six counts. Nothing wider than the screen at 360 and 1366 px on the pages opened, no console errors.
- A second repair of the night check of 218 was written at the same time as `3949f76` on main. It did the same thing, so it was dropped.

### 2026-12-26 - The chat widget is removed

- The user approved it. The script pointed at a deployment that no longer exists (404); whoever took that address could have run code on the site.
  Removed from `frontend/index.html` together with its test `chatbot-loader.test.ts`. The search text no longer names a number of leagues.

### 2026-12-26 - The unpublished pages checked against main and the live site

Status: ready to publish, `VERIFIED` locally. Not published.

- 08:55 UTC: main had two new commits (`211a5b2` two leagues, `ef283da` odds from more bookmakers). Only this log overlapped; both texts kept.
- Tests on top of `ef283da`: Python 1,070 passed (333 + 202 + 248 + 287), tsc, eslint and build clean. Frontend 151 passed (34 files) when run
  again; the first run right after the Python tests had two team-page tests over the 5 s limit, as before.
- Live: 170 teams with profiles of 26 December, none with `booked`, `goals` or `luck`, and only the three old counts. The chat script is
  still loaded and still answers 404.
- First confirmed lineups captured, stored 07:36 UTC for the 08:40 match (`sofascore:16541571`), and served by the API.
- `FAILED`, not part of this change: V2 Train Average Model at 01:25 and 01:33 UTC, `Strength model fit failed: ABNORMAL`. Last success 25 Dec 23:19.
- `UNPROVEN`: the new statistics in Championship and Eredivisie. They were tested on the seven leagues.

### 2026-12-26 - Chance that a player scores in the next match

Status: `REJECTED`. Nothing built.

- `scripts/offline_v2/test_goalscorers.py`, read only, gate written before the only run: xG per match over ten matches had to beat a plain
  rule on earlier goals (z >= 3 per match), be at most 3 points off in every band, and the top band score three times the mean.
- 3,936 rows to fit, 17,118 to check in 691 matches from 2026-09-15. z 0.44 `FAILED`, worst band 1.6 points `PASSED`, top band 2.9 times
  the mean `FAILED`. The limits were not moved.
- Insight: the chances were right on average, but xG told no more about who scores than earlier goals did. Few rows to fit, because the
  shot maps from before the split are few: the weights moved clearly when fitted on all matches (0.42 to 0.56 and 1.62 to 1.06).
- Next justified test: the same gate unchanged, fitted on all matches up to 2026-12-26 and checked on at least 300 matches after it.

### 2026-12-26 - Goals beyond the chances are luck, shown per team

Status: `VERIFIED` offline and on local servers, not published. Value against odds `UNPROVEN`.

- `scripts/offline_v2/test_goal_luck.py`, read only, gate written before the only run: the gap between goals and xG over a team's last ten
  matches must lose at least half its size in the next match (whole 95 % interval of the slope below 0.5, and both outer fifths).
- 1,232 team matches from 2026-09-15, 116 teams. Own goals: slope -0.03 [-0.26, 0.16]; the top fifth went from +0.43 to -0.13 a match, the
  bottom from -0.48 to -0.01. Goals against: slope 0.06 [-0.14, 0.23]; +0.44 to +0.02 and -0.52 to -0.08. Both `PASSED`.
- Insight: the earlier test only said that goals minus xG does not last as a habit. This one says how much goes away: about all of it.
- `luck` per team in `teamprofiles/habits.py` (ten matches with shot data, teams still in the league, shot maps up to date). Rebuilt
  locally: 116 of 146 teams have it. Statistik got "Tur och otur" with teams 2.5 goals or more from their chances over ten matches; that
  limit was picked for reading, not tested. The match page got "Mål och chanser". Both stay hidden or empty until publishing and a profile run.
- Fixed on the way: the form table was wider than a phone screen when a team name is long (live today).
- Looked at 360, 390, 768 and 1366 px. Tests: Python 1,033 passed (296 + 202 + 248 + 287), frontend 151 passed (34 files), tsc, eslint and
  build clean. In the first full run two team-page tests passed the 5 s limit while the computer was busy; both passed when run again.
- Next justified test: whether these teams' goal odds are off, once goal odds are stored for enough matches.

### 2026-12-26 - The unpublished pages moved on top of the new start page

Status: `VERIFIED` locally, not published.

- Main had one new commit, `788a79f` (start page). The unpublished work now sits on it. One conflict, in `AppShell.tsx`: kept the link to
  the start page and hid the "U" mark from screen readers. A comparison with the copy taken before showed no other difference.
- The start page got a tab name like the other pages (`PageTitle`), with a check in an existing test.
- Start page at 360, 390, 768 and 1366 px with live data, read only: nothing wider than the screen, nothing cut.
- Tests: Python 1,032 passed (296 + 202 + 247 + 287), frontend 150 passed (34 files), tsc, eslint and build clean.
- 2026-12-26 01:02 UTC: the 30 latest scheduled runs all succeeded. No lineups captured yet, the first is possible about 07:20 UTC.
- Next justified test: lineup coverage and the referee name after the first match, 08:40 UTC.

### 2026-12-26 - Pinnacle and Betfair for every match in our leagues, without waiting for OddsPapi

**Objective.** Read both for all our matches. Until now a match needed an id from OddsPapi first, whose free plan is nearly used up until 26
January, so only Premier League was read and Betfair hardly ever.

**Status.** VERIFIED live. Published as `7cdae71`. That Betfair improves the forecasts is
still UNPROVEN. 218, its bets and the page are unchanged.

**Changed.** `src/ullebets_v2/odds/other_books.py`: Pinnacle and Betfair are paired with our own fixtures on league, kickoff (15 minutes) and both
names, one match only. Pinnacle: every coming match, every second hour. Betfair: once 18 to 36 hours before kickoff and once 10 to 150
minutes before, for every match and not only those with a bet. Its list of matches holds the prices too, so they are taken from there. It may
use twice its even share in a day, since matches come at weekends. `report_other_books.py` compares Betfair with Pinnacle over 14 days
instead of 120, since far more rows are stored. The rule for when Betfair's price counts and the variant's rule are the same as before.

**Tested.**
- Live dry run 09:05 UTC, nothing stored, 1 call to Pinnacle and 5 to Betfair: 89 coming matches, Pinnacle odds for 51 (20 before) and Betfair
  for 33 (0 before). Every pair was read by eye, none was wrong, and no match at a time the source covers was left out. The rest is not
  priced by the sources yet or lies more than 36 hours away.
- Betfair's price passes the rule for 10 of 10 in Premier League, 12 of 12 in Championship and 0 of 11 in A-League, where too little is matched.
- The real code on the kickoffs of the last 60 days with invented answers, 627 matches: Betfair a day before for 100 % and close to kickoff
  for 98 %, at least 50 of 250 calls left each month. With every 15th match missing at Betfair: 38 left.
- `tests/v2`: 1,044 passed, 29 of them in `test_other_books.py`.

**Not proven, limits.** Betfair had no markets for Eredivisie and Brazil, so their competition numbers have not been seen to work. bet365 still
depends on OddsPapi, so decisions from the variant stay few until 26 January.

**First live run.** 26 December 09:09 UTC, run 51926082729, succeeded. Read back from the database: 84 new prices, Pinnacle for 51 matches in six
leagues and Betfair for 33 in three, 22 of them passing the rule. Expected goals differ by 1.4 % (sd) between the two, as measured before.
No reading close to kickoff has been stored yet: UNPROVEN until the first match comes within 150 minutes of a run.

**Next.** Read back the first Betfair prices close to kickoff, then check the two leagues when they start again.

### 2026-12-26 - Odds from bet365, Pinnacle, Betfair and unibet.com: published, first live run done

**Objective.** Use the odds APIs subscribed to at RapidAPI: compare Unibet with other bookmakers, a copy of 218 that uses their odds, and
CLV against them. Pinnacle and Betfair have no Swedish licence and are a reference only.

**Status.** Published to main as `ef283da`. Collection: VERIFIED live for links and Pinnacle, PARTIAL for Betfair prices, bet365 and CLV (none stored yet). Shots and shots on goal: UNPROVEN, no history exists. Corners as a
closing signal: failed its gate. Better forecasts from the variant: UNPROVEN. 218 unchanged.

**Sources, live answers on the free plans.**

| Source | Free | Has | Used for |
|---|---|---|---|
| OddsPapi (`odds-api1`) | 250 a month, $19 for 10,000 | bet365, Pinnacle and unibet.com in one call, time per price, SofaScore's match id, opening and closing for played matches. Shots and corners per team and match. No shots on goal totals | main source |
| Pinnacle Betting Odds | 550 a month | goals and corners of every coming match in one call | fresh goal odds |
| BetsAPI (`betsapi2`) | 24 a day | bet365 shots on goal and shots, over and under, match and team | shots on goal |
| Pinnacle closing lines (laxity) | 500 a month | opening and closing 1X2, 2.5 goals, handicap since 2024. Pinnacle mostly withdrawn from autumn 2025 to January 2026 | not used, 241 already tested closing goal odds |
| Betfair Exchange (`betfair-exchange`, rapidapi-org1) | 250 a month, $5.50 next | back, lay, money matched and time of the last trade. 1X2, goals, corners per match, shots on target per player. No shots per team or match | goal odds |
| Betfair Betting API (APISphere), Betfair Exchange API (Fairodd) | - | the first answers "Base URL is missing", the second 502 | not usable |
| Odds Feed | 500 a month | 1X2, goals, handicap. Its "volume" is Pinnacle's highest stake (10,000 and 1,000, the same as in Pinnacle's own answer), not money matched. Betfair is there with back odds only | not used |
| Odds-API.io | 100 a day | every path answered 404 | not usable |

**Betfair.** The rule for when its price counts was written before any comparison: back and lay on every side, spread at most 0.04 on 1X2 and
0.03 on 2.5 goals, at least 1,000 pounds matched on 1X2 and 100 on 2.5 goals. Built in if half of the matches inside 36 hours pass.

| Read 26 December about 02:00 UTC | Premier League | Championship | A-League |
|---|---|---|---|
| Matches inside 72 hours | 10 | 12 | 4 |
| Median matched on 1X2, pounds | 83,318 | 6,111 | 1,609 |
| Median matched on 2.5 goals, pounds | 2,607 | 160 | 11 |
| Pass the rule inside 36 hours | 8 of 8 | 4 of 12 | 0 of 3 |

- 12 of 23 pass, just over the limit. Only 3 of them were 18 to 36 hours away, where the variant decides, and 1 passed. Spain, Italy, Germany and
  France had no match inside 36 hours. Eredivisie and Brazil had no markets, so they are left out.
- Corners: at most 167 pounds on a line for Aston Villa - Leeds. Too thin to use.
- Money close to kickoff is UNPROVEN: no match was closer than seven hours. The job stores it.
- Expected goals in the same minute, per team: Betfair against Pinnacle sd 1.5 % (14 matches), both against Swedish Unibet sd 3.2 to 3.3 %
  (12 matches), no lean. Total goals 0.8 %, 3.0 % and 2.9 %. Pinnacle's margin is 3.3 %, Betfair's spread 1.2 % on 1X2.
- Age of the price, median: Betfair 44 minutes since the last trade in the older of its two markets, Pinnacle 113 since the last change.
- The rule said: below 1 % a reserve, above it an average. So the variant uses the average of Pinnacle and Betfair, one of them when the other is
  missing, then bet365. Fixed before the first stored decision. No result says that this forecasts better: UNPROVEN.

**Test.** The protocol was locked before the download (sha256 `e6d250862af5`). 200 matches from September to December, 200 calls, one account.

| Question | Result | Verdict |
|---|---|---|
| Does bet365's shot price tell where Unibet's goes? | OddsPapi has shots only from 20 December, 14 matches | UNPROVEN |
| Same for corners, bet365 | squared error -174 [-407, +58] against no move, -132 [-273, +8] against 218 alone, 128 judged | gate missed |
| Same for corners, Pinnacle | -86 [-255, +83] and -57 [-151, +37] | gate missed |
| 218 with the average of the books' counts | +2.3 bp, z +0.3, 200 matches (corners -0.5 bp) | UNPROVEN |
| Unibet corners that pay more than bet365 without margin | 37 bets: Unibet moved our way 73 %, away 16 %, CLV +4.3 %, but -3.0 % against bet365's last fair price and -29 % ± 15 in money | not a bet |

Placebo for corners: with another match's odds the gain disappears (0 of 40 as good, both books). The signal is real, about a third of the
gap to bet365 is closed by Unibet, but it is not large enough to pass. The 200-match limit stands, the gate is not tried again on these.

**Insight.**
- Swedish Unibet (`ubse`) pays 7 to 12 % less on shots than unibet.com on the same line. Corners are the same. unibet.com also shows the
  under, so the margin can now be measured instead of guessed. On Aston Villa - Leeds the best shot price was -13 % against bet365 without
  margin, shots on goal -5 %, corners -3 %.
- The counts of the books lie within 5 % of each other on that match. bet365's shot count is 1.9 % above ours for Unibet (14 matches), which fits an
  estimated add-on that is a little too large. 218 corrects its level on results, so it is left alone. The variant therefore removes the
  usual difference first (40 matches). This was added after the test above, so only new matches count for it.

**Changed.** `src/ullebets_v2/odds/other_books.py` and `other_books_format.py`, `src/ullebets_v2/ev_model/other_books_model.py` (version
`average_218_other_books`), `scripts/forward_v2/collect_other_books.py` and `report_other_books.py`, `data/support/oddspapi-outcomes.json`,
four collections (`raw_other_books`, `other_book_links`, `other_book_prices`, `other_book_tips`), workflow `collect-other-books.yml` every
second hour. The page, 218 and the old collections do not read any of it.

**Verified.** `pytest tests/v2/test_other_books.py`: 26 passed. The whole suite `tests/v2`: 1,041 passed. `collect_other_books.py --dry-run` live: 89
matches, 28 linked by id with one call, 21 of them paired with Betfair with two calls, Pinnacle odds for 20. Betfair has no shared id, so league,
kickoff and both names must fit one match only: every listed match was paired with the right one. The decision step ran on saved real answers and live Unibet prices for one
match: three decisions, no bets from either model.

**Not proven, limits.** The quota is spread evenly over the month. OddsPapi gives about four matches a day before links are counted, and one call a day until
the quota is renewed, since this work used most of it. Every match in nine leagues needs roughly 700 calls a month. Shots on goal have no
closing price anywhere, so bet365 is read once more in the last two and a half hours. CLV against Pinnacle or bet365 never approves the variant,
which is fed with their odds. Betfair takes two calls per league every other day at most, then one call for twelve matches, about seven a day.

**First live run.** 26 December 08:55 UTC, run 51924634252, succeeded in 58 seconds. Read back from the database: 4 raw answers, 28 links
(Premier League only), 21 of them with Betfair's ids, 20 Pinnacle prices, 0 Betfair prices, 0 decisions. The key on GitHub has the subscriptions.

- No Betfair price is stored yet by design: it is read together with an OddsPapi reading, or 10 to 150 minutes before kickoff when there is a bet.
- OddsPapi has 23 of 250 calls left until 26 January 2027, 10 of them kept in reserve, so at most one a day for 13 days. The list of matches
  comes first, so Championship and A-League take the next calls. Few readings of bet365 and few decisions before 26 January.
- Betfair has 227 of 250 left and could afford about seven calls a day, most of which this order leaves unused until then.
- Matches in a league without a list yet are not collected at all, from Pinnacle either.

**Next.** The variant against 218 at 300, 600 and 1,000 matches (rule in `collect_other_books.py`), and the closing test
for shots with the same protocol once 100 matches can be judged.

### 2026-12-26 - Championship and Eredivisie published, and a training that stops on rounding

Status: `FAILED` for the training of 218 on GitHub. Leagues and history are live. The repair is tested locally, not published when this was written.

- Published `211a5b2` after Jonas wrote "Publicera". History first: 404 matches written with digest `9c466ed8...` and read back (404 results,
  404 fixtures, 110,887 statistic rows, no duplicates). Then support sync (run 51876758345) and fixtures 26 Dec-2 Jan (run 51876915816):
  36 coming Championship matches stored.
- `FAILED`: the training of 218 stopped twice on GitHub (runs 51877287853 and 51878167447) with "Strength model fit failed: ABNORMAL" in
  `count_model.learn_counts`. The trial on Windows with the same history went through. The previous model stayed in use.
- Repair: `ev_model/steady_fit.py`, installed by both training jobs. ABNORMAL starts again from where the search stood (at most three times)
  and is accepted only if it succeeds or the slope is at most 1e-3. Other failures stop as before. The locked model files are untouched.
- Check on real rows (`rows_last`, shots on goal, 310 fits): difference to the old fit exactly 0; starting again from the end point moves a
  coefficient at most 5e-6; accepted old fits stop at slopes up to 3.5e-3.
- Tests: Python 1,020 passed (483 + 537), five new. The limit was then widened from 1e-4 to 1e-3 and its five tests run again.
- Odds: the job of 01:30 UTC had nothing due. Matches of 26 Dec are read from 09:00 UTC (six hours before), those of 29 Dec from 07:45 UTC.
- Next justified test: that the repaired training succeeds on GitHub and the first Championship matches get odds and bets.

### 2026-12-26 - Two more leagues, Championship and Eredivisie: built and tried, nothing written

Status: `PARTIAL`. Tried with live data read-only. Not published when this was written.

- Objective: more matches with shot lines for 218. Unibet has shots on goal and corners in both leagues, but no total-shots lines.
- Left out: Scotland, Belgium and Champions League have the same lines but were not tested in 306 and need more requests. Championship
  shares its schedule request with Premier League. No shot lines in League One/Two, Serie B, Portugal, Saudi, Europa League.
- Changed: the two league files (no team list, on purpose, see 306), `fixtures/replay.py` (a relegated team gets the key of the league it
  plays in), `odds/aliases.py` (seven names), `support/added_leagues.py` (new), `train_average_model.py`, `resume_checkpoint_processing.py`,
  `watch_closing_window.py`, `tests/v2/test_added_leagues.py` (new).
- Prices of the added leagues from 26 December never reach the weights or the proof of 218. Their results do.
- Fault found by the trial: 138 and 151 have no odds relation for two teams outside the team list (27 of 71 coming matches), and the night
  job stopped with "A forecast is missing". It now uses the chain's own stand-in. So the goal odds move only 146 in those matches.
- The old formulas skip the added leagues: a match costs about 6,200 observations (median, 35 matches), and they do not know the leagues.
  Yellow cards and offsides therefore have no expected value on the match page there.
- History dry run 1 Aug-25 Dec: 404 matches verified, 11 rejected (`half_sum`), 6 not finished. Nothing written.
- Whole night job with those matches in memory: passed. 218 against results since 1 Sept, actual/forecast: shots on goal Championship
  0.979 +- 0.024 (220 matches), Eredivisie 1.009 +- 0.031 (116), the seven 1.008 +- 0.014 (601). Corners 1.018, 0.950, 1.017.
  Forecasts of the seven leagues moved 0.3 % (median). These matches were seen when the setup was chosen, so this is no forward evidence.
- Bets on Unibet's odds 26 Dec 01:11 UTC: all 36 coming Championship matches have a forecast, 25 have odds, 13 bets, all shots on goal,
  none on corners. 9 of the 13 are matches where the odds move only one of three parts. Largest: Cardiff over 4.5 away to Southampton,
  +42 %, raised by a recent match with 18 shots on goal.
- Tests: Python 1,015 passed (473 + 542). No frontend change, so its tests were not run again.
- `UNPROVEN`: that 218 beats the price in these leagues. Eredivisie has no odds before 8 January, only names tested.
- Next justified test: after publishing, that the first Championship matches get odds, bets and results.

### 2026-12-26 - A start page: matches, best bets, odds expected to fall and both records

Status: `PARTIAL`. Tested locally with live data read-only. Not published when this was written.

- Objective: one page that says what to play, which matches there are and how it has gone, with the closing model in a column of its own.
- `/` showed the bets page through a redirect and is now `StartPage`. The bets page is unchanged at `/spel`, and no page was removed.
  Order on a computer: matches of the day (or the next day with any), best bets of 218, tips of the closing model. On a phone the best bets come first.
- Best bets: one per match and statistic, the newest, highest expected value first. The number beside a match counts these, not bets of the older model.
- Two records: 218 (won, result, units, beat the last odds) and the closing model (how many tips beat the last odds and by how much on
  average, wrong tips included), per statistic, new matches apart from test S1. The page says that beating the last odds is not profit.
- API: `move` (expected move, already stored) on each closing tip, to sort them. No new writes, nothing changed in what is bet or trained.
- Why the closing model has no tips: `count_model_v1:2026-12-25` was trained before the closing part existed, so it has no `closing`
  field, and stored models are never changed. The dry run `51804335962` with the newer code learned it (1,495 matches for corners, 1,405 for
  shots on goal and 761 for shots). Tips are only made on the first odds of a match, so matches already seen never get one.
- Looked at 1280 and 375 px, with live data and with pretended closing tips in a local preview. Nothing stored.
- Tests: 541 + 463 = 1004 Python and 70 + 76 = 146 frontend tests passed; types, lint and build clean.
- Unproven: the closing model on new matches, 0 tips. Next justified check: that the model trained 2026-12-26 has `closing` and that the
  next match with first odds gets a tip.

### 2026-12-26 - Every line 218 finds worth playing, in a list of its own

Status: `PARTIAL`. Tested locally with live data read-only. Not published when this was written.

- Objective: see and grade all plus lines of 218 by odds, without mixing them with the bets that count.
- No new writes, no change in what is bet and none in training. Every decision already stores all lines with odds and chance (`quotes`),
  and every grading stores the count of each team (`counts`). `read_api/plus_lines.py` puts them together at `/api/v1/plus`.
- `average_model.plus_lines` holds the limits of rule 230 (over, shots and shots on goal, odds 1.5-4, value above zero). `choose` takes the best of them as before.
- Page: Spel, choice "Alla plus-spel", with filters for odds (1.50-2, 2-3, 3-4), graded or not, time and type. The table compares our chance
  with how often it happened, counts matches as well as lines, and shows the bets that count on a row of their own.
- Live data: Adelaide has 5 plus lines, 1 of them the bet. Graded look checked with a pretended result in a local preview, nothing stored.
- Insight: lines in one match win and lose together, so intervals go by match. Three spans times filters will always show a lucky one.
- Tests: 541 + 463 = 1004 Python and 140 frontend tests passed; types, lint and build clean. Looked at 810 and 375 px.
- Unproven: everything about results, 0 graded. Next justified test: our chance against the outcome at about 300 graded lines from many matches.

### 2026-12-26 - Chance of 1X2, over 2.5 and both teams to score before kick-off

Status: `REJECTED`, all three. The live 1X2 chance is now limited to the minutes it was tested in. Not published.

- `scripts/offline_v2/test_goals_before.py`, read only, nothing fitted: the goal count of the live test at minute 0, red cards kept in.
  Gate written before the only run: z >= 3 against two average teams and at most 5 points off in every fifth, on 691 matches from 2026-09-15.
- 1X2: z 6.34 but the top fifth said 57.0 and 62.3 came true, 5.3 points off, so it failed on the second part. The limit was not moved.
  Over 2.5: z 1.19, 7.8 points off. Both teams to score: z 0.09, 10.3 points off. The count tells teams apart, not matches with many goals.
- The 1X2 matches were already used in the live test, so that part was never fresh evidence.
- The live panel started at minute 0 and would have shown the chance that failed here. It now shows it from minute 15 to 75 only and says
  why outside that. Test added to an existing one; frontend 144 passed (33 files), tsc, eslint and build clean. Seen at minute 80 at 390 and 1366 px.
- Next justified test: 1X2 before kick-off unchanged, on at least 300 matches after 2026-12-26.

### 2026-12-26 - Phone faults on the match and model pages, and a wrong scale for the first goal

Status: `VERIFIED` on local servers, not published. Frontend only.

- Earlier notes that say "no overflow" measured the whole page only, and the page hides what sticks out. Every element's right edge is
  now compared with the screen. That found faults at 390 px that the old measure missed; three of them are live today.
- Live today: "Väntat i matchen" pushed the away team off the screen when the names are long (table 408 px in 360). Names now wrap.
- Live today: the first goal's axis ended at minute 45 although 65 of 571 averages are later, up to 87. It now runs to 90. Three of its
  four dots had the same colour and it had to be scrolled sideways. Now one row per event, the team's colour, filled for scoring first.
- Live today: the model tables hid their result columns on phones. They now stack like the bet tables.
- The page's shortcuts got "Väntat" and "Kort", and all seven fit on one row at 390 and 360 px.
- Measured at 390 px on 16 addresses and the match page's three tabs, the match page also at 360 px. The only thing still wider than the
  screen is the table of all teams on Statistik, which scrolls sideways on purpose with the team name fixed.
- Same check at 768 and 1024 px, now also for text cut off inside its box: long team names were cut in the match header and on Översikt
  and the league page, and the closing-odds text on Historik. They now wrap. Two tables 11 and 16 px too wide on the match page now fit.
  All seven league pages rechecked at 390 px after the change: nothing cut off or outside the screen.
- One full run had two team-page tests over 5 s while the computer was busy; the next run, with nothing beside it, passed in 18 s.
- Tests: frontend 144 passed (33 files), tsc, eslint and build clean. The scale test was changed from 45 to 90 on purpose. Python is
  unchanged since 1,032 passed. No database writes.

### 2026-12-26 - Tackles, throw-ins and goal kicks to expect in a match

Status: three counts `VERIFIED` offline and on local servers, not published. Saves `REJECTED`.

- `scripts/offline_v2/test_more_match_counts.py`, read only: the forecast behind "Väntat i matchen" tried on four new statistics. How hard to
  pull toward the league was chosen on 372 matches before 2026-09-15, checked on 692 to 693 later ones. Gate written before the only
  run: less squared error than the league mean with z >= 3, and every fifth at most 6 % or two standard errors off.
- Passed: tackles z 6.15 (10.5 % less squared error), throw-ins 4.52 (6.8 %), goal kicks 6.64 (6.3 %). Lowest and highest fifth,
  forecast/real: 13.90/14.48 and 18.81/19.32, 16.00/15.85 and 21.85/21.48, 6.51/6.36 and 9.28/9.52.
- Saves failed on the lowest fifth (2.45 forecast, 2.69 real) although z was 3.59, so they are not shown.
- `NEXT_COUNTS` in `teamprofiles/habits.py`, `COUNT_NAMES` in `habits.ts`. They show on the match page and under Statistik, "Kommande
  matcher". The texts say that over and under chances failed for fouls, cards and offsides and are not tested for the new ones.
- All 146 teams get the three counts when profiles are rebuilt locally. Live only after publishing and a profile run; until then the
  three choices on Statistik say that there is nothing to show yet.
- Tests: Python 1,032 passed, frontend 144 passed (33 files), tsc, eslint and build clean. Statistik seen at 1366 and 390 px, the match
  page at 1366 px, no overflow.
- `UNPROVEN`: any value against odds, and whether a bookmaker counts tackles the way our source does.
- Next justified test: rerun all of it unchanged after at least 300 new matches.

### 2026-12-26 - Live chance of 1X2 on the match page

Status: 1X2 `VERIFIED` offline and on local servers, not published. "At least one more goal" `REJECTED`.

- `scripts/offline_v2/test_live_goals.py`, read only, gates written before the only run: each part must beat the same count with two
  average teams (z >= 3 per match) and be at most 5 points off in every tenth with 150 rows or more. Checked at minute 15, 30, 45, 60, 75.
- Data: 1,486 matches, 1,206 with a full goal path, 280 with a red card left out. Team strength fitted on 381 matches before
  2026-09-15 (xG weighs 0.8, trust 6 matches), pace on 308 (more goals late, no effect of leading or trailing). 558 later matches checked.
- 1X2 passed: z 5.07, worst tenth 4.7 points off. More goals failed: z -1.24, worst 6.3 points off, about 3 points too high at every
  minute. Its chance is not shown. The late pace was the highest value tried, so the best one may lie above it.
- Leaving out red cards uses what happened after the clock, so the check covers matches that stay eleven against eleven.
- `teamprofiles/habits.py`: `goals` per team (`goal_rates`). For the last six matches of each league it gave the same goals before the
  match as the test, largest gap 0.0002. `live-goals.ts` runs the test's own steps, equal to it within 0.0001 in 36 cases. A shorter
  closed formula was up to 2.8 points off late in the match and was not used.
- Match page: "Så slutar matchen" in Räkna live, with chance and break-even odds. Hidden for profiles without the new field, so it
  appears live only after publishing and a profile run. Seen at 1366 and 390 px, no overflow.
- Tests: Python 1,032 passed (296 + 202 + 247 + 287), frontend 143 passed (33 files), tsc, eslint and build clean.
- `UNPROVEN`: any value against live odds, which are not stored. Shots so far are not used in the 1X2 chance.
- Review of everything unpublished: the panel now says it was tested between minute 15 and 75 (the slider covers 0 to 85), and the card
  list no longer writes "of 5" for teams with fewer matches. All 146 rebuilt profiles have goal numbers. Frontend rerun: 144 passed.
- Next justified test: rerun unchanged after at least 300 new matches.

### 2026-12-26 - Page names, screen-reader faults and search text

Status: `VERIFIED` locally. Not published.

- Lighthouse 'mobile' on the live site (match, Statistik, Spel, Modell): accessibility 92 on the match page and 100 on the others,
  search 82 on all four, best practices 96 on all four. Speed is not part of this measurement.
- Fixed: every page now names its browser tab (`PageTitle.tsx`; before, all said "Ullebets"), a description in `index.html`,
  a real `public/robots.txt` that allows everything (the rewrite served the web page there), roles in the team comparison table and
  on the first-goal markers, the logo's name, the home/away buttons on the team page, and an h1 on the 404 page.
- Measured again on local servers with rebuilt profiles (match, team, Statistik/Kort): accessibility 100 and search 100 on all three.
  All eleven tested addresses got their own tab name. After the last measurement one `header` element in the table became a `div`.
- Best practices stays at 96 for one reason: the chat widget's script answers 404. It is left until the owner decides.
- Tests: frontend 142 passed (32 files), tsc, eslint and build clean. No Python code changed since the last full run.
- Speed of the live site, one run each as a phone (4G, CPU slowed four times): largest content after 1.74 s on a match page and 1.19 s
  on Spel, layout shift 0.00. Data answers in 0.13 to 0.22 s when cached and 0.5 to 1.9 s on the first call. The data calls in the
  phone runs were cached, so a first visitor waits longer. No change made: both are under the usual 2.5 s limit.
- Next justified check: the same measurement on the live site after publishing.

### 2026-12-26 - The opponent and the venue do not yet sharpen a shooter's chance

Status: `REJECTED` for now. Read only, no page or profile changed.

- Hypothesis: the chance of a shot in the next match (`NEXT_SHOT`, `NEXT_ON_TARGET`) gets better with home or away and how many shots the
  opponent gives away. Gate set before the only run: z >= 3 per match on later matches, every tenth of the forecasts within 3 points.
- `python scripts/offline_v2/test_shooter_opponent.py` on the filled data: 3,414 rows fitted before 2026-09-15, 16,839 checked in 663 matches.
- Both signs together: shots z 2.76 with one band 4.8 points off, on target z 2.85 with 1.7 points off. Both miss the gate.
- The opponent alone gave z 5.14 for shots and 2.22 on target, the venue alone 1.13 and 1.76. Choosing the best of three after the look
  would be a new test on the same matches, so it is not used. Few rows before the split make the weights unsteady.
- Size if it were true: 4.9 points on average for shots, 2.8 on target.
- Side check of the published chances on the filled data: at most 3.1 points off for shots and 3.0 on target, a little low at the top.
  Not a clean check, since their weights were fitted on all matches available on 25 December.
- Next justified test: fit all weights on matches up to 25 December 2026 and check the opponent alone for shots on at least 300 later
  matches, same gate.

### 2026-12-26 - Players who get a card more often than others

Status: `VERIFIED` locally on live data read-only. Not published, nothing written to the database.

- Objective: show the player cards that passed their gate (`scripts/offline_v2/test_player_cards.py`, z 5.39 on 708 later matches).
- `teamprofiles/habits.py`: new `booked` list per team with the formula of the test: matches with a card among the team's last 20, pulled
  toward the position by 38.5 matches, for players seen in one of the last three. Matches whose cards lack names are left out.
- Only players from 0.108 and up are listed, where the top fifth of the test starts (that fifth was booked in 15.2 % of later matches,
  the rest in 8.8 %), and only with two cards or more. The formula reads too low, so no chance or odds is shown, only counts.
- Pages: `BookedTable.tsx` on Statistik (new choice "Kort", with search and league), the match page (five a team, with the line-up
  note) and the team page. Older profiles without the list show nothing, or a short text on Statistik.
- Rebuilt from the live database in memory: 628 players in 145 of 146 teams. Highest: P. I. Ciss, Rayo Vallecano, 10 of 20.
- Tests on top of `10ef25a`: Python 1,031 passed (296 + 202 + 246 + 287), frontend 142 passed (32 files), tsc, eslint and build clean.
  Two team-page tests timed out at 5 s once while local servers ran beside them, and passed in the full rerun without them.
  Statistik and the match page seen at 1366 and 390 px, the team page at 1366 px.
- `UNPROVEN`: any value against card odds. Absent matches count as no card, so a returning player is ranked too low.
- Next justified test: rerun unchanged after about 300 new matches, with line-ups so that absence can be told from no card.

### 2026-12-26 - Pages published, the seven-week hole filled and team profiles rebuilt

Status: `VERIFIED` live. The owner chose to publish, fill the hole and rebuild the profiles.

- Published as `50950b6` on top of model 218 (`b80c0b4`). Merged code before the push: Python 1,017 passed (290 + 225 + 246 + 230 in
  `tests/v2`, 26 others), frontend 137 passed (32 files), tsc, eslint and build clean. The live page served the tested files.
- Filling (`fill_match_events.py --write`, `ullebets_v2`): first 6 matches, read back, then the rest in rounds of 60. All 386 matches
  that lacked something: 357 goals-and-cards and 386 shot maps stored, 743 requests, 0 rejected, 0 absent, never stopped by quota.
  Matches missing either: 386 before, 0 after. Rows only added. The run took about 15 minutes.
- Started after training run `51861909994` had finished (23:13 UTC). 218 therefore gets its half-time scores from the filled goals
  from the next training on, while its proof counts matches from 26 December. The change falls at the very start of that proof.
- Not touched: `match_results_canonical` and `match_stats_canonical`. Their `has_incidents`, `has_shotmap` and `booked_cards` still
  show the state before the filling, so no graded bet changed.
- Profiles: run `51864573925` (`profiles_only`, not a dry run) succeeded, 292 profiles. Live API: 128 of 128 teams have shot maps for at
  least 8 of their last 10 matches and all have expected counts. Before the filling 127 of 146 profiles were below that limit.
- Live pages: one match, coming matches and shooters at 1366 px; that match and 13 more addresses at 390 px. No broken values, nothing
  wider than the screen, expected counts and second-half corners visible.
- Player cards rerun unchanged on the full data: `PASSED`, z 5.39 on 708 later matches (4.94 on 351 before). Top fifth booked 15.2 %
  against 8.8 %, 1.73 times. Forecasts still too low, up to 2.3 points, so a rank may be shown but no chance or odds. Not on the site.
- Found: every page load asks `coastworks-sitechat.vercel.app/widget/chatbot.js`, which answers 404. Not changed.
- `UNPROVEN`: line-ups on a real match, and that any of this beats the odds.
- Next justified test: `report_lineup_coverage.py` after the matches on 26 December.

### 2026-12-26 - Bets of 218 are labelled safer or weak

Status: `PARTIAL`. Tested locally with live data read-only. Not published when this was written.

- Objective: show which bets of 218 still have value if we are a quarter wrong. Rule from result 327, unchanged: the worth of the same
  line when the count lies three quarters of the way from Unibet's to ours. No bet is added, removed or changed.
- `average_model.safe_ev` is stored with every new bet as `safe_ev`, so the label cannot change after the match. For bets stored before
  it, the API works it out from the stored chance (Adelaide United over 5.5: +0.7 %, the same with the model's own spread).
- API: `safeEv` on each bet and `strength` with results for both kinds. Pages: label on every bet, a table on the model page.
  Discord: one more line per bet, saved as a draft in flow `ePgUWLHdmNb7M1nD`, tested there with pinned data and nothing sent.
- History, not forward proof: the 240 bets the stricter rule skips returned -11.4 % [-25.5, +2.8]. It did not pass its own gate,
  so it stays a label and decides nothing.
- Tests: 999 Python and 139 frontend tests passed; types, lint and build clean. Looked at the bets page at 810 and 375 px and the model page at 810 px.
- The repaired training (entry below) also passed a trial on GitHub: 35 coming matches, difference 1.7e-10, nothing stored.
- Unproven: that safer bets do better on new matches. Next justified test: the table on the model page at 300 graded bets.

### 2026-12-25 - Model 218 trains on the matches the archive threw away

Status: `VERIFIED` for the training data. Published on main 2026-12-25 after the owner's yes, given before the numbers were seen
on condition that the gate below held. Stored models and bets are unchanged; the first model with it is made 26 December 02:50 UTC.

- Objective: result 325 for the live model. The archive drops a played match when SofaScore shows 1 for an empty half, when a number
  was corrected between our two captures, or when the kickoff is missing. The first group has few shots, so the loss is not random.
- Change: `scripts/research/forward.py` and `prepare_bench.py` as committed on `modellforskning`, unchanged. The nightly training
  uses both. `prepare_bench.py` also stops zeros of coming matches from counting as played on later days. No pinned file touched.
- Trained twice on one reading of the database, nothing stored. Gate set first: no match lost, forecasts within 1 % in the
  middle and 10 % at most, own check against the research chain passed. Result: 6,990 -> 7,052 played matches, 62 back, 0 lost.
  Forecasts for 35 coming matches: 0.2 % in the middle, 2.2 % at most. Largest difference to the research chain 1.6e-10.
- Weight of 218 beside the price, before -> after: shots on goal first 0.950 -> 0.965, last 0.811 -> 0.792; shots 0.908 -> 0.919 and
  0.917 -> 0.926. Graded matches in the price model: 1,481 -> 1,524 and 1,105 -> 1,138.
- New test `tests/v2/test_mended_archive.py`: the three faults are repaired, real contradictions are still dropped. 984 Python tests passed.
- Grading on the site only reads the whole match, so bets in such matches were already graded. Today's model (`count_model_v1`) still
  trains without these matches: its files are pinned.
- Unproven: better bets on new matches. This removes a bias; it is not evidence of profit.

### 2026-12-25 - The unpublished pages against today's stored data, before publishing

Status: `VERIFIED` locally. Nothing published or written.

- Why: right after publishing, the new pages read team profiles made by the old code until the profile job has run.
- New read API and pages on the live database exactly as stored, only reads. Thirteen addresses at 390 px: spel, matcher,
  statistik (three views), modell, oversikt, auto, watchlist, historik, modell/gamla, systemstatus and one team, plus one match.
  No script errors, no broken values, nothing wider than the screen, no failed resource on the pages checked.
- With the old profiles the expected counts, the corner panel and the new habits stay hidden until the profile job has run, as
  intended. One text was wrong: "Kommande matcher" said that no matches existed. It now says the numbers are made once a day.
- Shooter chances still rest on old matches without a warning until the job has run, as on the live site today.
- Final code: Python 997 passed (248 + 281 + 236 + 206 + 26), frontend 132 passed (31 files), tsc, eslint and build clean.
- Next: the user's choice about publishing. Run the profile job straight after.

### 2026-12-25 - Match page: jump between parts, and the half choice beside the table it changes

Status: `VERIFIED` locally in the browser and by tests. Nothing published or written. No statistics changed.

- Measured at 390 px before: 8,671 px, about ten screens, with no way to jump. The choice of whole match, first or second half
  stood at the top but on this tab changed only the team statistics table, about 5,300 px further down.
- `SectionNav.tsx`: Lagen, Skyttar, Live, Statistik, Ställning. Stays at the top and marks the part being read. Only parts
  that exist are listed. `.workspace-shell` got `overflow: clip` after `hidden`, since `hidden` stops anything from staying.
- The half choice now sits in the heading of the team statistics table. The odds tab keeps it at the top, where it changes
  the odds and the forecast curve.
- Tests: frontend 132 passed (31 files), tsc, eslint and build clean. In the browser at 390 px every part landed 60 px from
  the top, below the menu, with the right mark, and nothing was wider than the screen. Seen at 1366 px too. When clicking on
  within 0.7 s the mark could lag behind; it was right after 2.5 s.

### 2026-12-25 - The second half by half-time score: corners shown, no half-time calculator for corners

Status: the effect of the half-time score on each team's corners, shots and goal kicks `VERIFIED` on later matches. A
calculator with chances for corners `REJECTED`. Nothing published or written.

- `scripts/offline_v2/test_half_time.py`, read-only, 1,234 matches without a red card and with a half-time score, gate set
  before the first run (z >= 3 on matches from 15 September against the same forecast without the score, 578 matches).
  Passed: corners z 6.07, goal kicks 5.09, shots 4.94. Failed: throw-ins 2.66, shots on goal 2.35, offsides 0.36, yellow
  cards -0.11, fouls -0.88. The first start stopped on scores stored as plain numbers, before any result was seen.
- Corners after the break against expected, all matches: two up 0.79, one up 0.82, level 1.01, one down 1.26, two down 1.21.
  Before 15 September the one-down and one-up numbers were 1.20 and 0.88, after it 1.29 and 0.79.
- `scripts/offline_v2/test_half_time_corners.py`: final corners from the half-time score and the corners so far. `FAILED`.
  Team z 2.89 (gate 3), with chances at most 1.4 points off in every fifth. Match total z -1.30: what one team gains the
  other loses. Learned on only 358 team rows. The gate was not moved and nothing was tuned after the run.
- Match page: a panel for corners in the second half by who leads at half-time (`buildHalfTimeCorners`, `HalfTimeCorners`),
  one goal's lead, league mean at the venue x own habit x opponent's habit x the numbers above. It says that it is about the
  teams' corners, not the match total, that it is not tested against live odds and that it does not hold after a red card.
  The page takes the teams' strength from full-match corner habits, the test from second-half corners. Not compared.
- Insight: `raw_results` often holds the score of each half, also where incidents are missing. `goals_by_half` could read it
  instead of estimating. Not done: it would change the average model's input during its forward test.
- Tests: frontend 132 passed (31 files), tsc, eslint and build clean. Seen at 1366 and 390 px.
- Next justified test: rerun the corner calculator when at least 300 new matches exist, unchanged. No live odds are stored.

### 2026-12-25 - Shots when leading, level or trailing: what to expect instead of the raw number

Status: a team's own reaction to the score `REJECTED` again. The team's level times the league's pace `VERIFIED` on later
matches and locally in the browser. Nothing published or written.

- `scripts/offline_v2/test_state_habits.py`, 886 matches without a red card and with goals that add up. A team's own reaction
  was tried for and against in the three states: z between -0.35 and 1.84, gate 3. The first run used five earlier matches at
  the same venue and left 56 to 228 rows, so home and away were joined (244 to 655 rows). The gate was not changed. All six
  failed both times.
- New gate, set before its first run: league pace in the state times the team's shot level must beat both the team's own number
  and the league's pace on matches from 15 September. Passed on 475 team matches: z 5.55 against the team's own number and 3.76
  against the league. By fifths, forecast / real shots: 1.37 / 1.58, 3.86 / 4.21, 6.19 / 6.61, 8.76 / 8.87, 12.71 / 13.11.
  It is a little low throughout. Not tested against odds.
- The site's league pace is the mean of the teams' numbers, the test pooled all minutes. The difference is not measured.
- Third gate, set before its first run: multiplying by what the opponent allows must beat leaving it out, z >= 3, same period.
  Passed on 448 team matches, z 4.75. Fifths, forecast / real: 1.34 / 1.46, 3.83 / 4.12, 6.25 / 6.54, 8.95 / 8.63,
  12.85 / 13.14. The three gates used the same later matches, so they are not independent evidence.
- Match page (`ShotTempo.tsx`, `view-model.ts`): three states of the match (home leads, level, away leads) with both teams'
  expected shots in each, so shots for and against are read together. The large number is the forecast with the opponent, per
  30 minutes instead of per minute, with one scale and the change against level score. The team's own number stays beside it
  as "hittills". Without habits for both teams the page falls back to the team's own number.
  The note about missing shot data is shown above this panel, shots per 10 minutes and first goal, which all need shot data.
- Tests: frontend 131 passed (31 files), tsc, eslint and build clean. Python code of the site is unchanged since 997 passed.
  Seen at 1366 and 390 px.

### 2026-12-25 - Expected goals, possession and corners as habits, half habits are luck

Status: ten habits `VERIFIED` on later matches and locally in the browser. Half habits `REJECTED`. Nothing published or written.

- `scripts/offline_v2/test_more_team_habits.py`: all team statistics, for the team and for its opponents, 1,497 matches, 158 tried.
  Gate set before the run: z >= 4, the same sign before and after 15 September, 1,000 team matches.
- Rejected: the share of corners, shots, fouls and cards that falls in the first half. Only final third entries passed
  (z 4.8). A "strong first half team" is not something to show or bet on.
- Passed and now shown: shots, shots on target and expected goals (both ways), big chances, corners (both ways), possession.
- `scripts/offline_v2/fit_team_habit_trust.py`: how much a team's own mean should weigh, chosen before 15 September. On about
  1,400 later team matches the error is lower than the league mean for all: possession 21.9 %, xG 11.8, shots 10.8, on target
  8.5, big chances 8.0, corners 4.2, corners against only 1.7. This is not a test against odds.
- `teamprofiles/habits.py`: "shots" and "shots against" now come from the match statistics, which are complete, instead of the
  shot maps. They include penalties, which the old numbers did not.
- Pages: three groups, "Skott och chanser", "Spelstil" and "Fouls, kort och offside". Style of play needs shot maps, so it
  carries the note about missing data and is left out of "Det här sticker ut" until 8 of the last 10 matches have a map. Of
  shots, shots on target, xG and big chances only the strongest is told there, since they say nearly the same thing.
- The hole and the models, by reading the code only: the average model (218) reads the half-time score from the incidents in its
  daily run (`goals_by_half` in `ev_model/research/ratings.py`). Where they are missing it estimates it as shots on goal minus
  saves, which that file says is the same in 83 % of matches. So the hole gives it slightly worse input, and filling the hole
  will change its later forecasts somewhat. How much is not measured. No use of incidents or shot maps was found in the count
  model. The training export of the older models uses both. Card settlement needs incidents only from 26 December.
- /api/v1/habits is 748 kB, 132 kB compressed, with profiles calculated locally.
- Tests: Python 997 passed, frontend 130 passed (31 files), tsc, eslint and build clean. Seen at 1366 and 390 px.
- Next: publish and run the profile job with the owner's yes; the new habits exist only after that job.

### 2026-12-25 - Seven weeks without shot maps, player cards tested, referees blocked

Status: hole in goals, cards and shot maps `FAILED` (still open in the database, filling script ready). Honest display
`VERIFIED` locally. Player cards `VERIFIED` on later matches. Referee effect `BLOCKED`. Nothing published, nothing written.

- The hole: `raw_incidents` and `raw_shotmaps` are nearly empty from 31 October to 18 December. November has 18 of 221 matches,
  December 38 of 173. The recovery on 22 December brought back results and team statistics but not these two. Today 386 matches
  lack a shot map and 357 of them also lack goals and cards, 743 requests in all.
- What it does to the published statistics page: "the last 10 matches" of a shooter are the last 10 with a shot map. The median
  team has a map for 4 of its last 10 matches, so the chance shown rests mostly on September and October. Habits built on shot
  maps and first goal are affected the same way. The betting models: see the entry above.
- Display (`teamprofiles/habits.py`, `ShooterTable.tsx`): a team needs a map for 8 of its last 10 matches to get a chance and
  our odds. Otherwise both are "-" with a note that says how many matches are missing. The 80 % limit is a judgement, not a
  tested value. With today's data 127 of 146 profiles get no chance. Takes effect only after publishing and a profile run.
- Filling (`enrichment/events.py`, `scripts/forward_v2/fill_match_events.py`): newest first, only what is missing, raw rows are
  only added, `--write` needed to store. An answer is rejected if goals differ from the result or shots differ by more than 2.
  Stops after 3 failures in a row and leaves 150 requests per key.
- Dry runs against the source: 6 newest matches 12 of 12 answers usable; 17 matches spread over all seven leagues 31 of 31.
  Several keys were already at zero or refused. It is not proven that the quota is enough for all 743 in one go.
- Player cards (`scripts/offline_v2/test_player_cards.py`, gate set before the run): share of matches with a card, pulled toward
  the position, foretells a card in 351 later matches (z 4.94). Top fifth booked 14.9 % against 8.6 % for the rest, 1.73 times.
  Forecasts were always too low, at most 2.2 points per fifth. Not on the site, and no odds or chance should be shown.
- Referees: no names were stored before 26 December, and the source gives career counts as of today, which leaks the future.
- Tests: Python 996 passed (970 in `tests/v2`, 26 others), frontend 128 passed (31 files), tsc, eslint and build clean.
- Next: with the owner's yes, publish, run the filling with `--write`, rebuild profiles, then rerun the player card test on the
  full data before cards are shown.

### 2026-12-25 - Phone layout of bets, old models and team pages

Status: `VERIFIED` locally at 390 and 1366 px. Not published. Frontend only.

- /auto on a phone: the fields of a bet were out of order and the EV was cut off at the left edge. New order: match, bet,
  numbers, result. A row is 233 px instead of 425; the page with settled bets is 13,343 px (open and settled: 22,414 before).
- /modell/gamla: two columns of figures per model, a row is 365 px instead of 548. "Beats closing" no longer has a plus sign.
- Team page: the two charts of 30 standing bars were unreadable under about 1100 px, with labels on top of each other. Below
  1180 px each bar is now a row (name, value, lying bar, percent). The wide chart is unchanged except for larger figures.
  Gaps that round to nothing are "0%", not "-0%".
- One h1 per page (the match list beside the page also had one), country names in Swedish, all small buttons at least 36 px.
- Checked with real La Liga data: no page overflow, no text contrast under 4.5 on team, league, watchlist and /auto.
- Tests: frontend 127 passed (31 files), tsc, eslint and build clean.
- Remaining: initials in the smallest club badge are 6 px when the image is missing.

### 2026-12-25 - Readability review of every page

Status: `VERIFIED` locally at 1366 and 390 px. Not published. Frontend only.

- Measured 12 views (text contrast, page overflow, height of buttons) against live data and saved profiles. Team, league,
  results and watchlist pages were not in the last run; watchlist passed the first.
- The shared muted grey had contrast 3.3 to 3.9 on our backgrounds. `--color-text-muted` is now #7b8a9d, 4.6 or more, and five
  local greys on the match page use it. After: no text under 4.5 except one false alarm (a number beside a thin line).
- Fixed on the system status page: every check was called "Health-kontroll" with "Ingen detalj registrerad" and every audit
  "Audit", because `job_name`, `summary` and `audit_type` were not read. Times are now Swedish time, statuses in Swedish.
- History: "cornerKicks · 1ST · away" is now "Hörnor · 1:a halvlek · Bortalaget", headings and filters in plain Swedish.
- The active link in the older menu row lights up. Small buttons on phones are at least 36 px, one of 27 px on /auto remains.
- /auto and /modell/gamla remain very long on a phone (22,400 and 14,500 px).
- Tests: frontend 126 passed (31 files), tsc, eslint and build clean. One full run timed out on two team page tests while
  the machine was busy; they passed alone and in both later full runs.

### 2026-12-25 - Capture of statistics per player

Status: `VERIFIED` as a dry run, not published, nothing stored. Player habits `NOT STARTED`.

- Own branch `spelarstatistik` from origin/main, separate from the unpublished statistics pages: `src/ullebets_v2/player_stats.py`,
  `scripts/forward_v2/capture_player_stats.py`, collection `raw_player_stats` with a unique `match_key`, tests.
- Newest finished matches without a document first, at least 12 hours after kickoff. A match is kept only if both teams have
  11 or more players with minutes and the players' fouls equal the team's. Written once, never replaced.
- Writes only with `--write`. Leaves 150 requests on every key, uses only the first provider, stops after 3 failures in a row.
- Checked: all 35 sampled matches usable, live dry run with 3 matches usable, `raw_player_stats` still absent afterwards.
  57 kB per match as JSON, about 80 MB for the 1,486 matches that qualify, before compression.
- Tests on that branch: 266 + 279 + 210 + 208 + 26 = 989 passed (5 new).
- Unproven: how much quota the keys have together, so how many days a backfill takes. Matches that are rejected are asked
  again on every run.
- Next, after the user's yes: publish, run the backfill, then add the script to the nightly job.

### 2026-12-25 - Comparison with other football statistics sites

Status: `PARTIAL`. Feature pages of three sites read, nothing tested as a user. "Best site" remains `UNPROVEN`.

- Read: playerstats.football/features, statshub.com/prop-finder/hit-rates, scoutingstats.ai/player-props. FootyStats refused
  the page (HTTP 403) and is not assessed. "Not stated" below means not on the page read, not that it is missing.
- They have and we lack: fouls, tackles and cards per player (at least two of three), odds from several bookmakers
  (StatsHub, ScoutingStats), alerts (PlayerStats) and a bankroll tool (ScoutingStats).
- We have and none of the three pages states: statistics by game state, and a published record against the closing odds.
- Data insight: the lineup source returns statistics per player after a match. One saved response of a played match had
  minutes, fouls, was fouled, tackles, offsides and shots for the 30 players who took part. We only call it before kickoff,
  so this is never stored. Unibet's saved odds include "Player's fouls conceded". `raw_incidents` holds 3,911 yellow cards
  with a named player from 1,185 matches, but no minutes to divide by.
- No database writes, no code changed.
- Coverage sampled the same day: `VERIFIED` for the sample. Five played matches in each of the seven leagues, 2025-10-08 to
  2026-12-21, 35 requests, no database writes. All 35 answered with minutes for 13 to 16 players per team. Player sums
  against our team statistics, 70 team rows: fouls 70 equal, shots 70 equal, offsides 68 equal and 2 without a team value,
  tackles 63 equal and 7 up to 3 apart (A-League and Brasileirao only). The 90 % gate above is passed.
- Quota: the key used went from 206 to 172 requests left. A backfill of all 1,542 matches needs one request each and shares
  the quota with the daily jobs, so read what every key has left first and spread it over several days if needed.
- Next: a fetch after each match and a slow backfill into their own collection, after the user's yes. Then test which
  player habits last from match to match, with the same gate as the team habits.

### 2026-12-25 - Expected fouls, yellow cards and offsides per team

Status: expected counts `VERIFIED` locally on later matches. Over/under chances `REJECTED`. Not published.

- `scripts/offline_v2/test_match_counts.py` (new): league mean at the venue + the team's own gap + the gap its opponent
  draws, each pulled toward the league. Spread fitted before 2026-09-15, checked on 660 to 693 later matches.
- Gate set before the first run: log loss below the league mean with z >= 3 and over chances at most 3 points off in every
  fifth. The whole gate `FAILED` for all three: the ranking part passed for team counts, the chances did not (up to 7.2
  points off, noise about 3). The 3-point limit was close to the noise, but it was not moved afterwards.
- Team counts with both gaps simply added: fouls z 7.55, offsides 5.99, yellow cards 3.24. Lowest and highest fifth,
  forecast against real: fouls 9.48/9.77 and 13.73/14.26, offsides 1.31/1.25 and 2.57/2.54, cards 1.57/1.73 and 2.51/2.71.
  Fitted weights gave the same (7.85, 5.29, 3.72). Totals: fouls 5.66, offsides 2.57, cards 2.47, so no totals are shown.
- Shown on the match page as "Väntat i matchen" with the league's normal beside it, and a line saying that chances failed
  and that the referee is not included. Showing the count alone was decided after the test. Data in `specials.habits.nextCounts`.
- Cards came out about 5 % higher and fouls 2 % higher than forecast this autumn.
- Viewed at 1366 and 390 px without overflow.
- Tests: Python 247 + 302 + 192 + 222 + 26 = 989 passed, frontend 124 passed (31 files), tsc, eslint and build clean.
- "Kommande matcher" on the statistics page lists every team's expected count in its coming matches, furthest above the
  league first, with a choice of statistic and league and a line saying it is no betting tip. Frontend only, from the data
  above and the schedule. Viewed at 1366 and 390 px without overflow; frontend 125 passed, Python unchanged since 989 passed.
- Review before publishing. Fixed: "Väntat i matchen" also showed for played matches, whose result is already in the
  habits; it is now hidden once the match is finished. Test added, frontend 126 passed, tsc, eslint and build clean.
- The site's own `_next_counts`, rebuilt for every matchday since 2026-09-15 from earlier matches only: squared error below
  the league mean with z 7.92 (fouls, 693 matches), 5.86 (offsides, 661) and 4.24 (cards, 673). Lowest and highest fifth,
  forecast against real: 9.86/9.82 and 14.08/14.12, 1.29/1.23 and 2.51/2.50, 1.64/1.75 and 2.53/2.66. Same matches as the
  test above, so this checks the code, it is not new evidence.
- The lineup projection ran on the real MongoDB server with `$documents` and saved source responses (no writes): same lineup
  as in the tests, 116 kB cut to 6 kB. Match detail against the real database, collections still empty: 0.4 to 2.4 s.
- Next: test the referee's career cards per match on top, once a few hundred matches have a saved referee.

### 2026-12-25 - Fouls, cards and offside among the team habits, and records against the line

Status: habits `VERIFIED` locally on live data read-only. Record against the line `REJECTED` as a betting signal. Not published.

- Objective: more useful statistics from data already stored, same seven leagues.
- `scripts/offline_v2/test_team_lines.py` (new): does a team's record against Unibet's line foretell its next result against
  the line? 623 matches 2026-07-29 to 2026-12-21, 5,846 lines, gate z >= 3 and same sign in both halves. Failed for corners
  (own z -1.21, against -0.11), shots on goal (-0.19, +1.58), yellow cards (-0.78, +0.40) and shots (+0.38, +2.92). So
  "over in five of the last six" says nothing we can use there, and the site does not show it.
- Offsides passed (own z +3.43, against +4.96; about 9 points more overs after a good record), but it is no bet: Unibet
  sells only overs and test 291 found -26 to -77 % on them. Ten combinations were tested.
- Offsides, shots on goal and shots have no under price per team, so one margin per statistic was fitted on the same matches.
- `scripts/offline_v2/test_team_habits.py` now also tests fouls, yellow cards and offsides on the matches with shot maps.
  Passed: fouls (z 10.66), opponents' offsides 8.51, opponents' fouls 6.95, opponents' yellow cards 4.76. Failed there: own
  yellow cards 2.77 and own offsides 2.57. Those two passed on all matches with statistics (4.59 and 3.47), but were left out
  because the stricter run is the rule for this page.
- The four are in `specials.habits` (`teamprofiles/habits.py`) with a choice between "Skott och mål" and "Fouls, kort och
  offside" on the statistics, team and match pages. The choice is hidden until the nightly profile job has written them.
- Examples: Aston Villa 3.6 opponents' offsides per match (league 1.8), Barcelona 3.9 (2.0), both first in their league.
- Viewed at 1366 and 390 px without overflow.
- Tests: Python 247 + 302 + 192 + 222 + 26 = 989 passed, frontend 123 passed (31 files), tsc, eslint and build clean.
- Unproven: any betting value in the four habits. They describe teams; they were not tested as bets.
- Next: a fouls or cards forecast needs the referee, who is saved from 26 December.

### 2026-12-25 - Lineups and referee on the match page

Status: display `VERIFIED` locally with real source responses. Not published. Saved lineups before kickoff `UNPROVEN`.

- Objective: show what the existing capture (`src/ullebets_v2/lineups.py`, unchanged) will save from 26 December.
- `src/ullebets_v2/read_api/lineups.py`: match detail now has `lineup` (a confirmed one first, otherwise the newest
  preliminary one) and `referee` (career yellow cards per match as saved before kickoff). Both are null until captured.
- Match page: formation, starters by position, missing and doubtful players, and referee. Each shooter is marked with
  what the lineup says. Players who are out go last without a chance or odds. The chance itself is not adjusted for
  starting or sitting on the bench; that effect is not measured.
- Source check, four requests, no database writes: Everton - Sunderland and Aston Villa - Leeds preliminary, eleven
  starters each; Chelsea - Aston Villa (played) confirmed, eleven starters and nine on the bench; referee named for
  Everton - Sunderland. Lineup player ids matched the ids in our shooter table.
- Viewed with those responses in memory at 1366 and 390 px, no overflow. `raw_lineups`, `lineup_prices` and
  `raw_match_details` were still empty at 21:05.
- Tests: Python 247 + 302 + 192 + 221 + 26 = 988 passed, frontend 121 passed (31 files), tsc, eslint and build clean.
- Added a tab icon (`frontend/public/favicon.svg`). The missing one was the unexplained 404 in the console.
- Limit: the capture starts 80 minutes before kickoff, so the page shows no lineup earlier than that.
- Next: after the first matches on 26 December run `scripts/forward_v2/report_lineup_coverage.py` and open one of them.

### 2026-12-25 - Shot odds read when they open, bets to Discord and a daily proof

Status: `PARTIAL`. Published on main 2026-12-25 (`b80c0b4`) after the owner's yes, and the Discord flow switched on. The proof ran on
GitHub 23:13 UTC, is stored and is served by the live API (0 matches, as it should be). The first Discord message is not confirmed.

- Objective: three improvements the owner chose. No model, bet rule or stored data changed.
- Shot odds: a capture due the night before Unibet opens its shot lines now waits for them (`shot_lines_wait` in
  `checkpoints/policy.py`, `hold_until_shot_lines_open` in `checkpoints/service.py`). Weekend and Monday matches: Thursday 07-11
  UTC. Tuesday to Thursday matches: Monday 07-11. Friday matches: Tuesday 11-16. A match without shot lines is stored when the
  window ends. The same three captures as before, so no more data. The schedule guard asks for odds every 35 instead of 70 minutes
  Monday and Thursday 07-11 UTC.
- Count on stored captures since 1 October: 126 of 267 matches would have had their first shot price earlier, median 23.8 h.
  Assumes the lines open at the table's hours (research 285). Simulated on 35 coming matches: 20 read at a new time, 0 captures lost.
- Cost: corners, goals and results odds for those matches are also read some hours later at that checkpoint.
- Discord: n8n flow `ePgUWLHdmNb7M1nD`. Every 10 minutes it announces new open bets of 218, one message a match, each
  line once, none older than 3 h. Test run with pinned data succeeded, nothing was sent. Storage policy settings read back: PASS.
- Proof: `scripts/forward_v2/measure_proof.py` runs the research script `forward_proof.py` unchanged after the nightly training
  and stores one derived document a day in `count_proofs`. The model page shows both amounts. Limit 20, matches from 26 December.
- Check on the nightly tables with an earlier start (20 October, matches the model was chosen on, so NOT a proof): results 2.77
  after 203 matches, price move far beyond 20 after 158. Research tables gave 3.17 after 205; they hold the repair of lost
  matches (325), which the nightly training does not have. Left out here because it changes how 218 is trained.
- Tests in a clean copy of `00fa05d`: 978 Python tests and 120 frontend tests passed; types, lint and build clean. Looked at the
  model page at 810 and 375 px.
- Unproven: that 218 knows something the price does not on new matches, and any profit. Next justified test: after publishing,
  that Monday 28 December 07-11 UTC stores shot prices for the matches on 29-31 December, and that `count_proofs` has a row each night.

### 2026-12-25 - Model 218 is the model the site opens on

Status: `VERIFIED` live. Published on main 2026-12-25 (`087b48c`) after the owner's yes. No bets, models or stored data changed.

- Objective: show 218 first everywhere, keep today's model one click away. Reason: result 283, where bets only today's
  model wanted returned -11.4 % [-36.9, +15.7] on 91 bets and its value beyond 218 was -0.07 +/- 0.23 true. Historical, not forward proof.
- Frontend only: order and names in `domain/count-bets.ts`, `ModelChoice`, `useModelChoice` (no choice = 218, `?modell=dagens`
  = today's model, old `?modell=218` links still work), `BetRow`, `ModelOverviewPage`, `BetsPage`, `BetBuilder`.
  `shot-forecast.ts` (live shot calculator) now starts from 218's expected shots when they exist.
- 218 has no values for corner halves (14 of 63 modelled lines in Ipswich - Brentford). The page says so and points to
  today's model. A match 218 never priced opens on today's model with a note, so no EV disappears.
- Tests in a clean copy of `da766aa`: types, lint and build clean; 59 + 59 frontend tests passed. One team-page test timed
  out at 5 s while the build ran beside it, and passed alone twice and in a full rerun of its half.
- Looked at: bets, model and match backtest at 810 px, bets and backtest at 375 px. First bet of 218 is stored: Adelaide
  United over 5.5 shots on goal at 1.63, 25 December 21:10 UTC.
- Unproven: forward profit of either model. Next justified test: that the Adelaide bet is graded after 27 December.

### 2026-12-25 - Team habits, shooters, live shot calculator and a cleaner site

Status: `VERIFIED` locally against live data read-only. Published on main 2026-12-25 after the owner's yes.

- Objective: find new statistics in data we already store, for the seven leagues we have, and make the site better.
- Habits (`src/ullebets_v2/teamprofiles/habits.py`, `specials.habits` in the nightly profiles). 48 candidates tested on
  1,150 matches with `scripts/offline_v2/test_team_habits.py`, gate z >= 3 and same sign in both halves. Passed: shots
  (z 10.4), header share 6.7, set-piece share 6.6, shots against 6.4, first goal 4.5, early shots 4.1, counters 3.8, early
  shots against 3.2, opponents' share from the box 3.2.
- `REJECTED`: a team's own shot pace when leading, level or trailing (z about 0), xG per shot, yellows per foul, late
  shots, goals minus xG. The score effect is real for the league as a whole: trailing by one 1.13 of normal, leading by
  one 0.85. The match page now says so beside the team figures.
- Shooters: chance of a shot and of a shot on target next match, from shots, streak and position. Against a rule with the
  streak only: z 4.25 and 3.19 on later matches.
- Live shots (`scripts/offline_v2/test_live_shots.py`): clock, score and shots so far give the final count. 305 unseen
  matches, log loss 2.5152 against 2.5614 before kickoff (z 4.05), at most 2.4 points off. `REJECTED` for shots on target
  (3.1 points off in one band), so not shown.
- Shooter chances against stored Unibet prices (`scripts/offline_v2/test_shooter_prices.py`, over 0.5, last capture before
  kickoff, matches from 2026-09-15, rule fitted before that): `FAILED` the gate of 300 picks, return above 0 and z >= 2.
  Picks where our chance x odds > 1.05, absent players as losses / left out: shots 34 picks -23.4 % / 24 picks +8.5 %;
  on target 365 picks -22.9 % (z -2.46) / 259 picks +8.6 % (z 0.69). Unibet refunds absent players, so the truth lies
  between. Beside the price our chance adds z 2.0 and 2.45 (strict), under the 3 used elsewhere. The page no longer says
  that higher odds than ours means value. The live calculator cannot be tested: no stored price is later than kickoff.
- Compared with StatsHub, FootyStats and Sofascore through their public pages (partly readable; Adam Choi showed only a
  title). StatsHub was the only one found with player hit rates against a chosen line, so the shooter tables now have over
  0.5, 1.5 and 2.5. The higher lines show hits only, since no chance was tested there. "Best site" is `UNPROVEN`.
- Pages: new `/statistik` (teams and shooters); match page shows what stands out, habits, form against the opponents met,
  shooters and the calculator; team and league pages rebuilt; smallest text 11 px; one colour per team, grey for/against.
- Errors found and fixed: the live league page's statistics table was always empty (the API used the wrong reader);
  "Lika" in shot tempo was always empty (wrong key, `drawing` for `tied`); league pages listed last season's teams in six
  of seven leagues; negative ROI and CLV were green on `/auto`.
- Speed from this machine, old and new code: matches 2.9-3.3 to 0.6-1.1 s, team 0.99 to 0.52 s, league 6.0 to 2.1 s cold.
- Tests: Python in four parallel parts `984 passed` (193, 244, 246, 301); `npx vitest run` `115 passed` in 29 files;
  `tsc -b`, ESLint and `npm run build` clean. All pages viewed at 1366 and 390 px without sideways overflow or errors.
- `UNPROVEN`: that any of this beats the odds. Line-ups are not stored, so an absent player counts as no shot.
- Published as `6e5d204`. Profile job `51831568478` succeeded on that commit (not a dry run); the live API then returned
  128 teams and 1,023 shooters dated 2026-12-25.
- Found live and fixed: `/api/v1/habits` took 27 s the first time and 16 s uncached, close to the 30 s limit. The earlier
  time had been measured on local files. Finding the newest day read every saved day of a league; it now looks at the last
  14 days first. 0.7-0.9 s against the live database, same 128 teams. Python 984 passed.
- Next justified test: the shooter picks again once line-ups are stored, so that refunded bets can be told from lost ones.

### 2026-12-25 - Model 218 beside today's model, odds moves, Unibet links and hit history

Status: `VERIFIED` live (`b2e984a`, `e17d3e7`). Bets of 218 are `PARTIAL`: the job runs without error, but none is stored yet.
Whether 218 beats the closing odds or makes a profit is `UNPROVEN`: its forward test starts with the first match after publishing.

- `average_218` is trained by its own night job (`train_average_model.py`, 02:50 UTC), stored as one immutable document per day in
  `count_models` and places its own paper bets with rule 230 (over on shots and shots on goal, odds 1.5 to 4). An error in 218 never
  stops today's model. The alarm and the schedule guard watch the new job.
- A stored bet always stands. Before, a later last-window price without a bet could make the page drop the earlier bet of that window.
  Nothing was ever deleted from the database.
- New `/api/v1/prices/<key>`: every captured odds per line, the exact Unibet address of the line, and both teams' earlier counts.
- Pages: hover or tap on odds shows a graph and all captures, with our bet marked. Lines in the backtest open that line at Unibet in a new tab.
  New column "Gick över" with the earlier matches. Model choice on Spel, Modell and backtest, and a comparison on prices both models have judged.
- Moved: the detail that opened below a clicked line is now in the hover panel. Removed: the badge "Preliminärt", since a placed bet now stands.

Tested:

- Full night job on the real database with `--dry-run`: 8 min 57 s, 35 matches, largest difference to the research chain 1.7e-10.
- Against the research code on stored prices: 93 means, largest relative difference 0.043 %. 31 bet decisions, all the same bet.
- Python 425 + 524 passed. Frontend 51 + 55 passed. Type check, lint and production build pass.
- Local preview on live data at 810 and 375 px: Ipswich - Brentford has 27 of 27 shown odds with an exact Unibet address, over 9.5 shots on
  goal 18 of 41 earlier matches, and the EV of 218 on the match page equals the EV of its bet.
- One address was opened at Unibet and showed exactly that line in the slip with stake 0. No bet was placed.

Insight: 218 and today's model disagree on teams. On Ipswich shots on goal today's model gives +25 % on over 4.5 and 218 gives -3 %. The line went over
in 5 of 16 earlier matches. Large EV in today's model on one team should be read with care until graded.

Published and checked live:

- First training on GitHub: run 51804708199, 5 min 32 s, `average_218:2026-12-25` stored with 35 matches, difference 1.7e-10.
- The first publish served the odds history at `/matches/<key>/prices`, which gave 404: Vercel only routes two segments after `/api/v1`.
  The local server accepts any depth, so tests missed it. Moved to `/prices/<key>` and tested through the real Vercel entry file. Live: 200 on three
  matches, 193 of 194 lines with an exact Unibet address. Test new API addresses through `api/v1/`, not only through the local server.
- The betting job ran after the training (run 51805698333): 0 decisions, no error. Correct, since it only uses captures at most three hours
  old and the newest was from 10:09 UTC. The first 218 bets can come at the next capture.
- Uncached match pages took 6 to 18 s while the training and the settlement job read the database, and one call reached the 30 s limit.
  Afterwards 0.9 to 4.1 s on six uncached matches. The nightly training runs at 02:50 UTC.

Next justified test: check that the first bets of 218 are stored and graded, then compare on shared prices.

### 2026-12-25 - The seven missing weeks of matches are filled

Status: `VERIFIED` for matches and statistics. Retrained model `PARTIAL`, see below.
76 of the new matches already had stored prices and can now be learned from. For the rest prices are `BLOCKED`:
they were never captured.

- Added 336 finished matches from 2026-10-26 to 2026-12-13 to `ullebets_v2`: 88 were already planned
  but had no result, 248 did not exist. Ten Premier League matches were stored and compared first, then 326.
- `scripts/offline_v2/fill_history_gap.py` reuses the capture and checks of 107 for all seven leagues. It never
  touches a match that has a result, writes only with the digest from a run without writes, and publishes the result last.
- `missing_history.build` now accepts promoted teams (`league_only`), which the daily jobs already store under
  the same source id. The source id is still checked.
- Each match passed the 091 checks: final score, home plus away, halves plus full time, shots on goal not above shots.
  336 of 336 verified, none rejected. One match was not finished at the source and was left out.
- Read back 2026-10-24 to 2026-12-19: 481 matches, 481 results, 481 with statistics, no duplicate. Every team has 6 to 9
  matches (A-League 4 to 7). Averages of new and other matches: corners 10.27 and 10.13, shots 28.76 and 27.99,
  shots on goal 9.57 and 9.34. Two older matches (Toulouse - Troyes, Wellington - Central Coast) have halves
  that do not add up to the full time for shots on goal at the source. They were not changed.
- Requests: about 770, on 11 working keys. 150 per key are always left for the daily jobs. Raw answers are kept in
  `data/v2/history_gap` (not in git).
- The receipt time is the real one (2026-12-25), so the matches can never pass as known before today.
- Tests: Python 480 + 448 = 928 passed. Data alarm without sending: ok.
- Trial training on GitHub without writes (run 51777868342): success in two minutes. Compared with the stored model of
  the same day, matches 6654 to 6990, and matches with prices 1503 to 1579 (corners), 1405 to 1481 (shots on goal),
  1054 to 1105 (shots). Level: corners 1.0424 to 1.0622, shots 1.0607 to 1.0707, shots on goal 1.0817 to 1.0655.
- The model of 2026-12-25 is immutable and was not replaced. The scheduled run at 02:20 UTC stores the first model
  with the new matches, and the profile job at 05:09 UTC rebuilds the team averages.
- `UNPROVEN`: that the new model forecasts better. No forecast was scored here.
- First real decisions stored 2026-12-25 11:21 UTC: Newcastle - Manchester City, window 1d, three decisions and one bet
  (Newcastle over 3.5 shots on goal at 1.68, EV +0.1 %).
- Next justified test: the stored model of 2026-12-26 holds 6990 matches or more, and the first bet is graded.

### 2026-12-25 - How often the closing model beats the closing odds, shown on the site

Status: `PARTIAL`. Rehearsed on real odds without writes and published on main after the owner's yes. No live tip is
stored yet, so forward results are `UNPROVEN`.

- The owner asked to see how often the closing model beats the closing odds, beside the expected-value bets. It is a
  comparison track, not a bet recommendation. S4 still stands: it carries the same signal as the count model.
- New `ev_model/closing_move.py` holds the S1 model, shared by the offline test, the nightly training and the bet job.
  Training adds `closing` to the daily model. The first-price decision adds `closing_tip`: one tip per match and
  statistic on the side expected to shorten, at least 60 minutes before kickoff. Settlement adds the last odds on the same line
  and the result. `/api/v1/bets` returns `closing`.
- Pages: `/spel?visa=stangning` ("Mot stängningsoddset") and a section on `/modell`. Each statistic shows new matches and
  the S1 test side by side: shots 37 of 69 (54%), shots on goal 32 of 57 (56%), corners 102 of 151 (68%). The page
  says that this is not profit, that shots failed the S1 gate and that the 20 newest test matches showed no edge.
- `VERIFIED`: S1 rerun with `--rebuild` on the shared module gives an identical `report.json`.
- `VERIFIED`: refitted expected-value part against the stored model of the same day: match counts equal, levels, team
  values and first-price weights within 1e-6. Dry run on current first prices: the same 37 decisions and 14 bets as before, plus 36 closing tips.
- Rehearsal, first price to grading, on 45 fixtures from the last nine days: 184 of 184 decisions graded, 54 closing tips.
  Beat 20, same 6, worse 23, line gone 5, equal to an independent recount from raw snapshots.
- Insight: 20 of 49 (41%) is clearly below the S1 test, although this model had already trained on those matches. It fits the
  S1 finding that the signal was absent in December 2026. Do not market 68% as current performance.
- Tests: Python 934 passed (all of `tests/v2`, four parallel parts). Frontend 101 tests: 100 passed in the full run, and one
  existing test in `step2-drilldowns` timed out under parallel load and passed alone. Types, lint and build clean.
  Viewed at 1366 and 390 px without horizontal overflow.
- Today's stored model has no `closing` part and is never rewritten. Live tips start with the first prices captured after the
  first nightly training that runs the new code.
- Next justified test: 100 compared live tips per statistic, then compare the share with the S1 test.

### 2026-12-25 - Paper bets at every price capture, tagged with the time

Status: `PARTIAL`. Published and rehearsed on real odds without writes. No real bet is stored yet.

- Before: one decision on the first price and one on the last. Now also one per time window in between:
  3 days, 2 days, 1 day, 12 hours, 2 hours and 30 minutes before kickoff, with the limits of the odds checkpoints.
  The scheduler still skips the 12 hour capture. First and last are decided exactly as before.
- One decision per match, statistic and window. It is never changed or repeated, and a capture older
  than three hours is never played afterwards. The first price also counts in its own window.
- All bets before the last window use the correction trained on first prices, the same as the match page. That this
  fits prices taken hours before kickoff is `UNPROVEN`. No model or trained weight was changed.
- Every early bet now gets the last price for comparison when it is graded.
- The interval around the result now treats the match as the unit, since bets on one match win and lose together.
- Pages: Spel can show all times or one. Several bets on one match are listed in time order.
  Modell has one row per time and statistic.
- Rehearsal: 34 matches, 269 decisions, 78 bets, 184 of 184 played decisions graded, no decision repeated
  on a second run. The model had seen the played matches, so the results from it say nothing about profit.
- Files: `count_bet_rules.py`, `count_bets.py`, `place_count_bets.py`, `settle_count_bets.py`,
  `read_api/count_bets.py`, `read_api/service.py`, `BetRow.tsx`, `BetsPage.tsx`, `ModelOverviewPage.tsx`.
- Tests: Python 925 passed, frontend 100 passed, types, lint and build clean. Pages checked in the browser on
  desktop and mobile width.
- Next justified test: the first stored bets after publishing, then results per window once each has 300 graded bets.

### 2026-12-25 - End-to-end check of odds, bets, grading and pages

Status: `VERIFIED` except storing the first real bet, which is `UNPROVEN` until a new
capture arrives. The fix below is published.

- Found and fixed: `market_offers` keeps lines the bookmaker has withdrawn, with their old price,
  and the match page showed them as current. 17 such lines on the 14 upcoming matches with odds.
  On Hull City - Liverpool they gave one false +EV line, and a withdrawn line broke
  the price ladder so that 7 total-shots lines fell back to the old formula. The page now uses the newest
  capture only. Bets were never affected: they read `market_snapshots` per capture.
- Rehearsal without writes on the newest real odds: first price 27 decisions and 11 bets,
  last price (capture moved to 12 minutes before kickoff) 36 decisions and 9 bets. Chance equal to the
  match page on 80 of 81 lines. The exception was the withdrawn line above.
- Grading rehearsal without writes on played matches: 62 of 62 decisions graded, 13 with a bet, none
  wrong against an independent recount. This tests the machinery only: the model had seen these matches.
- All 20 matches with odds since 2026-12-20 have a price 5 to 30.5 minutes before kickoff. All 38
  matches played in the last six days have statistics. No failed job in 30 hours, data alarm ok.
- All nine menu pages load on the live site. `/matchups/evaluation` without a date
  range times out after 30 seconds, but no page calls it that way (one day takes 0.2 to 0.5 s).
- Tests: Python 922 passed.
- Next justified test: the first stored first-price bet, expected late 2026-12-25 Swedish time.

### 2026-12-25 - Backtest laid out as a bet builder, API moved next to the database

Status: `VERIFIED` and published as `edfb1f9`.

- Backtest now has one block per stat key with a team picker and a period picker,
  instead of three tables side by side for every period. "Bästa spelen" is one ranked
  list, highest EV first, and a click opens the matching line. Prices, chances and EV
  come from the same calculation as before; no model or grading rule changed.
- Cause of the slow match page: the read API runs in Vercel `iad1` (USA) while the
  database is in Azure Dublin. One match read makes 21 queries and 5 follow-up batches in
  sequence. Measured from Sweden (30 ms round trip): 1.22 s in total, 1.08 s of it in
  the database. Live uncached reads took 2.9 to 9.2 s, cached ones 0.2 to 0.3 s.
- `vercel.json` sets `regions: ["dub1"]` for every API function. Vercel allows one region
  on the Hobby plan (documentation read 2026-12-25). The match list also starts loading a
  match when the user points at it.
- Tests: Python 921 passed, frontend 99 passed, typecheck, lint and build clean. Viewed at 1360 and
  390 px without horizontal overflow.
- Live uncached reads before and after, three each, response header now `dub1`: match
  2.7-4.6 s to 0.7-1.3 s, old bets 2.6-3.4 s to 1.4-1.7 s, schedule 0.5 s to 0.2-0.3 s,
  formula performance 1.0-1.5 s to 0.4-0.5 s.
- Next justified test: the first stored bets, as listed in the entry below.

### 2026-12-25 - Older pages back in the menu, Backtest tab with value on every line

Status: menu `VERIFIED` locally and published. Backtest tab `VERIFIED` locally
against current odds and published. Any profit is `UNPROVEN`.

- The previous release hid Översikt, Spel & resultat, Watchlist, Historik, the old
  model page and Systemstatus at the bottom of Modell. All are back in the main menu,
  which wraps instead of scrolling so that every page is visible on a phone.
- The match tab is called Backtest again and lists every stat key, period and line
  with odds and EV. Historiska matchups remain below it.
- New `read_api/bet_builder.py` (standard library only) prices each line at read time
  from the stored count model: one corrected mean and one spread per match, statistic
  and scope. Tests show the same mean and EV as `count_bets.forecasts`. Corner halves use the
  full-match mean times 0.467 / 0.533 with the half spreads from track 174. No new job,
  collection or write. The model must be at most three days older than the odds or the kickoff.
- Cards and offsides, and matches without a usable count model, fall back to the old
  formula with the best graded log loss that has an opinion (`evPctOptaPlusBase`, for
  offsides `evPct`). Both are worse than the offered price and are labelled so and kept
  out of the +EV list. `evPctLeagueAvg` has lower log loss only because it repeats the
  offered price: its EV is always zero. Yellow-card formulas also ignore red cards, which Unibet counts.
- Replay over all archived lines (walk-forward, last capture): the chance of each line
  matches the hit rate from 10 % to 90 % for corners in all periods, within about 1.5 points
  in the large bins. Shots on goal over is 1 to 4 points too low. Lines with positive
  EV returned: corners full time -6.4 % (3,976 lines, 789 matches), first half
  +1.8 % (2,696, 518), second half -1.1 % (1,745, 552), shots on goal +8.7 %
  (945, 195), shots +8.5 % (1,476, 268). Several lines per match are correlated and
  this history was already inspected, so it is no evidence of forward value.
- Tests: Python 921 passed. Frontend 96 tests; the single menu test that
  expected three links was updated and passes. Typecheck, lint and build clean.
  Viewed at 1360 and 390 px.
- Published as `c00818f` (menu) and `856ee07` (Backtest). On the live site the example
  match returns a value on all 84 lines (66 count model, 18 old formula). The match API
  takes 4 to 9 seconds there; the new calculation took 0.12 seconds of 1.2 locally.
- Next justified test: the first stored first-price bets after 2026-12-25 21:45 and
  last-price bets from 2026-12-26 09:10 Swedish time.

### 2026-12-25 - Paper bets from the count model, new pages, closing-price tests

Status: published on main as `b885d57` after the owner's yes. Hosted operation
`PARTIAL`: no bet stored or graded yet. Forward edge `UNPROVEN`.

- Paper bets (136 in `docs/ev-model-experiments.md`): nightly training, 1 unit per
  match and statistic on corners, shots and shots on goal, at the first price and
  at the last price 30.5 to 5 minutes before kickoff, stored before kickoff.
  New `ev_model/count_bets.py`, `count_bet_rules.py`, scripts
  `train_count_model.py`, `place_count_bets.py`, `settle_count_bets.py`, workflow
  `train-count-model.yml`, collections `count_models`, `count_tips`,
  `count_results`, hooks in the odds scheduler, closing watcher and settlement,
  and both new jobs in the data alarm.
- Each graded first-price bet also stores the last price of the same bet.
- Pages: `/spel` (bets before and after grading), `/matcher` (new schedule from
  `/api/v1/schedule`), `/modell`, and our bets on each match page. The match
  page shows Unibet's odds grouped by statistic and team in Swedish. The old pages
  remain under "Äldre modeller och teknik".
- `VERIFIED`: live code gives the same forecast as the offline model on one
  historic day, 153 of 153 rows, largest difference below 1e-9.
- `VERIFIED`: read-only replay of the last week. 70 fixtures, 155 decisions, 31 bets,
  0 decisions after kickoff, 118 of 118 past decisions graded, 17 graded bets.
  A replay is not forward evidence.
- Tests: Python `907 passed` (all of `tests/v2`, three parts). Frontend
  `91 passed` (all, two parts). Typecheck and lint clean. All three pages viewed at 1366 and 390 pixels.
- Closing-price model, four locked tests in `docs/research/STANGNING.md`:
  - S1 `PARTIAL`: our statistics predict part of the move to the closing price for
    corners (152 matches) and barely for shots on goal (150), not for shots. Not
    present on the 20 newest matches.
  - S2 `REJECTED`: 39 corner bets beat the close 74% of the time, +9.8% on average, but
    do not cover the margin (-6.7% by the power method).
  - S3 `PARTIAL`: the signal exists 12 to 72 hours before kickoff, not later.
  - S4 `REJECTED`: the closing model agrees with 1,115 of 1,126 expected-value
    bets, so it is not run as a second track.
- Insight: historic corner bets beat the close 70% of the time (79 bets) and still
  returned -9.2% [-16.3, -2.2] over 678 bets. Beating the close is not profit. Our stated
  expected value for corners is too high.
- Published tree tested as a clean copy of main plus only these files:
  Python `907 passed`, frontend build clean.
- `VERIFIED` in production: `V2 Train Count Model` run 51748309216 succeeded and
  stored `count_model_v1:2026-12-25`. `/api/v1/schedule` and `/api/v1/bets` answer
  200. Odds scheduler run 51748684613 ran the bet job on 31 matches with 0 decisions.
- 0 is correct: a first price must be at most 3 hours old, and every stored first
  price was older. The matches that already had odds get no first-price bet.
- Dry run of the stored model on those prices with the age rule lifted, nothing
  written: 37 decisions, 14 bets (9 shots on goal, 5 shots, 0 corners).
- `UNPROVEN`: first stored bet, last-price bets, grading in production, any profit.
- Next justified check: first prices for the 29 December matches (captured about 84
  hours before kickoff, so from the evening of 25 December), last-price bets on 26
  December from 08:10 UTC, then grading of the same matches.

### 2026-12-25 - Step 3: count model for shots and corners

Status: historical test `REJECTED` in 134 and 135. Forward edge `UNPROVEN`.
Nothing connected to live jobs. Code not committed.

- New `ev_model/count_model.py`, `scripts/offline_v2/run_count_model.py`
  (`--choose`, `--test`, `--follow`, 14 to 23 seconds each) and
  `tests/v2/test_count_model.py`. Output in git-ignored `data/v2/count_model/`.
- First use of the joined 6,654-match archive with settings chosen only on
  matches before the first stored price. Details in
  `docs/ev-model-experiments.md` 134 and 135.
- `VERIFIED`: the count forecast beats the league mean for corners, shots on
  goal and shots. It does not beat the bookmaker's price by the locked gate.
- Shots are closest (954 matches, adjusted interval -0.00998 to +0.00065).
  Corners show no added information.
- Insight: shots per match rose about 10% from July 2026. A model with long
  memory lags such shifts. The level correction reduced count loss for shots
  and shots on goal. The cause of the shift is not established.
- V6 on the same rows was clearly worse than the price for shots
  (log loss .7636 against .6921, 295 matches).
- Tests: 19 passed (count model, team strength, training archive). Full suite
  not rerun, no existing module changed.
- Missing: under prices for shots, any confirmed lineup or referee captured
  before kickoff, enough later prices on the same line.
- `VERIFIED`: Unibet itself offers no under on match or team shots or shots on
  goal, it is not a capture gap. 407 stored raw payloads (221 matches, November
  2025 to December 2026) and five upcoming matches read live on 2026-12-25 held
  only `OT_OVER`. Corners have both sides. The related two-way comparison is the
  three-way market for most shots on goal, which we do not use.
- `VERIFIED` 2026-12-25: Coolbet (Swedish licence) shows both sides on match, home,
  away and per-half shots on goal for Aston Villa - Leeds. No total shots
  market there, and no shots tab on Western Sydney - Newcastle Jets. Other
  leagues `UNPROVEN` (next La Liga match 2 January). Svenska Spel and ATG use the
  Unibet feed and have only overs. Bet365 did not load, Betsson not accessible.
- One match, nine identical shots on goal lines (Aston Villa - Leeds): Coolbet
  overs were higher on all nine. Coolbet margin 7.4 to 7.8%. Unibet overs were
  9.6 to 18.5% below the proportional no-margin Coolbet price. One match only.
- `BLOCKED`: collecting from the Coolbet site. Its terms 13.6 prohibit automatic or
  manual devices for monitoring the pages. Needs a licensed feed or their consent.
- `UNPROVEN`: that a paid or free odds API returns these Coolbet shot markets.
  OddsPapi carries Coolbet (free: 250 requests a month). The odds-api.io Coolbet
  page lists no shots market. Nothing connected.
- `VERIFIED` 2026-12-25, RapidAPI match odds (`/event/{id}/odds/1/all` on sportapi7, also
  `/matches/get-all-odds` on sofascore): no shots or shots on goal market in any of
  16 sampled matches. Total corners and total cards with over and under, one
  line each, plus 1X2, goals and Asian handicap, with first and last price. All
  present after the match in the six samples from 2025Q1 to 2026Q1, only 1X2 in
  the two from 2024Q3. When each price was taken is not verified. The archive
  has 4682 matches from 2025. 090 tested 1X2 and goals on only 196 to 260 graded
  matches, so using them to train the count model on the archive is new input.
- `VERIFIED` 2026-12-25: `ullebets-vecel.vercel.app` is the old app in its own repo. Its
  import, odds, enrichment and training workflows are `disabled_inactivity`, last
  scheduled runs 2026-09-29, and its match API returned no matches for four tried dates.
  The current app is `ullebets-prod-preview.vercel.app`: 29 fixtures in the next
  eight days, 14 with odds and model scores, the last 40 workflow runs succeeded.
- The live adaptive shot model (079) trained on 1,130 predictions from 149
  matches and has 27 graded forward predictions on 3 matches. The adaptive corner model gives
  V6 weight zero. The 134/135 count model is not connected to the app.
- Next justified test: freeze 135 for shots and run it prospectively without
  bets beside V6. Do not tune further on these outcomes.

### 2026-12-25 - Card bets graded by the bookmaker count

Status: code `VERIFIED`, deployed in `9f81354`. Hosted settlement run
51694881185 succeeded and changed none of 205 settled bets, 33 forward
results, 1,682 matchup results or 10,524 match statistics. The new rule itself is
`UNPROVEN` in operation until the first match from 2026-12-26 is graded.
Old results not regraded.

- New `settlement/cards.py` counts cards from incidents by Unibet's rule and
  stores `booked_cards` beside the unchanged `yellowCards` statistic, for full
  time home, away and all. Used when grading model snapshots, forward bets,
  formula results, the market part of matchup results, and in the daily audit.
  Team profiles, matchup forecasts and models still read yellow cards.
- Settlement regrades all stored bets on every run, and a changed terminal
  matchup result raises an error. The rule therefore applies only to matches
  with `source_date` from 2026-12-26 (`CARD_RULE_FROM`). If deployment comes after the
  first such match has been graded, move that date forward first.
- A side stays unsettled (`missing_actual`) without incidents, with fewer player
  yellows than the statistic, or with a player card without a known minute.
  This removes some matches with cards outside play, a small selection effect.
- Real data, read-only: with the actual date limit no stored statistic changes
  and no old match gets a count. Simulated on all old matches, 498 of 523 get a
  count and 25 stay unsettled (22 with unknown card time, 3 with a missing
  yellow). 150 of 3,989 distinct results flip. Of 205 stored card bets, 12 would
  change result and 34 would become unsettled.
- Full suite in four parallel parts: 225 + 240 + 202 + 215 = 882 passed, 20 of
  them new.
- `ev_model/score_evaluation.py` was not changed: no stored model score is for
  cards.
- Next: deploy before the matches on 2026-12-26 are graded, then compare the
  first counts with the incidents. Regrading old rows is a separate decision.

### 2026-12-25 - Card market settlement rule

Status: bookmaker rule `VERIFIED`, our card grading `FAILED`, no code or data
changed.

- Source: Unibet Sweden's rules, version 2.2a, December 2026, football
  paragraphs 5, 12 and 21, linked from https://www.unibet.se/general-info/terms.
  For "Total Cards": yellow = 1, red = 2, yellow plus red = 3, two yellows plus
  red = 3, maximum 3 per player. Only cards to players on the pitch count.
- We map the market to `yellowCards` (`odds/mapper.py`) and grade it on the
  yellow card count alone (`settlement/common.py`).
- Read-only recount from `raw_incidents` for the 518 matches that have prices,
  incidents and yellow card counts: the match total differs in 87 (16.8%), 85 of
  them with a red card. On distinct match, scope and line, 165 of 4,140 results
  flip (4.0%): 164 from under to over, 1 from over to under, in 72 matches.
- The recount excludes cards to managers (70 cards without a player) and to
  players already substituted. Cards to unused substitutes cannot be seen in
  the incidents and may still be counted. No settled Unibet bet was compared.
- Existing card rows in `formula_results` use the old count. Do not use them as
  evidence for card betting.
- Next, if cards are wanted: a separate card count from incidents next to
  `yellowCards`, with old derived card results rebuilt.

### 2026-12-25 - Referee capture before kickoff

Status: code and hosted start `VERIFIED`, first saved referee and predictive
value `UNPROVEN`.

- The lineup pass also reads the match detail once per match and stores it in
  `raw_match_details` when it names a referee, with provider and receipt time.
  A missing referee is retried every 20 minutes. It runs last in each pass, so
  it never delays a price. The raw detail keeps the referee's career counts as
  they stood before the match, which cannot be recreated later.
- Live check of the next 14 fixtures, in memory without database writes: 13
  had a named referee (10 of 10 Premier League, 3 of 4 A-League). All ten
  Premier League fixtures had a predicted lineup, formation and a list of
  missing players. The four A-League fixtures had no lineup yet.
- Full suite in four parallel parts: 213 + 215 + 211 + 223 = 862 passed.
- `report_lineup_coverage.py` now also counts matches with a saved referee.
- No model uses referee, injuries or formation.
- Pushed `84bb1f5`. Closing watch run 51692061306 succeeded in write mode, one
  pass, zero errors, no match in range. `raw_match_details` exists and is empty.
- Card market feasibility, read-only: 585 V2 matches have pre-match card prices,
  518 of them also yellow card counts. All 10,607 rows have both sides, median
  margin 9.2%. The legacy archive has card prices for 1,022 matches. Overlap
  between the two not removed.
- The referee object holds career games, yellow, second yellow and red cards.
  Twelve sampled legacy matches all named the referee, but with career counts
  as of today, so they leak later matches. Six guessed referee history
  endpoints gave 404. Build as-of referee averages from our own matches.
- One inspected Kambi event labels the market "Total Cards" (1001159529), not
  yellow cards. See the settlement rule entry above.
- Next: read the coverage report after the first matches.

### 2026-12-25 - Starting lineup capture before kickoff

Status: code and hosted start `VERIFIED`, confirmed lineups before kickoff
`UNPROVEN`.

- `src/ullebets_v2/lineups.py` runs beside the closing watch from 80 minutes
  before kickoff. It polls every five minutes until a lineup is confirmed
  (`confirmed` true and eleven starters per team), stores the raw response and
  receipt time in `raw_lineups`, and stores one price before and one right after
  in `lineup_prices`. Models, closing lines and frozen policies read
  `market_snapshots`, which is untouched. A lineup error cannot stop the watch.
- Live source check: `sport-api-real-time` and `sofascore` return an explicit
  confirmation flag. `sportapi7` gave 429 or 403 on the three keys tried, the
  public API 403, and `sofascore-sport-api` has no flag, so none of them is used.
- Two finished matches: confirmed, eleven starters. Aston Villa - Leeds
  (16363733, 26 December): predicted. Western Sydney - Newcastle Jets
  (16541571): no lineup yet from either source.
- Quota: 11 of 15 keys work on both sources, 500 requests a month each.
  395 fixtures in the last 90 days, so the need is far below the quota.
- In-memory run with real Unibet prices for both fixtures and an injected
  confirmation: before and after prices saved for corners and shots on goal in
  both, total shots only in the Premier League match. No database writes.
- Full suite in four parallel parts: 210 + 215 + 211 + 223 = 859 passed.
  `watch_closing_window.py --dry-run`: `dry_run`, no matches within four hours.
- `scripts/forward_v2/report_lineup_coverage.py` measures the plan gate per
  league, minutes before kickoff and price movement. Now empty, as expected.
- CodeGraph is not installed on this workstation and was not used.
- Not done: comparison of odds from more bookmakers.
- Pushed `777e3b7`. Closing watch run 51691501820 succeeded in write mode with
  one lineup pass, zero errors and zero matches in range. Both collections and
  their unique indexes exist and are empty.
- Prematch information not yet used by any model: the lineup response also has
  `missingPlayers` and formation, and the match detail response names the
  referee (three of three fixtures checked, one before kickoff). V6 uses 38
  base inputs: price, line, market and the team history of the same statistic.
- Next: read the coverage report after the first matches on 26 December.

### 2026-12-25 - Alarm outside GitHub through n8n and Discord

Status: delivery `VERIFIED`, scheduled run and a real GitHub stop `UNPROVEN`.

- Published n8n workflow `o0hFXAuRvoYwOgMb` "ULLEBETS - Datalarm -> Discord"
  (n8n on Railway). Every 30 minutes it reads `/api/v1/data-alarm` and posts to
  the Discord channel ullebets on a new fault, once a day while faults remain,
  and on recovery. An unreachable endpoint alarms after two misses in a row.
  State is saved only after Discord accepts the message.
- Local logic test passed: new fault, no repeat, failed delivery retried,
  24-hour reminder, recovery, single miss ignored, 60 faults under 2,000 signs.
- Provoked manually with a wrong address: Discord accepted the alarm message
  (execution 947991). With the correct address: "allt i ordning" (947992).
- Settings read back: success data none, error data all, manual false,
  progress false. Failed runs go to `00 CORE - Error Handler`.
- The alarm depends on n8n and Vercel being up. If n8n stops, nobody is told
  unless GitHub's own issue alarm still runs.

### 2026-12-25 - Data protection and alarm published

Status: publication and alarm chain `VERIFIED`, stop of GitHub itself
`BLOCKED` on an external monitor, 14-day gate `UNPROVEN`.

- Pushed `54d20ff` to main. Vercel Production deployed the same SHA.
  `GET /api/v1/data-alarm` returned 200 and `ok`, `health` 200.
- Provoked alarm: `gh workflow run v2-data-alarm.yml -f apply=true` before the
  endpoint was deployed (404) opened issue 3 as unreachable (run 51689505302).
  The same command after deployment closed it. This proves the chain for an
  unreachable endpoint, not a real stopped job or disabled GitHub schedules.
- `v2-keepalive.yml` with apply: success, 0 quiet days, no commit (run
  51689508598). The commit branch has only run in tests.
- First native cron run of both workflows not yet observed. Email delivery
  of the issue not checked.
- Next: choose an external monitor, then measure 14 days.

### 2026-12-25 - Data protection, alarm and combined training archive

Status: code `VERIFIED` locally, hosted operation `NOT STARTED` (nothing
committed or deployed), alarm outside GitHub `BLOCKED` on a chosen monitor.

- `keep_schedules_alive.py` + `v2-keepalive.yml`: weekly check. After 40 quiet
  days it adds one commit with an unchanged tree to main, never forced. Dry run:
  1 quiet day, action none. That a `GITHUB_TOKEN` commit resets GitHub's 60-day
  timer is `UNPROVEN`; the GitHub documentation only says repository activity.
- `data_alarm.py` + `GET /api/v1/data-alarm`: read-only. Reports core jobs
  without a recent success and, for matches started in the last 36 hours,
  missing odds, price 5-30 minutes before kickoff, result or statistics.
  Answers 503 on alarm. `report_data_alarm.py` + `v2-data-alarm.yml` mirror it
  to one GitHub issue five times a day. This stops if GitHub itself stops;
  an external uptime monitor on the endpoint is still needed.
- Against production data: now `ok`; 2026-12-21 06:00 UTC gave 20 matches,
  3 without odds; 2026-12-22 12:00 UTC gave 3 matches, `ok`. Job staleness
  replayed only in tests, because the query reads the latest run.
- `python scripts/offline_v2/build_training_archive.py` (1m47s) reads `app` and
  `ullebets_v2` and writes `data/v2/training/` (ignored by git): `counts`
  59,886 rows, `prices` 512,417, `reference_corners` 2,688, plus `report.json`.
- 6,654 matches with verified corners, shots and shots on goal for full time
  and halves (5,528 only app, 469 only V2, 657 both). 1,530 have clean prices,
  296 a price 5-30 minutes before kickoff, 264 the same corner line both early
  and late. Seven matches with different counts in the two sources removed.
- Removed: 10,848 quotes at or after kickoff, 54,272 without a verified match,
  641 conflicting odds, 2,525 known mislabelled V2 rows. 2,847 rows with an
  impossible line order are kept but flagged `ladder_ok = false`; all are `app`
  full-time markets.
- Independent raw reads: 38,211/38,211 app prices (60 matches), 8,838/8,838 V2
  prices and 4,976/4,976 V2 results (40 matches), 10,224/10,224 app counts
  (800 matches). No duplicate keys, no late prices.
- League is missing for 35.3 % of count rows. `saved` is when the source was
  stored, not proof of when a result became known. Blind over on last prices
  returns -10 % to -18 %; no advantage claimed.
- First full run: 845 passed, 5 failed. duckdb 2.0.1 removed `fetchone()` on
  relations; one line in `archive_prices.py` changed to `fetchall()[0]`.
  `python -m pytest tests/v2 -q` then: 850 passed.
- CodeGraph is not installed on this computer, so it was not used.
- Next: publish, provoke one alarm, then measure 14 days against the 95 % gate.

### 2026-12-25 - Data inventory and self-learning model plan

Status: plan `NOT STARTED`, inventory `VERIFIED`, advantage `UNPROVEN`.

- Added [the plan](plans/2026-12-25-sjalvlarande-modell.md). No code, model,
  policy or database change.
- Read-only V2 counts: 1,186 matches with team statistics, 550 with corner
  and shots-on-goal prices plus statistics (525 total shots). Only 66 (65)
  also have a price 4-31 minutes before kickoff. September to November: zero.
- Read-only legacy `app` counts: `teamstats` has 6,358 distinct match IDs,
  6,305 with all three target statistics and 3,330 with shotmaps.
  `unibet-backtest` has pre-match prices for 1,121 matches with statistics,
  248 with a capture 4-31 minutes before kickoff. Union with V2: 1,590 and
  314 matches. Match-level corner proxy, not exact line pairs. The Offline V1
  history is therefore rebuildable from the database.
- Lineups for one finished fixture returned HTTP 200 from three of four
  RapidAPI sources. Pre-match availability `UNPROVEN`.
- `gh workflow list --all` shows eight workflows `disabled_inactivity`. The
  repository is public and GitHub disables schedules after 60 days without
  activity. Likely, not proven, cause of the November price gap. It can
  recur around 2027-02-21.
- Next: step 1 of the plan, schedule protection and external alerting.

### 2026-12-25 - Verify local environment after workstation setup

Status: `PARTIAL`

Objective:
Confirm that a new local checkout and its `.env.local` reach V2 and the sources.

Changes:
- Fast-forwarded local `main` to `c359817`. Only this log entry was edited.

Tests:
```text
healthcheck_v2.py --ping-db --check-fixture-db --check-connectivity --max-keys 2
run_source_connectivity_audit(match_ids=[15235566], max_keys=2, dry_run=True)
```

Results:
- Temporary Python 3.13 environment. Healthcheck exit `0`, overall `warn`.
- Database ping ok, target `ullebets_v2`, `45/45` canonical collections, no
  database role conflicts, `27` target fixtures in the next seven days.
- The warning is source connectivity. With two keys, one scheduled source
  returned `345` rows and four statistics sources returned data. Other calls
  returned `429`, `403`, `404`, or empty; public SofaScore returned `403`.

Insight:
- `OPTA_RANKINGS_URL` and `DEFAULT_LEAGUE_RANKING_URL` are not read from the
  environment by Python code, which uses defaults in `support/`.

Remaining:
- Thirteen of `15` RapidAPI keys and all write paths were not tested locally.
- The test suite was not run.

Next:
- None for connectivity unless keys or source behavior change.

### 2026-12-23 - Measure parameter sensitivity on original choices

Status: [133](ev-model-experiments.md) VERIFIED. Advantage UNPROVEN.

- Added ev_model/price_uncertainty.py, offline_v2/run_price_uncertainty.py
  and tests/v2/test_price_uncertainty.py. Ran
  `python -u scripts/offline_v2/run_price_uncertainty.py`,
  `python -m pytest tests/v2/test_price_uncertainty.py -q --tb=short`
  (3 passed in 1.41s) and `python -m pytest tests/v2 -q --tb=short`
  (837 passed in 30.06s).
- All 11,617 original probabilities reproduced within 1.12e-16.
  723 first choices, 621 graded, 68 exact closes, only two with both.
  None stayed positive. DuckDB break-even logit cross-check on 298
  overs and 425 unders agreed within 4.45e-16 on stressed EV.
  This local scale is approximate. No estimate of true EV from it.
- Last check of `gh run list --workflow v2-odds-scheduler.yml -L 1`
  showed successful run 51212139231. No new odds window yet.
  Next test whether probabilities learned from the larger archive of
  verified counts have lower uncertainty at the actual quoted lines.
  Check subsequent 097 receipts and exact pre-kickoff comparisons
  when the next checkpoint opens. No promotion or live rule changes.

### 2026-12-23 - Specify uncertainty check on fixed decisions

Status: [133](ev-model-experiments.md) NOT STARTED at registration.

- Pinned five 132 V2 forecast hashes with Get-FileHash. Registered
  local logistic sensitivity before counting surviving first choices.
  No new selection, promotion, refitting changes or return estimates.

### 2026-12-23 - Compare schedules on common opposition

Status: [132](ev-model-experiments.md) REJECTED. Advantage UNPROVEN.

- Added ev_model/common_opponents.py, offline_v2/run_common_opponents.py
  and tests/v2/test_common_opponents.py. Shared the 130 calibration
  and report code with unchanged default features.
- `python -m pytest tests/v2/test_common_opponents.py tests/v2/test_conditional_dispersion.py -q --tb=short`
  passed 6 in 1.36s. `python -m pytest tests/v2 -q --tb=short` passed
  834 in 34.50s. `python -u scripts/offline_v2/run_common_opponents.py`
  found common opposition for 10,866/10,866 earlier and 11,437/11,617
  V2 prices. All ten failed, 1,832 older and 621 V2 graded picks.
- Independent DuckDB reconstruction matched all release times and
  overlap counts, both features within 2.53e-15, all pick counts and
  returns. Only two graded V2 picks had official later closes.
  Next examine whether the model and market discrepancies survive
  uncertainty in the observed probabilities. Keep 097 frozen.

### 2026-12-23 - Specify matched opponent histories

Status: [132](ev-model-experiments.md) NOT STARTED at registration.

- Checked 080, 096, 105 and 112. Registered one forecast shift
  from equalizing prior opponents and venue roles before evaluation.
  Reuse 130 control design with the volume gap and both time periods.

### 2026-12-23 - Test rapid attempts against shot volume

Status: [131](ev-model-experiments.md) REJECTED. Advantage UNPROVEN.

- Parameterized the shot projection in capture_shooters.py, added
  capture_shot_pairs.py, run_shot_pairs.py, ev_model/shot_pairs.py
  and tests/v2/test_shot_pairs.py. No raw writes.
- `python -u scripts/offline_v2/capture_shot_pairs.py` read 10,205
  copies. `python -u scripts/offline_v2/run_shot_pairs.py --coverage-only`
  verified 3,309 fixtures. `python -m pytest tests/v2/test_shot_pairs.py -q --tb=short`
  passed 4 in 1.28s. `python -u scripts/offline_v2/run_shot_pairs.py`
  rejected all five models. No exact close among 859 graded selections.
- Independently enumerated clock pairs and rebuilt all 8,136 feature
  rows within 1.43e-14. Releases exact. A separate selection check
  initially failed on missing under prices with fmax. Explicit row
  maxima over quoted sides reproduced all 986 picks and five returns.
  Next examine whether the joint structure of earlier team counts
  has independent predictive information beyond marginal volume.

### 2026-12-23 - Specify repeat-shot test

Status: [131](ev-model-experiments.md) NOT STARTED at registration.

- Offline 086 event projection joined by match key to 089 covered
  1,768 historical matches. Registered a wider timing projection using
  095 sources and a fixed ten-second test before any outcome replay.
  51212139231 still latest completed odds run at this check.

### 2026-12-23 - Compare excess dispersion conditional on price

Status: [130](ev-model-experiments.md) REJECTED, advantage UNPROVEN.

- Added ev_model/conditional_dispersion.py, offline_v2/run_conditional_dispersion.py
  and tests/v2/test_conditional_dispersion.py. Ran
  `python -m pytest tests/v2/test_conditional_dispersion.py -q --tb=short`
  (3 passed in 1.46s) and `python -u scripts/offline_v2/run_conditional_dispersion.py`.
- Independent DuckDB reconstruction from archived prices and released
  counts matched availability and both team features on 22,483 rows
  within 4.45e-16 after replacing a rejected GROUP BY ALL with explicit
  grouping in the check. Negative ROI on all ten samples, 2,160 older
  and 609 V2 graded decisions. Only 3 of 609 had exact official closes.
- No change to production. Next check whether 086 shot timing supports
  an independent test of repeated attempts conditional on volume.

### 2026-12-23 - Specify a price-conditioned dispersion test

Status: [130](ev-model-experiments.md) NOT STARTED at registration.

- gh run list --workflow v2-odds-scheduler.yml -L 2 showed
  51212139231 still latest. Checked 104, 112 and 119. None
  learned persistent excess variation conditional on the prior
  quoted volume by attacking and conceding team. Registered the
  model and paired comparison in two periods before replay.

### 2026-12-23 - Test relative price update times

Status: [129](ev-model-experiments.md) REJECTED, advantage UNPROVEN.

- Protocol e674d28. Added quote_timing, source runner and tests.
  python -u scripts/offline_v2/run_quote_timing.py retained 6,585
  rows before warm-up and 4,920 after. All three models lost the
  Brier comparison with the control and quoted probability. Zero
  official pairs among 574 graded choices. Independent DuckDB
  reconstruction verified time order, three prices per group,
  timestamp features, Brier, first-choice counts and ROI.
  python -m pytest tests/v2/test_quote_timing.py -q --tb=short
  passed two. python -m pytest tests/v2 -q --tb=short passed 824
  in 32.27 s. No new policy or deployment of the candidate.
  Next check source coverage for previously unavailable total-shot
  prices as new checkpoints arrive. Investigate whether the current
  data permit testing conditional shot dispersion across teams
  separately from mean-volume features.

### 2026-12-23 - Measure source update time coverage

Status: [129](ev-model-experiments.md) input inventory VERIFIED,
forecast value UNPROVEN.

- Read pinned 081/083/102 receipts and required exact OPEN outcomes.
  Initial unique-scope assertion failed on 16283047. Five additional
  lines overall. With ambiguous triples removed, 541 shot, 872 on
  target and 887 corner triples before the decision cutoff.
  105/157/143 have more than 60 seconds between changes. Next run
  the prespecified interaction with signed count disagreement.

### 2026-12-23 - Check constraints across simultaneous corner ladders

Status: [128](ev-model-experiments.md) consistency VERIFIED, advantage
UNPROVEN.

- Protocol 58e427f. Added corner_bounds, source runner and tests.
  python -m pytest tests/v2/test_corner_bounds.py -q --tb=short
  passed consistent and contradictory examples. python -u scripts/offline_v2/run_corner_bounds.py
  certified 888 price sets on 342 fixtures, 16,713 lines and nine
  incomplete sets skipped. No violation or gain over a single
  line. python -m pytest tests/v2 -q --tb=short passed 822 in
  30.45 s. Updated the short Swedish checklist. Next measure
  coverage of actual source change times across simultaneous
  markets before testing price delays. Also verify the next distinct
  live captures and physical outcome receipts when they arrive.

### 2026-12-23 - Test daily weighting of price and team histories

Status: [127](ev-model-experiments.md) REJECTED.

- Protocol e3a7d16. Added online_mixture, replay and tests.
  python -m pytest tests/v2/test_online_mixture.py -q --tb=short
  exposed object dtype in a wholly pending batch. Forced numeric
  release times, both tests passed. python -u scripts/offline_v2/run_online_mixture.py
  completed five markets in two periods. Zero passes. Rebuilt decay,
  fixture pooling, weights, first choices and returns in DuckDB.
  Largest probability error below 6e-14. No live changes. Next
  check whether the simultaneous lines themselves imply any price
  inconsistencies under protocol 128, irrespective of past grades.

### 2026-12-23 - Account for the 079 and 097 forecast gap

Status: [126](ev-model-experiments.md) VERIFIED, edge UNPROVEN.

- Exposed the existing training receipt classification without
  changing the selection rule. Added receipt_attribution, runner
  and interaction test. python -u scripts/offline_v2/run_receipt_attribution.py
  matched six observation fingerprints and both paired training
  digests. Eight refits and six orders reconciled all three differences
  within 1e-8. Missing receipts dominated. 693 missing role histories,
  291 outside domain and 18 verified total-shot scores. The 096
  history recovery was already rejected. No frozen changes.
  python -m pytest tests/v2 -q --tb=short passed 818 in 33.93 s.
  Next test the preregistered adaptive mixture 127 across both periods.

### 2026-12-23 - Recalibrate without scope errors and verify first shot pair

Status: [125](ev-model-experiments.md) REJECTED. [First shot pair](v2-backend-verification-status.md)
VERIFIED. Forward performance UNPROVEN.

- Found preserved runner 4f44f6d on main, no process or output yet.
  python -u scripts/offline_v2/run_scope_replay.py completed on two
  affected markets with 5,137 decisions per study. All four failed.
  Independent DuckDB check initially used a reserved alias. Renamed
  it and reproduced all four probability losses, returns, timing,
  exact exclusions, first actions and official coverage. No mismatch.
- Guarded readback for 16363733 after scheduler 51212139231
  reproduced 52/52 source prices, 105/105 scores and all 42
  adaptive probabilities and EV. No totalShots offer or result.
  No new activation. Next isolate paired training differences under
  [126](ev-model-experiments.md) before further model changes.

### 2026-12-22 - Verify scope release and first corrected live capture

Status: [capture and publication](v2-backend-verification-status.md)
VERIFIED. Forward evidence PARTIAL. [125](ev-model-experiments.md)
specified before recalibration.

- python -u scripts/forward_v2/rebuild_formula_performance.py --apply
  checked 1,964,462 rows and rebuilt 368 projections. Readback and
  six public API requests on 4f24663 matched. 1,941,755 total and
  538,361 positive observations before new fixture grades.
- gh run watch 51164480415 --exit-status --interval 20 succeeded.
  V2 read-only verification of 16541571 matched the event, kickoff,
  payload hash and 19 prices. Initial fingerprint probe included
  Mongo ObjectId and failed serialization. Repeated with the standard
  _id exclusion. 60/60 original scores valid. Verified EV, timing and
  both fit IDs for 24 adaptive observations. No positive adaptive EV.
  Two virtual V6 choices, zero grades. Next check a later distinct
  capture, exact T-10, release and grades when available. Before
  then isolate training effects on the two affected historical markets.

### 2026-12-22 - Verify hosted training and correct Kambi team scope

Status: [source mapping](v2-backend-verification-status.md) VERIFIED,
[forward advantage](ev-model-experiments.md) UNPROVEN.

- gh workflow run ev-shadow-settlement.yml --ref main -f dry_run=false
  succeeded, run 51161286685 on e9940f2. Verified both public
  comparison totals and three match views. python -u scripts/offline_v2/run_shot_support.py
  --fit-id c466c88c30e5165904971f37de17f3df9302b41f6c32857948d5c1d77ac781d3
  reproduced 1,132 and 923 observations, 272 deletion tests.
- Checked the 109 label exceptions from 102. Compared Kambi
  criterion, side prices, times, event and hash at the 124 cutoff.
  Two repeated projections, missing odds on some outcomes. The
  initial strict uniqueness check and direct price lookup failed.
  Collapsed identical projections and compared quoted sides only.
  Of 129,523 snapshots, 161 additional errors on ten fixtures.
  python -m pytest tests/v2/test_odds_ingest.py -k criterion_scope -q --tb=short
  reproduced Sydney home as total. Corrected mapper and discovery.
  python -u scripts/offline_v2/audit_market_scopes.py verified all
  34 raw hashes, 161 exclusions and 1,366 retained prices. Counted
  60 model scores and two selections. Rechecked 120/123 choice
  files against original keys. Three graded choices removed from
  each. No replacement bets or changes to original grades.
- Updated API, comparison_v3, offline inputs and calibration lineage.
  python -m pytest tests/v2 -q --tb=short passed 817 in 30.95 s.
  python -u scripts/forward_v2/train_adaptive_ev.py with and without
  --shots, first --dry-run then write. 8,524 and 2,467 V6 scores
  passed integrity. 6,460 and 1,130 observations after exclusions.
  python -u scripts/forward_v2/train_verified_ev.py produced 5,212
  and 921 paired rows, each on 123 matches. Repeated run_shot_support.py
  --fit-id 937ebeaa6a3a2391ce396ead5eb616910026f9e5d6b8ece3eff8c5a6210344f9
  reproduced 1,130/921 and 272 deletions. Next verify derived
  projection, published reads and the next real capture.

### 2026-12-22 - Separate minute intervals from regular markets

Status: [124](ev-model-experiments.md) and [projection](v2-backend-verification-status.md)
VERIFIED. Future live import and advantage UNPROVEN.

- Protocol b057286. python scripts/offline_v2/run_closing_coverage.py
  reconciled five markets. 1,153/1,155 conditional pairs, 8/707
  graded choices with official closes. V2 read-only Kambi replay
  matched all 22 hashes. Reproduced 39 conflicting interval keys.
  Corrected mapper kept 1,332 prices and removed 95 interval rows.
- python -m pytest tests/v2/test_odds_ingest.py -k interval -q --tb=short
  reproduced the defect. After correction all 19 file tests passed.
  Initial match/hash uniqueness assertion failed. Added receipt time
  and event identity. python -u scripts/offline_v2/audit_interval_markets.py
  verified 1,949 exclusions across 286 fixtures. Applied exact keys
  in future capture, calibration inputs, evaluation and API reads.
  python -u scripts/forward_v2/train_adaptive_ev.py --shots --dry-run
  excluded 5 and retained 1,132 observations on 149 fixtures.
- Preflight uncovered obsolete _filtered import in rebuild script.
  Updated to _matching_rows, checked the DB name and verified a
  7,022-row sample. python -u scripts/forward_v2/rebuild_formula_performance.py --apply
  validated 1,964,462 source rows and created a separate projection
  over 368 fixtures. Readback verified 18,919 exclusions and the
  three affected V6 match views. python -m pytest tests/v2 -q --tb=short
  passed 815 in 26.91 s. Next verify hosted training, published
  comparison and first newly collected odds.

### 2026-12-22 - Isolate repeated observations during fitting

Status: [123](ev-model-experiments.md) REJECTED, arithmetic VERIFIED,
advantage UNPROVEN.

- Added optional opening-only training in team_memory, pinned
  input loader, run_training_receipts and regression test. Protocol
  d13fe9b. python -u scripts/offline_v2/run_training_receipts.py
  reproduced 120 to 1e-8 and completed five comparisons. Direct
  DuckDB checks verified times, probabilities of the reference,
  graded rows, Brier, selections, profit and closing comparisons.
  4,327 first rows of 10,495 graded, 11,627 decisions unchanged.
  All five missed price. On goal +10.99% on 189, lower -4.25%.
- python -m pytest tests/v2/test_team_memory.py -q --tb=short
  initially 5 passed and 1 failed. Synthetic first prior was
  unavailable on the next UTC day. Moved the test decision later
  without relaxing the guard. Rerun 6 passed. python scripts/offline_v2/run_choice_timing.py
  reconciled after sharing the loader. python -m pytest tests/v2 -q --tb=short
  passed 808 in 36.93 s. No operational change. Next check new
  079 and 097 prices against source timestamps and role values.
  The missing independent prices and exact closing links cannot
  be replaced by more splits of this historical return.

### 2026-12-22 - Reconcile decision timing

Status: [122](ev-model-experiments.md) attribution VERIFIED,
advantage UNPROVEN. Protocol 3170467.

- Added choice_timing.sql and run_choice_timing. Direct DuckDB
  calculation and python scripts/offline_v2/run_choice_timing.py
  matched. All five pins, graded price totals, selections, profit
  and closing pairs reconcile. No new score or selection rule.
- 148 graded first shot-on-goal choices returned 29.62 units and
  13 later choices 4.46. All ten timing groups had worse Brier
  than price. Later opportunities alone cannot explain 121.
  Next check the effect of repeated quotes on fitting separately
  from choice timing. Actual new prices still needed for 097.

### 2026-12-22 - Missing grades and older fixture challenge

Status: [121](ev-model-experiments.md) bounds VERIFIED, transfer
REJECTED, forward advantage UNPROVEN.

- Shared calibration between the 120 and historical 121 runners.
  Added run_memory_challenge, adjustable multiplicity in earlier_season
  and tests. python -u scripts/offline_v2/run_memory_challenge.py
  completed five comparisons under 4762cdf. Pinned 120 predictions.
  Python/DuckDB independently verified earlier decisions, cutoffs,
  uniqueness, wins, returns for both models and V2 return extremes
  and closing intersections. 10,866 earlier prices after warm-up.
  All ten model/market combinations had negative earlier returns.
- Shots on goal would retain +3.22% in V2 even losing 28/28 unknown
  choices. V1 had 24 wins on 72 choices, -32.68%. First openings only
  and proxy release times limit comparison. No promotion.
- python -m pytest tests/v2/test_team_memory.py tests/v2/test_earlier_season.py tests/v2/test_grade_bounds.py -q --tb=short
  passed 9. python -m pytest tests/v2 -q --tb=short passed 807.
  Next distinguish first-price effects from multiple opportunities
  on the same fixtures, without changing eligibility or optimizing
  thresholds. Verify new official odds and receipt links when due.

### 2026-12-22 - Compare short and longer histories

Status: [120](ev-model-experiments.md) REJECTED, [121](ev-model-experiments.md)
registered, advantage UNPROVEN.

- Added team_memory, runner, shared count inputs and tests.
  python -u scripts/offline_v2/run_team_memory.py completed 5/5.
  Independent DuckDB key comparison to 119 and recomputation of
  timing, choice and metrics passed on 11,627 prices and 10,495
  grades. Full-time shots and corners beat the shorter control
  with adjusted bounds. No target beat price on Brier.
- python -m pytest tests/v2/test_team_memory.py tests/v2/test_ordinal_price.py tests/v2/test_team_errors.py -q --tb=short
  passed 12. Shots on goal +21.17% on 161 choices without a single
  verified closing comparison in that group. Next bound the missing
  grades and test the identical method chronologically within V1.

### 2026-12-22 - Check role availability before new prices

Status: history availability VERIFIED, [120](ev-model-experiments.md)
registered, new odds UNPROVEN.

- Guarded read-only V2 Python query at 14:51:34 UTC. Verified V6
  artifact SHA and extracted domain. Applied _history_match_keys,
  _build_history_groups and _recent_mean to canonical games in the
  next seven days. 253 earlier receipts and 4,554 stats. All 15
  fixtures had both role means for each target, 9 had at least
  five observations in each role, none had ten in both. No future
  V6 scores. Test longer memory separately from production.

### 2026-12-22 - Ordered counts versus binary results

Status: [119](ev-model-experiments.md) REJECTED, arithmetic VERIFIED,
forward edge UNPROVEN.

- Shared the 104 input checks and offline runner with ordinal_price.
  python -u scripts/offline_v2/run_ordinal_price.py completed five
  chronological comparisons under d3699eb. 11,627 prices, 10,495
  graded, zero passes. Only second-half corners beat all three
  Brier references. ROI was -1.18% on 286 graded choices.
- Independent Python/DuckDB checks on data/v2/research_119 parquet
  verified unique keys, time ordering, sides from period counts,
  prices, all 20 Briers, first choices, graded ROI and later CLV.
  Initial missing-key join kept JSON quotes and returned zero.
  json_extract_string matched 615/693 keys, 483 graded. All other
  78 fell inside the excluded 15 minutes in 081 input.json.
- python -m pytest tests/v2/test_ordinal_price.py tests/v2/test_team_errors.py -q --tb=short
  passed 8. python -m pytest tests/v2 -q --tb=short passed 802.
  No live model or grade changes. Next inspect live role availability
  for upcoming teams before 079 and 097 receive fresh shot prices.

### 2026-12-22 - Hosted recovery and verified shot training

Status: hosted pipeline and [118](ev-model-experiments.md)
training reproduction `VERIFIED`, forward returns `UNPROVEN`.

- gh workflow run ev-shadow-settlement.yml --ref main -f dry_run=false
  and gh run watch 51083178787 --exit-status --interval 20.
  Success on f4252d1. Five downstream audits, archive evaluation and
  paired fitting completed. Read-only V2 checks reproduced the
  quarantine and original digest on all 9,567 rows. Health report
  still warns, with 17 old fixtures lacking exact receipt timing.
  [Details](v2-backend-verification-status.md).
- Added shot_support, runner and tests under protocol 91ffd43.
  python -u scripts/offline_v2/run_shot_support.py --fit-id 30acc049350aa0d1004cfc733fa28a1a52161219d9d3d51df5f3f9987bf22eb2
  initially stopped on fixture 16310992 with two kickoff dates.
  Checked both reference samples directly for original times. Replicated
  the registered parent decay while flagging the mismatch and retaining
  strict exact time for 097. Rerun reproduced 149 parent and 123 paired
  training fixtures, 272 deletion fits and both sets of coefficients.
  python -m pytest tests/v2/test_shot_support.py -q --tb=short passed 2.
  python -m pytest tests/v2 -q --tb=short passed 797 in 22.62 s.
- Only 2 total-shot fixtures, 18 rows and 1.70% of paired training
  weight. Algebraic positive-EV conditions remain restrictive. Zero
  097 forecasts and 15 upcoming fixtures within seven days. Next
  verify the first actual eligible price, cutoff and dual predictions.
  Historical replays with the new 097 pair are prohibited.

### 2026-12-22 - Compare the same operational opening window

Status: [117](ev-model-experiments.md) `REJECTED`, total shots
coverage `PARTIAL`.

- Read-only window inventory on 099 receipts and 081 anchors
  established common 36–84h availability. Protocol de2d573. Added
  common_window, runner, shared receipt loader and report arguments.
  python -u scripts/offline_v2/run_common_window.py produced 5,046
  earlier and 716 later forecasts. DuckDB independently reproduced
  Brier, ROI and closing pairs, with zero timing, repeated scope,
  correction, grade or choice failures.
- python -m pytest tests/v2/test_archive_prices.py -q --tb=short
  passed 6, failed 1 on an all-null single-sided odds column. Made
  the numeric conversion explicit without adding missing prices.
  python -m pytest tests/v2/test_archive_prices.py tests/v2/test_price_coherence.py -q --tb=short
  passed 12. python -m pytest tests/v2 -q --tb=short passed 795 in 24.49 s.
- Median on-target observation 79.99 vs 80.51 hours before kickoff,
  negative returns in both. No grade-independent V2 closing pairs.
  Next check new verified fit coverage after the corrected receipts.

### 2026-12-22 - Protect frozen grades from upstream revisions

Status: two automated runs `FAILED`, guarded V2 recovery `VERIFIED`,
hosted follow-up and first receipt for a new game `UNPROVEN`.

- gh run view 51059681405 --log-failed and 51078231630, job_runs
  and raw hash checks localized a source revision to 16363726.
  Aston Villa totalShots rose from 8 to 9. 844 differing rows and
  64 outcome flips in read-only comparison. 091 now passes three
  revised receipts. [Details](v2-backend-verification-status.md).
- Added preflight and durable market quarantine to formula journal
  results, recovery, CLI reporting and tests. python -m pytest
  tests/v2/test_formula_journal_results.py -q --tb=short first passed
  12 and failed 1 because the fake upsert lost the query identity.
  Fixed that fake, 13 passed. python -m pytest tests/v2 -q --tb=short
  passed 793 in 27.63 s.
- python scripts/forward_v2/refresh_formula_results.py --match-key sofascore:16363726 --dry-run
  followed by adding --match-key sofascore:16462550 --match-key sofascore:16541569
  reproduced 21,290 rows. python scripts/forward_v2/refresh_formula_results.py --max-seconds 240
  completed five scopes, 33,018 rows, 0 inserts, updates or conflicts.
  844 retained. All 9,567 Chelsea fingerprints unchanged. 592 pending.
  Next confirm hosted reporting retains the warning without blocking
  downstream audits. Source revision remains unresolved.

### 2026-12-22 - Compare first observed prices

Status: [116](ev-model-experiments.md) attribution `VERIFIED`.

- Protocol 2413778. Added price_sampling, runner and tests.
  python -u scripts/offline_v2/run_price_sampling.py initially
  stopped at pandas GroupBy.observed. Used explicit column access.
  Re-run accounted for 585 choices, 522 graded. DuckDB independently
  matched all nine choice groups, units, closing counts and six
  opening panels. python -m pytest tests/v2 -q --tb=short passed 791
  in 21.94 s.
- 20.77 of 21.81 on-target units came from first observations,
  at substantially different lead times from the earlier games.
  Next assess coverage inside a common operational price window.

### 2026-12-22 - Observed schedule and playing styles

Status: [115](ev-model-experiments.md) `REJECTED` across three markets.

- Protocol afda9ad. Added fixture_load, runner and tests. Shared the
  pressure history selection, style count fits and earlier-season
  replay. Updated [Swedish checklist](modell-checklista.md).
  python -u scripts/offline_v2/run_fixture_load.py produced 6,138
  earlier and 4,858 V2 predictions. DuckDB verified all 10,996
  control rows exactly against 113 and 105, with zero missing keys,
  timing, choice or outcome errors. Reproduced Brier, ROI and CLV.
- python -m pytest tests/v2/test_fixture_load.py tests/v2/test_style_matchup.py tests/v2/test_count_distribution.py tests/v2/test_earlier_season.py -q --tb=short
  passed 10. python -m pytest tests/v2 -q --tb=short passed 789 in
  22.69 s. Shots improved mean Brier twice but lost 0.12% on 98
  V2 choices. Shots on goal returned −17.85% and +10.24% across
  periods. The proxy cannot measure missing competitions or actual
  rest. Next check whether the difference in price sampling between
  periods affects comparability before attributing changes to form.

### 2026-12-22 - Compare recent forward grades to exact receipts

Status: hosted market reports and local receipt diagnostic `VERIFIED`,
historical evidence `PARTIAL`, first new grade `UNPROVEN`.

- gh run view 51024818972 --log and read-only V2 health and job
  queries verified write mode, four market reports, 39 scopes,
  105,294 unchanged rows, 0 conflicts. 12,025 pending in the batch.
- Added forward_receipts to refresh_formula_results, shared capture
  and evaluation hooks, tests and [details](v2-backend-verification-status.md).
  python scripts/forward_v2/refresh_formula_results.py --dry-run --max-seconds 1
  returned zero remaining scopes and missing_receipt for 981 rows.
  Independent timestamp comparison found all 20 fixtures have result
  and statistics receipts 30.168–365.441 s before the canonical time.
  No historical mutation, no performance claim.
- python -m pytest tests/v2/test_outcome_evidence.py tests/v2/test_adaptive_ev.py tests/v2/test_verified_pairs.py tests/v2/test_shot_calibration.py -q --tb=short
  passed 33. Added callback coverage for duplicate and pending rows.
  python -m pytest tests/v2 -q --tb=short passed 787 in 22.15 s.
  Next inspect recent_grade_receipts on the next hosted refresh and
  after a new finished fixture under the fixed writer.

### 2026-12-22 - Missing grade bounds

Status: [114](ev-model-experiments.md) bounds `VERIFIED`, edge `UNPROVEN`.

- Protocol 68af88b. Added grade_bounds, runner, tests and checklists.
  python -u scripts/offline_v2/run_grade_bounds.py identified 7, 30 and
  26 unknown choices. Recomputed all nine paired intervals of possible
  Brier differences with direct squared errors on a larger integer
  grid and all three ROI ranges from saved prices. All matched.
  None of 32 exact closing pairs had a verified grade.
- python -m pytest tests/v2/test_grade_bounds.py -q --tb=short passed 2.
  python -m pytest tests/v2 -q --tb=short passed 786 in 22.97 s.
  Even best-case missing outcomes fail the ROI screen on shots
  and corners. Next verify automated forward diagnostics and raw
  receipt matching before relying on future outcomes.

### 2026-12-22 - Falsification on earlier historical prices

Status: [113](ev-model-experiments.md) shots on goal and corners
`REJECTED`, total shots `UNPROVEN`.

- Protocol d51cf13. Added earlier_season, runner and two tests.
  python -u scripts/offline_v2/run_earlier_season.py scored 6,138
  first-price observations on disjoint fixtures. DuckDB verified
  timing, outcomes, unique keys, selection, Brier, ROI and historical
  closing pairs. Zero inconsistencies. python -m pytest
  tests/v2/test_earlier_season.py -q --tb=short passed 2.
- 112 shots on goal lost 26.93% on 57 choices and 105 lost 36.62%
  on 53. V1 timing is assumed. The V2 winning estimate did not
  replicate here. Next bound the effect of missing verified V2 grades.

### 2026-12-22 - Count dispersion and team dependence

Status: [112](ev-model-experiments.md) `REJECTED` across three markets.

- Protocol 0e84d0a. Added count_distribution, runner and tests.
  python -u scripts/offline_v2/run_count_distribution.py produced
  12,177 held-out archive rows and 4,858 V2 predictions. DuckDB
  reproduced grades, choices, Brier, ROI and CLV. Zero duplicate,
  timing or outcome errors. All control predictions exactly matched
  105. Shots on goal +11.33% on 211 choices, both intervals span zero.
- python -m pytest tests/v2/test_count_distribution.py -q --tb=short
  initially 3 passed and 1 failed due to a test indexing the variance
  instead of covariance. Corrected the expected matrix index, 4 passed.
- Next challenge both 105 and 112 on different fixtures from 099
  using only earlier count training. V1 release times remain proxies.

### 2026-12-22 - Separate forward evidence by market

Status: reporting `VERIFIED` locally. Forward edge `UNPROVEN`.

- Added descriptive groups and domain checks in adaptive_evaluation and
  tests for 078, 079 and 097. No new candidates, scores or grade writes.
- python -m pytest tests/v2/test_adaptive_ev.py tests/v2/test_shot_calibration.py tests/v2/test_verified_pairs.py tests/v2/test_formula_performance_api.py -q --tb=short
  passed 38. python -m pytest tests/v2 -q --tb=short passed 778.
- Read formula_results for each of the four IDs before and after the
  change. All four pooled report digests matched, zero invalid rows.
  python scripts/forward_v2/refresh_formula_results.py --dry-run --max-seconds 1
  reproduced 324/324/306 corner rows, 27 shots-on-goal rows, zero total
  shot rows and zero paired rows for 097. The bounded dry run left
  39 scopes unprocessed. [Metrics](ev-model-experiments.md).
- Next verify the hosted report and the first new 097 in-domain price.

### 2026-12-22 - Fixed-player shot revisions

Status: [111](ev-model-experiments.md) `REJECTED` on both markets.

- Registered c0bb077. Added player_revisions, runner, tests and
  checklists. `python -u scripts/offline_v2/run_player_revisions.py`
  linked 1,624 later same-line anchors, 1,012 predictions, 813
  grades and 153 graded selections. Both estimates lost to price.
  DuckDB independently reproduced Brier, ROI and CLV with no
  duplicate, timing, feature, outcome or choice errors.
- `python -m pytest tests/v2/test_player_revisions.py -q --tb=short`
  passed 3. `python -m pytest tests/v2 -q --tb=short` passed 778
  in 44.71 s. The forward 079 and 097 reports currently pool
  both shot statistics. Next separate diagnostic support and
  graded performance before any new forward observations.

### 2026-12-22 - Rank simultaneous team and total prices

Status: [110](ev-model-experiments.md) `REJECTED` across three markets.

- Registered 31ffdd4. Added relative_rank, runner, tests and shared
  player_signal design. `python -u scripts/offline_v2/run_relative_rank.py`
  produced 4,824 predictions on 1,608 triples, 4,062 grades and 528
  graded choices. Independent DuckDB grouping and earliest choice
  audit reproduced Brier, ROI and CLV. Zero timing, grading or
  probability sum failures. Shots on goal +9.00%, but worse than
  the control throughout the paired interval.
- `python -m pytest tests/v2/test_relative_rank.py tests/v2/test_player_signal.py -q --tb=short`
  passed 7. Inventory of pinned 083 player ladders found two or
  more valid receipts on 263 on-target fixtures and 128 shot
  fixtures. 256 and 127 changed top-five implied volumes or
  individual rates. Next test player price changes while holding
  participant, line and team identity constant.

### 2026-12-22 - Fixed choice comparison by week

Status: [109](ev-model-experiments.md) attribution `VERIFIED`,
forward advantage `UNPROVEN`.

- At 09:28 UTC a guarded read of adaptive_ev_models reproduced
  both 097 fingerprints and reference models. No observations or
  upcoming V6 scores. First 16541571 checkpoint opens near 20:41
  UTC according to pick_due_checkpoint. No new finals after Dec 21.
- Registered 5c4f80e. Added choice_attribution, runner, tests and
  checklists. `python -u scripts/offline_v2/run_choice_attribution.py`
  verified all 565 choices, 507 settled. DuckDB independent ranking
  and profit reconstruction matched all choices of both models.
  `python -m pytest tests/v2/test_choice_attribution.py -q --tb=short`
  passed 3. Identical shots-on-goal choices made +21.55 of +20.31
  units. Weekly ROI interval includes zero. Next test an explicit
  within-fixture probability comparison on simultaneous prices.

### 2026-12-22 - Missing form sensitivity

Status: [108](ev-model-experiments.md) stress replay `VERIFIED`,
accuracy improvement `UNPROVEN`.

- Added run_history_gap, parameterized pressure.Profiles, tests
  and checklists. Registered f7ef50f. `python -u scripts/offline_v2/run_history_gap.py`
  reproduced 4,858 pinned forecasts to 5.56e-17. Removing recent
  form at inference cost 102 prices. Independent DuckDB check
  reproduced 3,996 grades, Brier and changes. 975/4,756 prices
  moved by five percentage points or more. No timing errors or
  duplicate keys. All three adjusted intervals include zero.
- `python -m pytest tests/v2/test_pressure.py tests/v2/test_style_matchup.py -q --tb=short`
  passed 7. `python -m pytest tests/v2 -q --tb=short` passed 769
  in 22.74 s. No inference about the specific 107 additions.
  Next confirm the timing and fixture identity for the first
  scheduled in-domain quotes and the paired 097 scores.

### 2026-12-22 - Missing A-League history and daily profiles

Status: [107](ev-model-experiments.md) insert and [profile checks](v2-backend-verification-status.md)
`VERIFIED`. Wider source gap `PARTIAL`. Historical odds `BLOCKED`.

- Added capture_missing_history, recover_missing_history,
  enrichment/missing_history, tests, reports and checklists.
  Registered 5090424. Read-only date checks across V2 and both
  references found no usable prices in the 40-day gap. Dec 12
  provider probes returned 404, 200 (three requests left), 403
  and 200 with usable event and statistic coverage. Used only
  the latter for recovery. `python -u scripts/offline_v2/capture_missing_history.py`
  used 61 calls on 40 days, 41 A-League rows, 22 IDs, one postponed.
- `python -u scripts/offline_v2/recover_missing_history.py` preflight,
  then `python -u scripts/offline_v2/recover_missing_history.py --insert-digest 7120d738eec080ef335e1897687b2c2905e327a72945d1a19f875b841f6ff583`
  verified 5,668 documents including 21 new finals and 5,542
  statistics. Repeat preflight zero missing. Independent 091
  verification passed 21/21, no retroactive prices or scores.
  `gh workflow run update-teamstats-and-teamprofiles.yml --ref main -f profiles_only=true`
  and `gh run view 51021138677 --log` confirmed 292 profiles.
  Database comparison found zero differences on 378 stat pairs.
- `python -m pytest tests/v2/test_missing_history.py tests/v2/test_outcome_evidence.py -q --tb=short`
  passed 6. `python -m pytest tests/v2 -q --tb=short` passed 768
  in 21.62 s. No historical odds available to establish an edge.
  Next measure the effect of missing weeks on lagged features
  and confirm first new supported quotes once the window opens.

### 2026-12-22 - Prior-season style calibration

Status: [106](ev-model-experiments.md) `REJECTED` for all three targets.

- Added style_transfer and runner, tests and checklists. Shared
  105 inputs and profile fitting. Registered e93bf10.
  `python -u scripts/offline_v2/run_style_transfer.py` and two
  tests first failed on pandas GroupBy.observed property collision.
  Explicit column selection fixed both. Replayed 6,517 forecasts,
  5,661 grades, 135 graded choices. Independent DuckDB audit
  reproduced Brier, ROI and later prices with no timing, grade,
  delta, duplicate or earliest-choice errors. All 4,858 keys from
  105 matched. Shots on goal lost to price on the same fixtures
  despite +22.21% on only 29 graded picks and no graded CLV.
- `python -m pytest tests/v2/test_style_transfer.py tests/v2/test_style_matchup.py -q --tb=short`
  passed 4. `python -m pytest tests/v2 -q --tb=short` passed 766
  in 24.14 s. Next investigate Nov 9 to Dec 18 price coverage
  across stored sources. Forward evidence is still missing.

### 2026-12-22 - Interactions between styles

Status: [105](ev-model-experiments.md) `REJECTED` on all targets.

- Added style_matchup, capture and run scripts, tests and checklists.
  Parameterized shared pressure profiles and receipt readers.
  Registered 99d041b. `python -u scripts/offline_v2/capture_style_matchup.py`
  verified 567 receipts, 566 complete before consistency checks.
  `python -u scripts/offline_v2/run_style_matchup.py` trained six
  models using 9,848 team rows. DuckDB verified 4,858 predictions,
  4,080 grades and 507 graded choices. No duplicate, timing,
  feature delta, grade or earliest selection errors. Shots on goal
  beat mean Brier references with +9.49% on 214 virtual choices.
  ROI lower bound −4.23%. 18 closes on 238 early choices and none
  paired with grades. No deployment.
- `python -m pytest tests/v2/test_style_matchup.py tests/v2/test_pressure.py -q --tb=short`
  passed 6. `python -m pytest tests/v2 -q --tb=short` passed 764 in
  21.07 s. First 099 quote Nov 28, 2025 UTC. 4,185 earlier verified
  fixtures before Nov 1. Next test whether estimating the price
  adjustment from the prior season transfers to the later one.

### 2026-12-22 - Team-specific market errors

Status: [104](ev-model-experiments.md) `REJECTED` across five markets.

- Added team_errors, run_team_errors, tests, checklists. Shared
  verified price and outcome universes with run_closing_transfer
  and explicit adjustment count with run_price_coherence.
  Registered 29e757e. `python -u scripts/offline_v2/run_team_errors.py`
  produced 11,627 prices and 10,495 grades. 429 graded selections,
  none profitable by target. Second-half corner Brier beat price
  but lost to calibration. Independent DuckDB grouping and anti-join
  reproduced Brier, ROI and CLV with no duplicate keys, timing,
  grade or choice errors.
- `python -m pytest tests/v2/test_team_errors.py tests/v2/test_closing_transfer.py -q --tb=short`
  passed 10. `python -m pytest tests/v2 -q --tb=short` passed 762 in
  22.09 s. DuckDB inventory of team_stats_long found 6,171 matches
  with final-third entries and successful crosses. Next separate
  interactions between styles from the predictive value of their
  individual statistics. Forward improvement remains unproven.

### 2026-12-22 - Opposing goalkeeper quotes

Status: [103](ev-model-experiments.md) `REJECTED`, forward edge `UNPROVEN`.

- Added keeper_signal, run_keeper_signal, tests and checklists.
  Shared price evaluation with run_pressure in run_price_coherence.
  Explicit same-receipt clock in player_signal. Registered 52480d1.
  `python -u scripts/offline_v2/run_keeper_signal.py` linked 2,489
  prices. 1,633 grades across 243 fixtures. Worse than price and
  control. +1.30% ROI on 236 picks with lower bound −11.95%.
  DuckDB independently reproduced Brier, earliest selection, ROI,
  side and discrepancy, 0 duplicate, timing or outcome errors.
  17 official closes, 15 missing identical receipts and two without
  labels in 091. Historical price and ROI samples are disjoint.
- `python -m pytest tests/v2/test_keeper_signal.py tests/v2/test_player_signal.py tests/v2/test_shot_offers.py -q --tb=short`
  passed 9. `python -m pytest tests/v2 -q --tb=short` passed 759 in
  25.78 s. Next test whether team-specific market errors persist
  across fixtures after shared calibration.

### 2026-12-22 - Kambi shot coverage

Status: [102](ev-model-experiments.md) source direction `VERIFIED`,
exact linkage `PARTIAL`.

- Added capture_shot_offers, run_shot_offers, shot_offers, tests,
  optional totals projection for 083/090 helpers and checklists.
  Registered 5c3be61. `python -u scripts/offline_v2/capture_shot_offers.py`
  read 902 projections. `python scripts/offline_v2/run_shot_offers.py`
  verified 897 receipts and 4,245/4,311 anchors. No under outcome
  across 17,632 full-time shot outcomes. 27 anchors failed receipt
  checks, 39 lacked an exact verified line.
  `python -m pytest tests/v2/test_shot_offers.py tests/v2/test_player_signal.py -q --tb=short`
  passed 6. Next assess the combination of same-receipt goalkeeper
  saves and goals against direct shots-on-goal quotes.

### 2026-12-22 - Fixed-choice price margin sensitivity

Status: [101](ev-model-experiments.md) diagnostic `VERIFIED`.
100 remains `REJECTED` with no model or policy change.

- Added margin_stress, run_margin_stress, tests and checklists.
  Protocol c97bf19. `python scripts/offline_v2/run_margin_stress.py`
  kept 768 exact choices. DuckDB recomputed the December match medians
  and every price from the original three priced files. Zero membership,
  odds, EV or return discrepancies. At the observed December overround,
  325/325 full, 243/303 first-half, 0/140 second-half EVs stayed
  positive. This measures historical sensitivity only.
- `python -m pytest tests/v2/test_margin_stress.py -q --tb=short`
  passed 2. `python -m pytest tests/v2 -q --tb=short` passed 754 in
  20.83 s. The next justified data check is whether two-sided prices
  for the shot markets exist elsewhere in the corresponding raw events.
  Do not impute shot margins from corner prices.

### 2026-12-22 - Season transfer of closing movements

Status: [100](ev-model-experiments.md) `REJECTED` on all five targets.

- Added closing_transfer and run_closing_transfer, reused verified
  half counts, parameterized paired corrections, tests and checklists.
  Protocol 1bd3738. `python scripts/offline_v2/run_closing_transfer.py --coverage-only`
  verified 10,042 training pairs. The first full run failed on the
  all-null JSON under column for single-sided shots. Explicit numeric
  conversion and regression test added. `python scripts/offline_v2/run_closing_transfer.py`
  made 11,627 forecasts, 10,495 graded, 718 matched closing pairs.
  DuckDB independently reproduced Brier, ROI and movement errors with
  no duplicate keys, timing, outcome, close or selection discrepancies.
  `python -m pytest tests/v2/test_closing_transfer.py tests/v2/test_price_coherence.py -q --tb=short`
  passed 12. `python -m pytest tests/v2 -q --tb=short` passed 752 in
  22.65 s before the final all-null regression assertion.
- No 2H corner pick on any match with an official closing comparison.
  Mean total 2H overround rose from 7.91% in August to 11.45% in
  December on pinned quotes. Next quantify the effect of December
  margins on the unchanged choices. No model retained.

### 2026-12-22 - Archive recovery and hosted 097 dry run

Status: [099](ev-model-experiments.md) inventory and 097 hosted dry
run `VERIFIED`. New forward results and profitability `UNPROVEN`.

- Added archive_prices, recover_archive_prices and tests, updated
  checklists. Protocol a6c9d18. `python scripts/offline_v2/recover_archive_prices.py`
  exported 108,728 historical prices for 936 fixtures including 4,338
  prices from missing stat/period blocks. Independent pandas UTC
  grouping, exact-key merge and timing audit found zero duplicate
  keys or differences on all 108,728 first and 17,387 closing prices.
  `python -m pytest tests/v2/test_archive_prices.py -q --tb=short`
  passed 5. `python -m pytest tests/v2 -q --tb=short` passed 745 in
  20.51 s. 140 fixtures with pairs cannot satisfy forward criteria.
- `gh workflow run ev-shadow-settlement.yml --ref main -f dry_run=true`
  and `gh run view 51009418446 --log` confirmed successful dry run
  on fe5eb0a. Both 097 evaluations printed. Both fit statuses unchanged.
  First live 097 prices still pending. Next test whether 099 historical
  closing movement can predict later V2 closing movement without
  conditioning the price selection on future availability.

### 2026-12-22 - Chance quality and opponent overlap

Status: [098](ev-model-experiments.md) `REJECTED` on all targets.

- Added quality_mix, run_quality_mix, tests and checklists. Registered
  4a9f3e6. `python scripts/offline_v2/run_quality_mix.py --coverage-only`
  verified 3,098 prior maps. `python scripts/offline_v2/run_quality_mix.py`
  made 4,668 predictions with 3,948 grades. Of 490 graded picks none
  had official CLV. DuckDB verified Brier, ROI and later prices with
  zero duplicate, time, grade, overlap range or earliest-choice errors.
  `python -m pytest tests/v2/test_quality_mix.py -q --tb=short` passed
  3 and `python -m pytest tests/v2 -q --tb=short` passed 740 in 22.44 s.
- DuckDB anti-join of normalized snapshots vs exact primary markets
  found missing historical stat/period combinations on existing
  fixtures. 70 total shot and 68 on-target fixture candidates before
  timing/type checks. Initial local-zone timestamps would shift prices
  by an hour. Use explicit UTC like the V1 extractor. Next require
  verified identity, unambiguous half-lines and earlier forward receipts.

### 2026-12-22 - Prospective corroborated training pairs

Status: [097](ev-model-experiments.md) fit and storage `VERIFIED`.
Hosted refit, new quotes, settlement and advantage `UNPROVEN`.

- Registered a53c060. Shared training_receipts across the offline
  captures and live fit. Added train_verified_ev to settlement,
  paired adaptive predictions, journal loading, refresh reporting,
  workflow and evaluation tests. Only train on a changed original
  digest. Keep independent 078/079 and new 097 observations.
- `python -u scripts/forward_v2/train_verified_ev.py --dry-run` then
  `python -u scripts/forward_v2/train_verified_ev.py` froze two V2
  shadow pairs at 08:18:58 and 08:19:03 UTC, 120 matches each.
  5,036 corner rows and 869 on-target rows. Zero total-shot rows.
  Readback checked both hashes, complete nested originals, time
  ordering and one document each. Zero observations, no pre-existing
  scores on future fixtures. 15 fixtures inside seven days, earliest
  16541571 on Dec 26 08:40 UTC. Repeated dry run returned unchanged
  for both. No old rows updated.
- `python -m pytest tests/v2/test_verified_pairs.py tests/v2/test_automation_contract.py -q --tb=short`
  initially failed twice on a mutated test fit. Corrected its identity
  and skipped prediction on empty batches. 30 passed in 4.72 s.
  `python -m pytest tests/v2 -q --tb=short` passed 737 in 26.76 s.
  Next confirm hosted no-op, first paired score and future result
  timing. For new research check which independent market prices or
  non-overlapping historical blocks remain available before fitting.

### 2026-12-22 - Hosted shot fit and raw receipt timing

Status: `VERIFIED` [079 training](ev-model-experiments.md) on both stats,
same-receipt test `FAILED` in production. Local fix `VERIFIED`, future
[live writes](v2-backend-verification-status.md) `UNPROVEN`.

- `gh run view 50932204722 --log` confirmed 18 total-shot prices on nine
  offers across two fixtures. `python scripts/forward_v2/train_adaptive_ev.py --shots --dry-run`
  verified 2,467 V6 scores, 1,137 training rows. `python -u scripts/offline_v2/audit_adaptive_training.py`
  reproduced both latest digests. Both remained at 120 verified fixtures.
  Read-only V2 comparison of 16363726 and 16462550 verified six raw
  hashes and keys and 18 shots-on-goal grades. Home/away shots 19/8
  and 18/11, on goal 5/3 and 4/4, corners 8/0 and 5/3. Five positive
  079 observations lost. Raw times precede canonical by 48.298 s.
- Changed enrichment live and service and tests. The clock used batch
  start for raw and post-processing for canonical. One per-match receipt
  now follows the last response. Preserved previous identical releases.
  `python -m pytest tests/v2/test_match_enrichment_live.py -k live_write -q --tb=short`
  initially needed an insert-capable fake, then reproduced the mismatch.
  `python -m pytest tests/v2/test_match_enrichment_live.py tests/v2/test_match_enrichment.py tests/v2/test_outcome_evidence.py -q --tb=short`
  passed 26. `python -m pytest tests/v2 -q --tb=short` passed 733 in
  27.00 s. Next verify a fresh hosted receipt and isolate verified fits.

### 2026-12-21 - Role history, 079 support and training receipts

Status: [096](ev-model-experiments.md) `REJECTED` on all targets.
Both frozen training digests `VERIFIED`, raw support `PARTIAL`.

- Added role_history, run_role_history, shared pressure reporting,
  tests and checklists. Registered 4aad1b1. Read-only V6 query at
  21:12:49 UTC fit cutoff, 90-day kickoff window including pending
  fixtures. 2,467 shot scores, zero invalid. Reproduced all 693 missing
  total-shot keys from a fresh temporary capture. `python scripts/offline_v2/run_role_history.py --coverage-only`
  rebuilt 609 on 111 matches. `python scripts/offline_v2/run_role_history.py`
  produced 4,675 forecasts, 3,996 grades and 549 graded picks. DuckDB
  reproduced Brier, ROI and price CLV with no timing, grade, duplicate
  or first-selection discrepancies.
- Added per-stat training support, audit_adaptive_training, common
  sample selection and period-specific receipt checks. `python scripts/forward_v2/train_adaptive_ev.py --shots --dry-run`
  at 21:58:27 UTC audited 2,422 eligible-window scores, zero invalid.
  1,095 training rows on 519 offers and 147 matches, all shots on goal.
  `python -u scripts/offline_v2/audit_adaptive_training.py` reproduced
  both digests. 120/147 shot and 120/149 corner fixtures verified from
  same-fetch evidence. Most gaps were missing receipts. No changes
  to frozen models, historical data or the pooled 079 rule.
- `python -m pytest tests/v2/test_outcome_evidence.py tests/v2/test_adaptive_ev.py tests/v2/test_shot_calibration.py tests/v2/test_role_history.py -q --tb=short`
  passed 33. `python -m pytest tests/v2 -q --tb=short` passed 732 in
  21.41 s. Next verify the first new raw receipts after 23:00 UTC
  and isolate the effect of requiring corroborated training labels
  in a separate protocol.

### 2026-12-21 - Earlier shooter production and evening forward prices

Status: `VERIFIED` linkage and live price checks, [095](ev-model-experiments.md)
`REJECTED` for both targets. 079 still `UNPROVEN`.

- Added capture_shooters, run_shooters, shooters, tests, shared 083
  player ladders and updated checklists. Protocol 14bedb5.
  `python -u scripts/offline_v2/capture_shooters.py` linked 3,098
  complete maps. `python scripts/offline_v2/run_shooters.py` with
  --coverage-only then full produced 2,639 predictions and 2,187 grades.
  DuckDB independently reproduced Brier, ROI and price CLV with no
  timing, duplicate, grade, share or first-choice errors.
  `python -m pytest tests/v2/test_shooters.py tests/v2/test_player_signal.py -q --tb=short`
  passed 7. `python -m pytest tests/v2 -q --tb=short` passed 725 in 21.76 s.
- Read-only 079 query on formula_observations for Dec 21 20:00 UTC
  kickoffs matched closing_lines by exact market, scope, line, kickoff
  and offer. 12/12 early prices comparable, four positive with +4.49%
  mean CLV across three markets, two games. Six T-10 self-comparisons
  excluded. Results not due under the three-hour rule at this check.
  Next verify those final receipts once available. Check the distinct
  exposure count for the new total-shot training cohort before fitting.

### 2026-12-21 - Joint team corner distribution from handicap and total prices

Status: `VERIFIED` historical reconstruction. [094](ev-model-experiments.md)
`REJECTED` as a model.

- Added capture_corner_distribution, run_corner_distribution,
  corner_distribution, tests and checklist entries. Shared receipt
  handling with 090. Protocol 7cb6a62.
  `python -u scripts/offline_v2/capture_corner_distribution.py` read
  902 receipts. `python -u scripts/offline_v2/run_corner_distribution.py`
  reconstructed 896 distributions. Independent DuckDB audit matched
  1,181 grades, 68/162 wins and -28.32 units. No duplicate, grade,
  timing or selection errors. `python -m pytest tests/v2/test_corner_distribution.py -q --tb=short`
  passed 2. `python -m pytest tests/v2 -q --tb=short` passed 722 in 21.19 s.
- Team probabilities largely recoverable from total and handicap
  quotes, mean absolute difference .00945. No predictive advantage.
  Read-only source samples show Kambi participant names and shotmap
  player identities but different provider IDs. Next test unambiguous
  prior player linkage within a team, using only historical shot events.

### 2026-12-21 - Test pre-match pressure by half for corners

Status: `VERIFIED` historical replay, [093](ev-model-experiments.md)
`REJECTED` for both halves.

- Added run_half_pressure. Extended pressure, run_pressure and
  archive_integrity for half-specific histories and updated tests and
  checklists. Registered 17a2bc7. Confirmed 1,701 raw corner pairs
  on 567 matches. `python scripts/offline_v2/run_half_pressure.py`
  produced 3,478 predictions, 3,008 grades, -14.75 and -7.12 units.
  Independent DuckDB replay matched Brier, ROI and CLV with no timing,
  period, duplicate, grade or first-selection errors.
- `python -m pytest tests/v2/test_archive_integrity.py tests/v2/test_pressure.py -q --tb=short`
  passed 7, `python -m pytest tests/v2 -q --tb=short` passed 720 in 21.07 s.
  No reliable pressure gain. Three 081 receipt samples contained 20
  three-way corner handicaps (1002483456). Next price team corners
  independently from the total and handicap distributions.

### 2026-12-21 - Multiseason pressure trees and grade-independent CLV

Status: `VERIFIED` [092](ev-model-experiments.md) replay. All three
targets `REJECTED`. Long-term edge still `UNPROVEN`.

- Added capture_pressure, run_pressure, pressure and tests. Extended
  archive_integrity and price_coherence, updated checklists. Registered
  3bc24d6. `python -u scripts/offline_v2/capture_pressure.py` linked
  567 exact receipts. `python scripts/offline_v2/run_pressure.py` fit
  six count models on 10,114 team rows. 4,185 graded prices, 520 graded
  picks and zero paired official closes. Independent DuckDB audit
  reproduced Brier and returns with zero grade, timing, duplicate,
  first-choice or excluded-label errors.
- Rebuilt only write_report on pinned 092 predictions (6940a82d…6a48a83)
  after separating closing evidence. 29/560 early price comparisons,
  independently verified, all outside the graded set. `python -m pytest tests/v2/test_pressure.py -q --tb=short`
  passed 3, `python -m pytest tests/v2/test_price_coherence.py -q --tb=short`
  passed 5, `python -m pytest tests/v2 -q --tb=short` passed 719 in 20.98 s.
- Pressure did not reliably improve prediction. Next test how much
  historical half-specific pressure coverage survives strict timing and
  period checks before modeling the two halves of corners separately.

### 2026-12-21 - Verify V2 outcomes and preserve repeated fetch evidence

Status: `VERIFIED` [091 audit](ev-model-experiments.md) and local writer
tests. Historical evidence `PARTIAL`. [Hosted writer](v2-backend-verification-status.md)
`UNPROVEN` for this change.

- Added capture_outcome_evidence, run_outcome_evidence, outcome_evidence
  and tests. Fixed enrichment live, replay and backfill. Updated checklists.
  `python -u scripts/offline_v2/capture_outcome_evidence.py` linked 605
  records each for result, statistics and incidents on 630 fixtures.
  `python scripts/offline_v2/run_outcome_evidence.py` verified 567.
  25 missing same-time receipts, 21 result hash discrepancies, one
  incomplete final and 16 half conflicts. Independent raw FT, release,
  numeric/display and half-sum checks passed for all 1,701 retained
  pairs. Preserved historical grades and all 7,009 price keys.
- `python -m pytest tests/v2/test_outcome_evidence.py tests/v2/test_match_enrichment_live.py tests/v2/test_match_enrichment.py -q --tb=short`
  passed 24. `python -m pytest tests/v2 -q --tb=short` passed 715 in
  20.14 s. Same-timestamp retry stable, later fetch distinct. No
  independent Unibet grade feed. Next check a real new finished
  receipt. For modeling, use the audited histories to test attacking
  pressure from blocked shots, penalty area shots and clearances.

### 2026-12-21 - Pre-match 1X2 and goal total as context

Status: `VERIFIED` historical calculation, [090](ev-model-experiments.md)
`REJECTED` on all targets. Independent sportsbook settlement `UNPROVEN`.

- Added capture_goal_context, run_goal_context, goal_context and tests.
  Shared raw projection, strength link and three-way parsing. Updated
  both checklists. Registered 552f94d. `python -u scripts/offline_v2/capture_goal_context.py`
  read 902 receipts. `python scripts/offline_v2/run_goal_context.py`
  used 897 valid receipts, 4,876 graded predictions, 559 selections.
  DuckDB independently reproduced Brier, ROI and CLV, zero grade,
  timestamp, earliest-selection, intensity or orientation errors.
  `python -m pytest tests/v2/test_goal_context.py -q --tb=short` passed
  3 and `python -m pytest tests/v2 -q --tb=short` passed 711 in 22.31 s.
- Compared legacy_settlement_matches_verified on 117,369 exact-ID
  archive grades with pre-match snapshots. All 38 mismatches involved
  13472606, where legacy full time used first-half counts. No independent
  Unibet grades found. Next verify V2 counts against same-receipt raw
  fields, halves and finality before using them in further training.

### 2026-12-21 - Verify raw copies and isolate archive sensitivity

Status: `VERIFIED` historical reconciliation, [089](ev-model-experiments.md)
`REJECTED` as a model. Forward profitability `UNPROVEN`.

- Added capture_archive_counts, run_reconciled_strength and tests,
  extended archive_integrity, updated both checklists. Protocols
  43bc8df, 3ef515a. `python -u scripts/offline_v2/capture_archive_counts.py`
  projected 16,253 copies read-only. `python scripts/offline_v2/run_reconciled_strength.py --capture-sha256 61301da6442b76e3c658203f1df78a73c76f71251b2b64a4a931bd35c3b14394`
  with --audit-only then full. Reconciled 5,828 of 6,093 fixtures.
  265 exclusions including 229 identity or timestamp problems. No
  raw changes, historical grade mutations or production writes.
- Independent DuckDB audit matched 17,484 verified stat pairs, zero
  invalid counts, late inputs, changed replay keys, prices or outcomes.
  Reproduced all Brier metrics and -2.09% per positive virtual price.
  `python -m pytest tests/v2/test_archive_integrity.py -q --tb=short`
  3 passed. `python -m pytest tests/v2 -q --tb=short` 708 passed in 24.24 s.
- Numerical source conflicts matter for integrity but repairing them
  did not explain historical losses. Read-only inspection of one 081
  Kambi receipt found Full Time 1001159858 and Total Goals 1001159926.
  Next test their joint pre-match information on supported target prices.

### 2026-12-21 - Conditional accuracy and inconsistent archived counts

Status: `VERIFIED` 088 replay. [Both models rejected](ev-model-experiments.md).
Historical source consistency `FAILED` for 73 of 6,093 fixtures.

- Added shot_accuracy, archive_integrity, run_shot_accuracy, tests
  and checklist updates. Extended strength_data to read all three
  periods and exposed the unchanged team_strength predictor.
  Protocol fa7cee7, input amendment de1277f before fitting.
- `python scripts/offline_v2/run_shot_accuracy.py` caught seven impossible
  count pairs. DuckDB cross-check of ALL vs 1ST + 2ND identified 73
  fixtures for quarantine. Fixed all-null under price column type on
  retry. Final replay produced 2,106 forecasts, 2,076 grades, +6.97
  units for shots on target and -15.59 for shots. Independent DuckDB
  audit reproduced Brier, ROI and CLV, zero grade, pairing, timing,
  duplicate or earliest-selection errors. `python -m pytest tests/v2/test_shot_accuracy.py -q --tb=short`
  passed 4. `python -m pytest tests/v2 -q --tb=short` passed 705 in 22.20 s.
- Compared both raw JSON copies of 12468444. Numeric fields differ
  despite identical displayed shot counts. Next audit numeric vs text
  and duplicate fixtures throughout the raw archive. No raw or frozen
  data changed. Independent verification of future edge still required.

### 2026-12-21 - Next price prediction and separate outcome calibration

Status: `VERIFIED` offline replay. [087](ev-model-experiments.md)
`REJECTED` for all three statistics. Forward profitability `UNPROVEN`.

- Added next_quote, run_next_quote, tests and both checklist entries.
  Protocol af334f5. `python scripts/offline_v2/run_next_quote.py` first
  exposed a pandas observed attribute collision. Fixed column access.
  Replay produced 26,265 forecasts, 25,877 grades, 14,660 paired prices.
  Independent DuckDB lead by event and exact line plus earliest EV,
  Brier, MSE and P&L audit found zero mismatches or time violations.
  `python -m pytest tests/v2/test_next_quote.py -q --tb=short` 4 passed,
  `python -m pytest tests/v2 -q --tb=short` 701 passed in 24.95 s.
- Small movement improvements were inconclusive. None of the 40
  selections had official closing evidence. 081/080 join coverage
  found simultaneous shots and shots on goal on 274 fixtures. Next
  test conditional accuracy using joint prices and historical attempts.

### 2026-12-21 - Pre-match team features from historical score states

Status: `VERIFIED` timeline reconstruction and offline test.
[086](ev-model-experiments.md) `REJECTED` on both targets.

- Added capture_score_states, run_score_states, score_states, tests
  and checklist updates. Registered a7f15e3. No production writes.
  `python -u scripts/offline_v2/capture_score_states.py` first exposed
  a missing start_time. Rejected 39 missing or premature timestamps.
  Rebuilt local projections for wrapped JSON, retaining the pinned V2
  capture. 4,569 record candidates, 1,754 unique valid matches.
- `python scripts/offline_v2/run_score_states.py --event-sha256 d4aaf7c74bfea002c497970afae8e39baab4766e2d84c34edae930abe6f52de3`
  with --coverage-only then full. 2,884 graded prices, -4.72 and
  -11.41 units on shots on goal and total shots. Independent DuckDB
  audit reproduced all Brier scores, ROI and CLV, zero grade, timing,
  duplicate or earliest-selection errors. `python -m pytest tests/v2 -q --tb=short`
  passed 697 in 28.17 s.
- Found 10,308 repeated offer keys across the three targets in 085.
  Next test whether price changes can be forecast on strictly later
  snapshots. Keep the official close and ROI gates unchanged.

### 2026-12-21 - Probability curves over alternate thresholds

Status: `VERIFIED` historical calculation. [085](ev-model-experiments.md)
`REJECTED` on all three targets. No changes to production policies.

- Protocol d1dfa64. Added ordinal, run_ordinal, capture_ladders, tests,
  shared price and receipt helpers, updated both checklists.
  `python scripts/offline_v2/capture_ladders.py` returned 35,335 snapshots.
  `python scripts/offline_v2/run_ordinal.py --ladder-sha256 426fd085a7c69e5118169e5a99e9e6d350a2fec30f3f6f42a55a775bf9477bf5`
  with --coverage-only and full replay. 33,942 eligible, 33,212 graded,
  19 corner picks at -21.79%, no positive shot prices. No candidate
  beat single-line calibration. Independent DuckDB audit matched all
  Briers, grades, selection keys, ROI and CLV, zero price inversions,
  duplicate keys, invalid timing or grade errors.
- `python -m pytest tests/v2 -q --tb=short` passed 693 in 24.94s.
  V1 primary full-time outcome comparison found 34 differing settlements
  on one out-of-domain fixture. V2 shots on target never exceeded total
  shots in 630 complete results. Next check availability of per-shot
  historical events and match state for a distinct, predeclared test.

### 2026-12-21 - Three-way prices versus team totals

Status: `VERIFIED` historical replay. [084](ev-model-experiments.md)
`REJECTED` on both stats, positive CLV coverage insufficient.

- Protocol eed2224. Added market_dominance, run_dominance, tests,
  shared receipt matching and daily calibration with 083. Updated
  both checklists. No production, artifact or policy writes.
- `python scripts/offline_v2/run_dominance.py --capture-sha256 8ce4de6d251d6c0466b6528c55eeb9f11f1f62efb93f5b3be71511ad551e2760`
  with --coverage-only then full. 203 corner picks at -11.07%,
  182 shots-on-goal picks at -9.69%. Only 16 and 15 official CLVs.
  Independent DuckDB audit matched all Brier, ROI and CLV results.
  Zero duplicate keys, timing, grading or first-selection errors.
- Reproduced 2,677 earlier 083 forecasts exactly in memory after
  refactoring. `python -m pytest tests/v2 -q --tb=short` passed 689
  in 23.03 s. Read-only market_snapshots audit at 081 timestamps
  returned 7,009 primary plus 27,608 alternate full-time prices on
  the same matches. Next assess whether coherent probability curves
  over all thresholds are feasible under exact receipt linkage,
  retaining per-match weighting and all existing approval criteria.

### 2026-12-21 - Player pricing and team shot models

Status: `VERIFIED` historical input alignment. [083](ev-model-experiments.md)
`REJECTED` on both stats. No production changes.

- Added capture_player_prices, run_player_signal, player_signal, tests
  and both checklist updates. Registered 925f947 before scoring.
  `python scripts/offline_v2/capture_player_prices.py` read 902 captures,
  7,009 linked snapshots. Five receipts with late changes excluded.
  `python scripts/offline_v2/run_player_signal.py --capture-sha256 8ce4de6d251d6c0466b6528c55eeb9f11f1f62efb93f5b3be71511ad551e2760 --coverage-only`
  initially excluded 133 alias differences. The existing alias builder
  with both fixture names resolved all 133 before evaluation.
- Same command without --coverage-only: 1,870 graded shots-on-goal
  prices and 774 total-shot prices. +13.95 virtual units on 241 picks
  and -20.13 on 98. Both worse than the price and no-player controls.
  DuckDB independently reproduced Brier, earliest selection keys, ROI
  and CLV. Zero duplicate scores, bad grades or timing violations.
  `python -m pytest tests/v2 -q --tb=short` passed 685 in 21.50s.
- Availability check of open full-time three-way offers confirmed
  897 most-corner and 595 most-shots-on-target receipts. Next test
  whether these independently imply team dominance beyond the totals.
  No post-hoc tuning of the player model.

### 2026-12-21 - First and second half corner timing model

Status: `VERIFIED` historical evaluation. [082](ev-model-experiments.md)
`REJECTED`. Long-term edge `UNPROVEN`.

- Added half_corners and run_half_corners, shared balance and capture
  helpers, tests and both checklist updates. Predeclared in a096d6a.
  No production writes. Earlier 080 archive default retained 18,279 rows.
- `python scripts/offline_v2/run_half_corners.py --reuse-sha256 f52fc12426fbc5d7a317c011e7b57f0ecabac5693710671efee89f2a2fe2abbb`
  used 6,050 archive games and 628 complete newer results. Excluded 43
  archival inconsistencies after filtering plus two newer results.
  3,426 graded prices on 242 matches. Brier 0.246298 vs market 0.246291.
  No positive prices. Independent DuckDB reconstruction matched all four
  Briers, zero unmatched halves, grade errors, duplicate keys or late inputs.
- Fixed two synthetic test assumptions about string-ID sort and learning
  after grade release. Four focused tests passed. `python -m pytest tests/v2 -q --tb=short`
  passed 681 in 21.01s. A read-only MongoDB sample of every 15th sorted
  match in 081 had 66/66 timestamp matches with a linked player price
  for shots on target and 37/66 for shots. Next verify exact hash and
  team alignment before a new shot hypothesis.

### 2026-12-21 - Three separate Unibet price coherence tests

Status: `VERIFIED` historical replay. [081](ev-model-experiments.md)
`REJECTED` for all targets. Long-term profit `UNPROVEN`.

- Added price_coherence, run_price_coherence, optional offer metadata in
  strength_data, test_price_coherence and updated both checklists.
  Protocol d5a9f3e preceded replay. No production or database writes.
- `python scripts/offline_v2/run_price_coherence.py --reuse-sha256 d0188ab6fb435e930e9a2d02347c22456420f0c07fefddc67b30b0fe20b19d0c`
  on 9,752 audited scores, zero invalid. 6,825 graded prices. Zero
  total-shot selections, three shots-on-goal wins with negative mean
  CLV, 61/140 corner wins at -10.85% ROI. No price benchmark beaten.
  Independent DuckDB reconstruction matched all Brier and profit
  figures, zero duplicate keys, late inputs, grade errors, missed
  earlier positive decisions or invalid CLV comparisons.
- `python -m pytest tests/v2 -q --tb=short` passed 677 in 20.91 s.
  Read-only half-period counts across 347 fixture IDs: 22,300 corner
  snapshots and zero team or total shot prices. Inspecting the two
  20:00 UTC fixtures confirmed four quote times each including T-35
  and T-10. Hosted close watch 50885430122 succeeded. Next test
  timestamp alignment for unused shot markets and historical first-
  and second-half corner splits. No retrospective parameter search.

### 2026-12-21 - Multi-season attack and defence versus market prices

Status: `VERIFIED` offline replay, `REJECTED` experiment 080.
Prospective profitability `UNPROVEN`.

- Registered [080](ev-model-experiments.md) in ce7992b before evaluation.
  Added ev_model/team_strength.py, offline_v2/strength_data.py,
  offline_v2/run_team_strength.py and test_team_strength.py. Updated
  readiness and the [Swedish checklist](modell-checklista.md).
- Read-only read_live with a 2026-12-21 15:50 UTC cutoff audited
  9,716 frozen V6 scores, zero invalid. Verified home, away and total
  against authoritative full-time archive counts, 69,959 aligned
  lines, zero disagreements. No writes to V2 or forward scores.
- `python scripts/offline_v2/run_team_strength.py --reuse-sha256 6f596e307455f099ad1c51914f7cb064ee2a0f1e010a6eebb030249f8769888a`
  used 6,093 archive matches. After adding stricter duplicate checks
  and paired diagnostics, the replay parquet hash was identical.
  5,008 graded prices over 261 matches. Brier 0.248283 vs V6 0.256171
  but price-only difference interval crossed zero. 1,799 positive
  prices at -1.99% virtual ROI. No new selection policy.
- `python -m pytest tests/v2 -q --tb=short` passed 673 in 22.08s.
  Future grade mutation and same-day cutoff tests passed. Next audit
  pre-kickoff availability of independent signals before another model
  test. No subgroup search on these outcomes.

### 2026-12-21 - Model checklist and historical coverage

Status: `VERIFIED` public reporting and archive counts. Profitability
`UNPROVEN`. Added the [Swedish checklist](modell-checklista.md) and
updated app readiness.

- Vercel 2b0d609 READY. Playwright opened and collapsed the checks on
  /modell?date=2026-12-21 at 390 and 1400 px. Both dashboard and
  formula-performance returned 200 at each width, no horizontal overflow.
  079 showed three positive prices, one market, one match, two official
  earlier closes, only data integrity passed (1/5). The unrelated
  external chatbot script returned 404 at both widths.
- [Read-only DuckDB audit](ev-model-experiments.md) found 6,172 IDs
  with team statistics but 1,038 with aligned primary prematch prices
  and outcomes. Only 23 had any CLV linkage. No historical reruns.
  Next check point-in-time availability for multi-season team features
  before a new comparison with V6. Verify 079 total-shot refit when
  corresponding graded inputs become available.

### 2026-12-21 - Distinguish repeated prices from market exposures

Status: `VERIFIED` report computation, API contract and UI tests.
Deployment checked above, profitability `UNPROVEN`.

- Added distinct positive-EV market count to adaptive_evaluation, surfaced
  the registered gates, adjusted p-value and lower confidence bound in
  read_api and the model page. Counts group by match, stat, period, team
  scope, side and line. No change to the models, selection or stake rules.
- The new API and evaluator tests first failed on three missing fields.
  `python -m pytest tests/v2 -q --tb=short` passed 668 in 17.96 s.
  Frontend `npm test -- --run` passed 81, build and lint succeeded.
  Direct evaluation on V2 agreed with every prior 078 and 079 report
  field except the new timestamp. `python scripts/forward_v2/refresh_formula_results.py --max-seconds 45`
  completed one scope, 8,272 unchanged, zero conflicts, 432 pending
  individual statistics and zero queued scopes. 079 has three graded
  positive prices on one market, one match, six pending forecasts,
  two earlier CLV values. Only the integrity condition passed.
  Next verify the public disclosure and actual performance after new finals.

### 2026-12-21 - Public status latency and new total-shot history

Status: `VERIFIED` status read and live total-shot features. 079 training
on the new stat `UNPROVEN` until grades exist.

- b694961 READY. Uncached GET /api/v1/formula-performance?limit=100&offset=0&mode=all_scores&status=settled
  returned 200, 19,255 bytes, 1,916,353 observations in 6.9 s versus
  24.3 s previously. Native 50805010204 rebuilt 292 profiles from
  1,165 results and 305,433 stats. Repeated audit_forward_day for Dec 20,
  112,818 grades and 84 verified CLVs, zero errors and Adelaide still
  unpriced. No previous selections rewritten.
- `gh run watch 50830405696 --interval 45 --compact --exit-status`
  passed. The two 20:00 UTC fixtures received 180 new quote rows
  and 240 scores. Independently reconstructed [total-shot role histories](ev-model-experiments.md)
  from observed V2 statistics and availability times. All 30 new
  total-shot scores agreed. Verified six new 079 shots-on-goal
  predictions independently. Next observe repeat prices, official
  close and 23:00 UTC or later first eligible enrichment.

### 2026-12-21 - Archive grading and broad model view

Status: `VERIFIED` four recovered finals, exact grades and local
comparison. Live latency after optimization `UNPROVEN`.

- `gh workflow run ev-shadow-settlement.yml --ref main -f dry_run=false`
  and `gh run watch 50801471657 --interval 45 --compact --exit-status`
  passed in 12m36s. All 11,702 pending rows graded, 360 exclusions
  retained, no conflicts. V2 read-only verification of all four observed
  match keys confirmed fingerprints, grades and virtual PnL. Recovery
  now selects zero. [Backend details](v2-backend-verification-status.md)
  and [latest held-out evaluation](ev-model-experiments.md).
- Public settled all_scores took 24.3 s (200, cache miss) on 1,916,353
  observations. Changed formula_journal/performance.py to read status
  counts from existing match summaries where sufficient. Test initially
  failed on decoding unnecessary detail. `python -m pytest tests/v2 -q --tb=short`
  passed 668 in 17.27 s. Matched summary, groups and facets against
  unoptimized row filters for settled/open/excluded in both modes.
  Final all-score replay took 5.37/2.13/1.99 s versus 18.41/7.19/7.52 s.
  Next test uncached production and new total-shot quotes.

### 2026-12-21 - 079 settlement and recovery beyond the recent window

Status: `VERIFIED` first prospective 079 grade and refit. Edge
`UNPROVEN`. Older enrichment `PARTIAL`.

- `gh run watch 50797837291 --interval 75 --compact --exit-status`
  passed in 13m36s. Direct comparison of observation fingerprints,
  actuals, direction, prices, PnL and CLV verified all 3,481 grades
  for 16541569 including 2,463 official CLVs. Four operational rows
  independently verified, zero errors. Chrome production at 390x844
  showed all three away entries graded against six shots and retained
  both earlier CLVs. [First paired result](ev-model-experiments.md)
  is one match, worse Brier than each control.
- The [archive](v2-backend-verification-status.md) reached zero queued
  scopes but the 14-day recovery window missed four priced matches.
  Extended ingest_match_enrichment and added fixture contradiction
  checks in enrichment/live. Tests first reproduced omitted recovery
  and mismatched event acceptance. `python -m pytest tests/v2 -q --tb=short`
  passed 667 in 27.56s. Read-only load_unresolved_journal_targets with
  cutoff 12:30 UTC minus three hours matched exactly those four.
  Next confirm actual source availability, frozen scores and settlement
  in the hosted job. No imputed stats. Total-shot learner still untested.

### 2026-12-21 - Daily recovery and four live odds windows

Status: `VERIFIED` hosted profile build, read deployment and capture
through official close for 16541569. 079 postmatch outcome `UNPROVEN`.

- `gh workflow run v2-schedule-guard.yml --ref main -f apply=true`
  (50752855706), watched 50752892985 and 50752897513. Both succeeded.
  `powershell.exe -NoProfile -File scripts/forward_v2/install_schedule_guard.ps1`
  installed the same file hash. Task run 07:39:25 UTC exited 0 with
  no duplicate dispatch. Direct profile identity check on all 2,322
  contexts had no mismatches. [Deployment](v2-backend-verification-status.md)
  d258166 READY, public team history now excludes missing results.
- `gh run watch 50727498524 --interval 45 --compact --exit-status`
  and the same for 50754752545 succeeded. 119 prices, 300 fixed scores,
  45 adaptive and 3,136 JS observations. All 28 closes captured 598.957 s
  before kickoff. Checked [nine 079 prices and six CLVs](ev-model-experiments.md)
  against V2 documents and confirmed the away line in public mobile Chrome.
  Next test the first settlement after 11:00 UTC and the fit that follows.

### 2026-12-21 - Timely profiles and daily recovery

Status: `VERIFIED` local reads and 079 repeat scoring. Hosted daily
fallback and closing for 16541569 still `UNPROVEN`.

- Hosted watch 50727498524 started 04:21 UTC. At 07:25:01 the third
  capture added 28 prices and 75 scores with zero invalid. Rechecked
  all six [079 predictions](ev-model-experiments.md) against independent
  probabilities, control and EV, pre-match times and fingerprints.
- Corrected read_api profile selection, shared the matchup date rule,
  changed daily teamprofiles to include yesterday and require both
  final scores. Added daily DB-only recovery to guard_schedules and the
  workflow inputs. [Root cause and counts](v2-backend-verification-status.md).
  Local dashboard reads on Dec 21/26 returned 3/8 matches and 40 rankings
  each in 0.70/0.97 s. Local match reads took 2.01/2.87 s on 16541569
  and 16285128. These profiles are separate from immutable ML scores.
- Initially two read tests, two profile tests and one schedule test
  failed. After changes, `python -m pytest tests/v2 -q --tb=short`
  passed 665 in 19.80 s. `python -m compileall -q src/ullebets_v2 scripts/forward_v2`
  passed. Rendered update-teamstats through Git Bash with a recording
  Python stub, write/dry times standard/profiles-only correctly selected
  three or one commands in all four cases. `python -I scripts/forward_v2/guard_schedules.py --hosted`
  identified both daily jobs as overdue at 07:36 UTC without dispatch.
  Next check actual hosted runs, installed guard, public reads and close.

### 2026-12-21 - Public forecast view

Status: `VERIFIED` 6092d9c READY in Vercel and two public match pages.
End-to-end 079 closing/settlement remains `UNPROVEN`.

- Python Playwright, Chrome, production /matcher/match-16285128 at
  1400x920 and /matcher/match-16541569 at 390x844. Opened Lag & odds,
  selected V6 then 079 on the respective pages and switched to 1ST.
  Both APIs 200 (6.8s / 2.4s), zero horizontal overflow, no app overlay
  or JS exception, external site chat 404. V6 repeated the three
  recorded prices and 079 kept the chosen model through an empty period.
  [Read contract and prices](v2-backend-verification-status.md).
  Next inspect the autonomous 08:00 UTC fixture at T-30/T-10, followed
  by actuals after the three-hour minimum match age.

### 2026-12-21 - First 079 quotes and per-match forecast history

Status: `VERIFIED` new prospective 079 scores and local read/UI path.
Postmatch 079 evidence and market edge `UNPROVEN`.

- `gh run view 50714859812 --log` and read-only V2 snapshot, score and
  observation checks on 16541569 showed 32 then 31 prices and 75 scores
  per window with zero invalid. The second window added 12 corner and
  three [shot forecasts](ev-model-experiments.md). Recomputed all three
  from the frozen fit, including price controls, EV and fingerprint checks.
- Added match history to read_api/service.py, frontend match details,
  checkpoint times and tests. The match API returned 165 points for
  16541569 and 396 graded points for 16285128 including 253 earlier
  official comparisons. `python -m pytest tests/v2 -q --tb=short` passed
  662. After timestamp ordering adjustment, reran
  `python -m pytest tests/v2/test_read_api.py tests/v2/test_read_api_contracts.py tests/v2/test_read_api_step2.py -q --tb=short`
  with 41 passing. Frontend `npm test -- --run` passed 81, build and lint
  passed. Local Chrome at 1400x920 and 390x844 verified model/period
  selection, three V6 prices and one pending 079 price. Changing period
  initially switched models silently, now displays an explicit gap.
  No overflow or app overlay. External site chat script returned 404.
  Next check Vercel, repeat 079 prices and follow actual settlement.

### 2026-12-21 - Hosted day audit and completed shadow report

Status: `VERIFIED` hosted reconciliation and paired comparison on new
matches. Full-day coverage `PARTIAL`, positive edge `UNPROVEN`.

- `gh run watch 50696141831 --interval 90 --compact --exit-status`
  passed in 20m10s. 12 scopes, 67,368 inserted and 14,044 updated,
  zero conflicts, 1,163 remaining archival scopes including empty fixtures.
  At 00:02 UTC the stored [paired and policy reports](ev-model-experiments.md)
  showed 810 graded 078 observations and zero eligible policies out of 20.
- Vercel 25fc8d8 READY. `gh workflow run v2-healthcheck.yml --ref main -f check_connectivity=false`
  followed by `gh run watch 50696960231 --interval 45 --compact --exit-status`
  passed after roughly 40 minutes in queue and 90 seconds of execution.
  `gh run view 50696960231 --log` confirmed the warning covered only
  16541576, zero discrepancies, 51 model windows, 6,120 scores, 112,818
  formula grades, 123 graded selections and 84 verified earlier CLVs.
  No additional provider probe. [Deployment details](v2-backend-verification-status.md).
  Next inspect the first quote captured after the 079 fit and the next
  scheduled daily report. The first possible regular window for Macarthur
  opens at 02:00 UTC for 08:00 kickoff.

### 2026-12-21 - Dec 20 lifecycle and repeatable daily reconciliation

Status: `VERIFIED` all 17 available three-checkpoint lifecycles and
local daily audit. `PARTIAL` full-day coverage. `UNPROVEN` market edge.

- `gh run watch 50686844658 --compact --exit-status --interval 75`
  and watches of 50688963979 and 50686840147 succeeded. Verified /modell
  on Chrome desktop and mobile, Resultat filter and 079 training status.
  At 23:45 UTC the final public dashboard showed 18/18 finished. Hosted
  50696141831 graded the final 26 bets, both remaining 7,022-row journals
  and [refitted 079](ev-model-experiments.md). Full job still running.
  See [backend](v2-backend-verification-status.md) for all time ranges.
- Added verification/forward_day.py to the existing daily healthcheck.
  Coverage gaps warn, source-empty dates remain unproven, inconsistent
  calculations fail. `python scripts/forward_v2/healthcheck_v2.py --forward-date 2026-12-20`
  and `python scripts/forward_v2/healthcheck_v2.py --check-fixture-db`
  reported the one unavailable match (16541576), 4,229 prices, 6,120
  scores, 51 fully scored windows, 123/123 graded and 84/84 earlier
  selections with official CLV. Zero errors. The final automatic-date
  run also confirmed all 112,818 formula grades.
- `python -m pytest tests/v2/test_forward_day.py tests/v2/test_automation_contract.py -q --tb=short`
  passed 37. After adding journal and per-side checks, compileall and
  `python -m pytest tests/v2 -q --tb=short` passed 661 in 19.50 s.
  Next verify the hosted healthcheck, policy report and true future quotes.

### 2026-12-20 - Shot history, first fit and live settlement

Status: `VERIFIED` first 079 fit and 120-score replay, `PARTIAL` automatic
learning coverage, `UNPROVEN` prospective advantage.

- GET /api/v1/dashboard?date=2026-12-20 confirmed both additional finals
  on 2a59404. A V2 read-only outcome and timing audit verified 97 graded
  and 26 pending virtual selections. See [backend](v2-backend-verification-status.md).
- `python -m pytest tests/v2/test_ev_v2_forward_adapter.py -q --tb=short`
  initially failed on the canonical totalShots test with KeyError home.
  Corrected V2 history mapping, retained exact original replay features
  and validated all 120 Chelsea T-1D scores with five real artifacts.
- Implemented the [079 protocol](ev-model-experiments.md) in ev_model,
  hosted training, journal, settlement, comparison API and /modell.
  First paired tests failed on an absolute slope difference below 1e-10
  around zero. Used 1e-9 absolute tolerance for that numerical test.
  `python scripts/forward_v2/train_adaptive_ev.py --shots --dry-run`
  checked 2,374 rows. After Schalke, repeated the dry run and ran with
  writes by omitting --dry-run. Both had 1,062 eligible rows, 143 matches,
  zero integrity failures. Read back the fit and verified its full digest.
  All 12 existing future-event shot quotes preceded the fit and produced
  zero new forecasts. Totals need new data before they can qualify.
- `python -m compileall -q src/ullebets_v2 scripts/forward_v2` and
  `python -m pytest tests/v2 -q --tb=short` passed (650 in 28.47 s).
  Frontend `npm test -- --run` passed 80 in 23 files. `npm run build`
  and `npm run lint` passed. Next verify public 079, hosted refit,
  remaining two finals and genuinely future forecasts.

### 2026-12-20 - Register a one-sided shot calibration test

Status: `UNPROVEN`. Queried 16285128 T-2H V6 scores and corresponding
market_snapshots by snapshot_key. All six full-time over-only shot
markets had no under price. The inverse odds included any margin.
Locked [079](ev-model-experiments.md) with an independent calibrated
price control before fitting. Next verify exclusion, timing, training,
replay and untouched future predictions. No model or policy edits yet.

### 2026-12-20 - Evening settlement, status precedence and guard recovery

Status: `VERIFIED` 17 complete price sequences, 14 settled fixtures and
hosted policy report. Public status correction `PARTIAL`, edge `UNPROVEN`.

- `gh run watch 50656472022 --exit-status --interval 55 --compact`
  succeeded. Five consecutive formula refreshes with no conflicts.
  Dec 20 V2 checks at 22:04 UTC found 4,229 quotes, 6,120 scores,
  89 graded, 34 pending, 84 official CLVs, zero discrepancies. See
  [backend](v2-backend-verification-status.md) for missing source stats,
  public 16.6 s filter, UI checks and tomorrow's fixtures.
  [Model report](ev-model-experiments.md) verified strict comparisons,
  0/20 eligible and 648 paired predictions from 14 matches for 078.
- The previous Windows fallback omitted the hosted guard from inactivity
  recovery. Regression failed first, then 28 guard/contract tests passed.
  `python -I scripts/forward_v2/guard_schedules.py` found 10 active jobs.
  `powershell.exe -NoProfile -File scripts/forward_v2/install_schedule_guard.ps1`
  updated the task, verified file equality and a successful 17:41:25 UTC
  launch. Later checks at 21:41 and 22:01 show the expected dispatch
  followed by a no-op. No manually disabled jobs were re-enabled.
- `GET /api/v1/dashboard` showed five incorrect states. Adjusted read API
  and capped postmatch recovery. `python -m pytest tests/v2/test_postmatch_recovery.py tests/v2/test_read_api_contracts.py -q --tb=short`
  reproduced three failures then passed all 23. `python -m pytest tests/v2 -q --tb=short`
  passed 633 in 49.17 s. V2 read-only preview correctly showed all 14
  scores as finished. Next verify public filters and remaining finals.

### 2026-12-20 - Automatic handoff, settlement audit and broad filters

Status: `VERIFIED` hosted handoff and seven Dec 20 settlements, `PARTIAL`
cadence and public filter latency. [Backend evidence](v2-backend-verification-status.md).

- Playwright /modell at 1400x920 and 390x844 verified policy display on
  114bbb4. `gh workflow run v2-schedule-guard.yml --ref main -f apply=false`
  (50655843072) found two overdue jobs without dispatch. `gh run watch 50622683449`
  succeeded, 11/11 downstream runs. Hosted 50656444129 then dispatched
  all three overdue jobs, leaving the recent import alone. Native rolling
  import succeeded. Windows dispatched nothing during this handoff.
- V2 read-only Dec 20 checks of forward_results against canonical stats
  and closing prices verified 44 outcomes, 62 official comparisons and
  zero errors after contract rounding. Separately checked all 7,068
  observations and results on 16285128, their immutable fingerprints,
  timing, outcomes, ROI, Brier and CLV in both modes. Zero differences.
  The legacy date inventory cannot repair the 40-day fixture gap.
- The widest public filter was only 1 s below timeout. Changed formula
  performance aggregation to compute losses once and merge match sets.
  Fixed-input comparison of settled, positive corners and frozen ML wins
  had identical output for 22, 19 and 5 groups. Settled time fell from
  30.361 to 7.707 s locally. Added a shared-fixture regression test.
  `python -m compileall -q src/ullebets_v2 scripts/forward_v2` passed.
  `python -m pytest tests/v2 -q --tb=short` passed 631 in 19.36 s.
  Next test the public settled filter and hosted strict policy report.

### 2026-12-20 - Hosted recovery for late schedule events

Status: `PARTIAL`. Vercel 114bbb4 READY. The 17:17 UTC Windows fallback
dispatch 50655615392 completed fixture import. Since reactivation, only
the daily healthcheck had a native schedule event. Added a GitHub-side
guard for overdue core jobs after successful main health checks and
closing watches, with an independent 20-minute schedule. It runs only
trusted main code, has no database credentials and skips disabled jobs.

- `python -m pytest tests/v2/test_schedule_guard.py tests/v2/test_automation_contract.py -q --tb=short`
  passed 28. `python -I scripts/forward_v2/guard_schedules.py --hosted`
  at 17:18 UTC correctly identified the overdue regular and settlement
  jobs while skipping the in-progress watcher and recent import.
  Next check actual hosted handoff, launch count and lease ownership.
  An event-dependent safeguard does not guarantee precise cron delivery.

### 2026-12-20 - Distinguish strategy results and enforce causal CLV

Status: `VERIFIED` default production /modell and regression correction.
Strict hosted policy comparison `UNPROVEN` until the next report.

- Playwright on 16f3fca at 1400x920 and 390x844 verified HTTP 200 on
  model, dashboard and performance. Desktop filter on corners returned
  226,193. The chat widget 404 is independent of these APIs.
- The 16:16 UTC audit disqualified all 20 strategies. V3 primary ROI
  -15.13%, V6 challenger -13.63%. See [experiments](ev-model-experiments.md)
  and [exposure audit](v2-backend-verification-status.md). Added both
  prespecified strategies to /modell separately from all-formula totals.
- Three tests initially accepted self or stale closing prices.
  Corrected the score-policy CLV comparator. Afterward
  `python -m pytest tests/v2/test_ev_score_evaluation.py -q --tb=short`
  passed 12. `python -m pytest tests/v2 -q --tb=short` 629 passed.
  In frontend, `npm test -- --run` 80 passed in 23 files and the build
  passed. Next check the new report, public policy panel and watch handoff.

### 2026-12-20 - First complete lifecycle and scalable formula comparison

Status: `VERIFIED` one real price-to-settlement-to-refit chain, `PARTIAL`
automation and comparison page, `UNPROVEN` profitability.

- `python -u scripts/forward_v2/refresh_formula_results.py --max-seconds 840`
  completed 40 scopes. 117,745 inserts, 108,011 settled, 9,384 pending,
  350 excluded, zero conflicts. 1,251 scopes left. Hosted 50646989438
  later reached 1,217. The 17:03 UTC read confirmed today's 53 official
  earlier comparisons, nine losses for 16285128, 7,068 graded observations
  and a new fit. [Backend evidence](v2-backend-verification-status.md)
  and [078 comparison](ev-model-experiments.md). No native GitHub schedule
  start observed for the four core workflows despite the cron change.
- Production comparison GET timed out at 31.7 s. Added match projections,
  archive rebuild, indexed per-match refresh, comparison API and a separate
  forward calibration panel. Two database-wide inventories timed out
  (code 50). Streaming only the required fields in unsorted batches worked.
  `python -u scripts/forward_v2/rebuild_formula_performance.py --apply`
  checked 792,562 rows across 181 matches. After more hosted settlements
  the same command with `--force` verified 1,073,763 rows across 224 matches.
  Comparing summaries, all facets and every displayed metric against
  full detail iteration gave zero differences, both all scores (22 groups)
  and 298,934 valid positive EV observations (19 groups). Summaries took
  0.62 and 0.25 s respectively. Filtered requests still read compact rows.
- `python -m pytest tests/v2 -q --tb=short` 625 passed in 31.84 s.
  Frontend `npm test -- --run` 80 passed in 23 files. Build and lint passed.
  Playwright on localhost /modell at 1400x920 and 390x844 verified
  the training and prospective counts, no page overflow or error overlays.
  Filtering on corners returned 226,193 observations. Fixed singular labels
  and tightened the mobile layout. Next verify public /modell, the next
  incremental settlement and the handoff of the 320-minute watch lease.

### 2026-12-20 - Public EV history and concurrent result recovery

Status: `VERIFIED` public EV history and local queue regression.
Native scheduling and archive catch-up remain `PARTIAL`.

- Vercel bed6321 production. Chrome Playwright on
  `/auto?date=2026-12-20&league=serie-a` passed hover and tap, Escape and
  close at 1400x920 and 390x844. API 200 twice, +1.3%, +3.1%, +3.0%,
  CLV 0%. Unrelated chat widget 404 on both sizes.
- `gh run view 50602761195` confirmed cancellation. Reconciled only
  the matching running archive import in V2 job_runs as interrupted
  at 08:43:24 UTC. One updated, no fixture or prediction changes.
- `python -m pytest tests/v2/test_formula_journal_results.py -k settlement_queue -q --tb=short`
  failed before repair, omitting both concurrent updates. Fixed queue
  timing and priorities. The file passed 11 tests. Staggered eight
  schedules and updated automation contract checks. After edits
  `python -m pytest tests/v2 -q --tb=short` passed 623 in 22.47 s.
  The queue had 1,291 fixtures, including scopes with no observations.
  Next check bounded recovery, actual trigger provenance and Rayo prices.
  [Details](v2-backend-verification-status.md).

### 2026-12-20 - Same-market EV timeline and hosted recovery

Status: `VERIFIED` locally for stored EV on the existing odds timeline.
Hosted workflow recovery on bdd7022 succeeded. Full settlement remains
`UNPROVEN` for newly captured prices.

- Updated the read API, OddsMovement component, types, timeline CSS and
  contract tests. Only unique in-domain observations on identical markets,
  models, sides, times and prices can supply the historical percentage.
  The local default page returned HTTP 200 in 2.61 s, with EV on 61/70
  points. The nine missing values concerned November matches. No imputation.
- `python -m pytest tests/v2 -q --tb=short` 622 passed. Under frontend,
  `npm test -- --run` 79 passed in 23 files. `npm run build` and
  `npm run lint` exited 0. `npm run dev` and Python Playwright 1.50.0
  with installed Chrome at 1400x920 and 390x844 verified
  `/auto?date=2026-12-20&league=serie-a`, hover/tap and Escape/close.
  Fiorentina vs Bologna under 9.5 corners displayed +1.3%, +3.1%, +3.0%
  in order. No horizontal overflow or framework overlay. The independent
  Coastworks chat script returned 404. Browser plugin not available.
- Hosted scheduler 50623002084 completed with no unprocessed scopes.
  Rolling import 50623005900 reused six dates, refreshed two, returned
  56 canonical documents. Next verify Vercel and the next T-30/T-10 pair.

### 2026-12-20 - Concurrent journal writers and repeated source requests

Status: `PARTIAL`. Main f3f38c7 replaced the closing runner between capture
windows. Run 50622683449 acquired the lease before the 12:25 UTC Rayo target.
Live fixture select and the engine's publishing contract are tested.

- Overlap with local recovery caused GitHub run 50621948345 to fail in
  Getafe's JS journal. Local recovery completed 3/3 with no failures. The
  stored row is intact, all scopes complete. Added a per-match publication
  lease in the formula journal. No relaxation of immutable conflict checks.
- Two simultaneous `python scripts/forward_v2/materialize_formula_journal.py --match-key sofascore:16462562`
  processes both reused all 2,346 rows with zero errors and conflicts.
  `python scripts/forward_v2/refresh_formula_results.py --match-key sofascore:16285128`
  returned 7,068 pending, 4,621 official comparisons and zero conflicts.
- Added quota handling, reuse of successful day imports and avoidance of
  repeated final matchup fetches. At 12:05 UTC, real job history required
  two out of eight rolling days. `python -m pytest tests/v2 -q --tb=short`
  passed 621 tests. Next verify the hosted scheduler, reduced live window
  and closing capture with the repaired aliases.

### 2026-12-20 - First three live quote windows and quota diagnosis

Status: `PARTIAL`. Main 5fd4734 shipped after hosted scheduler dry-run
50602567444. GitHub and the external Windows guard now run the jobs. The
Fiorentina fixture has 269 valid price rows at three real instants, 360 ML
scores and six earlier selections with official CLV. Settlement is unproven
until the match ends. See [backend evidence](v2-backend-verification-status.md).

- Repaired three verified bookmaker aliases, the forward day filter,
  immutable raw receipts and identical-stat availability, and priority of
  today's new results over archival work. Added a paired shadow evaluation
  to the formula refresh. The latest `python -m pytest tests/v2 -q --tb=short`
  passed 618 tests. `git diff --check` passed.
- Kambi list views across five leagues matched 32/33 fixtures within eight
  days after repair. Sydney FC vs Macarthur on Dec 28 had no listed price.
  The first date-specific Rayo attempt returned zero targets because the
  feed dated the fixture Dec 21. A rolling La Liga capture returned 269
  offers, 263 unique inserts across three matches and no invalid times.
- Several providers returned 429 and public endpoints returned 403. Stopped
  the large optional historical fetch to prioritize live coverage. The gap
  must not be reconstructed as forward predictions. Next verify Rayo in the
  revised watcher, complete Fiorentina settlement and test quota controls.

### 2026-12-20 - Restore automatic prices, scoring, closing and settlement

Status: `PARTIAL`. Restored the production schedule, jobs and bounded
recovery. Future T-30/T-10, final results and a market edge remain unproven.

- `gh workflow list --all` exposed inactive jobs and a manually disabled
  watcher. Enabled the eight relevant workflows listed in the
  [backend evidence](v2-backend-verification-status.md). The rolling import
  and scheduler on main completed 34 upcoming fixtures, 663 snapshots on
  nine matches, 990 ML scores, 16,720 JS observations and 17 policy rows.
- Changed checkpoint and closing persistence, clock, worker scheduling,
  scoped downstream refresh, enrichment, as-of scoring, journal recovery,
  GitHub runners and the external schedule guard. No policy registry edits.
- `python -m pytest tests/v2 -q --tb=short` initially 606 passed, one failed
  (missing new collection index plan). After repair and new tests, 613 passed.
  `python -m compileall -q src/ullebets_v2 scripts/forward_v2` passed.
- Late statistics had changed a frozen V6 replay. Replaying 16285128 after
  fixing availability reused 120 scores and 2,248 journal rows without
  conflict. Per-match recovery replaced a timing-out archive scan. First
  600-second batch completed 41 scopes, 110,305 settled, 31,461 pending,
  1,938 excluded and 1,371 scopes remaining. Six historical open selections
  on 16416341 are postponed.
- [Experiment 078](ev-model-experiments.md) fitted at zero V6 weight. No
  evidence of forward superiority. Next verify hosted recovery, new quotes
  on the same fixtures, earlier predictions versus official lines, and
  post-match settlement once final data exists.

### 2026-09-06 - Indexed checkpoint writes and resumable downstream processing

Status: `PARTIAL`: root causes and local recovery tests verified; hosted execution
of this revision remains unproven until recorded below.

- Failed run `34047614099`: Cosmos code 50 in formula observation bulk_write
  (500-row batch). Cancelled `34038484989`: capture persistence started
  14:13:58.555 UTC and finished 15:08:51.335 UTC, leaving under five minutes
  of the 60-minute job for models. `34029202263` also reached runner timeout.
- Live list_indexes proves market_snapshots has the unique
  (match_key, offer_key, snapshot_label) index but no snapshot_key index.
  Previous checkpoint writes used snapshot_key and one request per row.
  Legacy run-unibet-forward-backtests.old.js writes all match lines with one
  indexed _id update. This explains the architectural regression; network
  collection was already finished before the 55-minute persistence interval.
- Checkpoint persistence now uses the existing compound unique index. Odds
  and checkpoint writes use serial batches of 50. Selective bounded retries
  apply only to idempotent writes. Acknowledged insert counts are lower bounds
  after uncertain partial writes and do not gate downstream work.
- Formula observations use batches of 50 with read-back fingerprint validation
  before retrying only transient failures. Frozen evidence is not regenerated
  inside a retry and conflicts/permissions/exhausted retries remain errors.
- Scheduler capture and downstream consumers have separate jobs. Recovery
  derives work from persisted future snapshots and records a deterministic
  completion marker in job_runs only after consumers succeed. No new insert is
  required to resume. Deadlines, oracle errors and missing fixtures fail closed.
  First adoption rechecks existing snapshots because old runs lack markers.
- Added production index snapshot_match_start_time for bounded upcoming-work
  queries; create_index completed in 38.012 seconds and list_indexes verified
  it. Added the index to the permanent index plan.
- Tests: `PYTHONPATH=src python -m pytest tests/v2 -q`: 594 passed in 61.68s.
  Coverage includes partial timeout commit, retry exhaustion, permission
  rejection, indexed batch replay, interrupted consumer recovery, new snapshot
  reopening work and oracle errors not publishing completion.
- `python scripts/forward_v2/resume_checkpoint_processing.py --dry-run`:
  13 upcoming matches / 3462 snapshots; 9.55 seconds including startup/network.
  This is a pending processing scope, not proof all observations are missing.
- Capture now reports capture_seconds, odds_write_seconds and
  checkpoint_write_seconds separately. Remaining gate: hosted real nonempty
  capture and journal writes, then a replay with no pending work. Expired
  missing forward evidence cannot be reconstructed after kickoff.

Follow-up verification in the same session:

- Hosted `34049866680` capture completed in five seconds, with zero due targets:
  capture_seconds=0.969, odds_write_seconds=0.0,
  checkpoint_write_seconds=0.270. This is not nonempty write proof.
- The hosted journal still accumulated writes slowly (5450 then 7000 rows for
  the first match) with bulk upserts. Replace those with insert_many batches
  after identity checks; duplicate races require fingerprint-checked readback.
  The first hosted control run is deliberately interrupted to resume the
  already saved immutable rows with this implementation.
- Scoped model loader now queries only histories involving target teams,
  through the existing match_key-leading statistics index in batches of 100.
  Same production match `sofascore:15235450`: original loader 326 snapshots,
  951 fixtures, 8952 statistics in 18.204s; scoped loader 326/951/384 in 2.589s.
  pandas.assert_frame_equal and exact audit equality passed for all 15 model
  rows. Formula/model parameters and as-of rules are unchanged.
- `pytest` journal observation/materializer and forward adapter tests: 20 passed
  in 10.50s, including agreeing/conflicting duplicate insert races. Earlier
  adapter/registry runner check: 5 passed. Final hosted recovery remains pending.

### 2026-09-04 - Idempotent matchup-cron och begränsad Cosmos-refresh

Status: `VERIFIED` lokalt mot produktionsdatabasen och i två skarpa hosted
workflow-körningar på fixrevisionen. Nästa naturligt schemalagda 45-dagarskörning
är ännu `UNPROVEN` som separat tidsfönster.

Objective:
Diagnostisera de återkommande felen i `V2 Match-Aware Odds Scheduler` och
`V2 Enrich matchups results`, bevara frysta observationer/resultat och ta bort
det återkommande Cosmos-arbete som inte hör hemma i en daglig cron.

Changes:

- Matchup-materialisering frågar nu efter redan frysta observationsnycklar i
  Cosmos-säkra batcher om högst 100 och bygger endast saknade rader. En senare
  T-1D-körning återanvänder därför första observationen i stället för att skapa
  samma identitet med en ny `captured_at`.
- Observationsfingerprint normaliserar datum till BSON:s millisekundprecision.
  Nya fingerprints kan därmed verifieras efter en Mongo/Cosmos-rundtur även
  när källtidpunkten hade mikrosekunder.
- Resultatrefreshen hämtar befintliga resultat i batcher om högst 100, hoppar
  över redan terminala forward-resultat före all källinläsning och batchar även
  återstående matchfrågor. Frysta utfall räknas inte om när den kanoniska
  källan senare rättas.
- Den dagliga enrich-workflowen kör inte längre det historiska
  `backfill_legacy_matchup_evaluation.py`. Legacy-materialisering är en
  avgränsad migrering; att läsa om 45 dagars `matchups_score` varje dygn gav
  ingen ny forward-evidens och var den fråga som upprepade gånger nådde Cosmos
  121-sekundersgräns.
- Sammanfattningarna redovisar nu frysta/nya observationer samt antal hoppade
  legacy- och terminalrader, så att idempotens och faktisk arbetsmängd syns i
  workflow-loggen.

Tests:

```text
gh auth status
gh run view 33883517434 --log-failed
gh run view 33870209025 --log-failed
$env:PYTHONPATH = (Resolve-Path 'src').Path
python -m pytest tests/v2/test_matchup_evaluation_observations.py tests/v2/test_matchup_evaluation_materialize.py tests/v2/test_matchup_evaluation_results.py tests/v2/test_automation_contract.py -q
python scripts/forward_v2/materialize_matchup_observations.py --repo-root . --match-key sofascore:16363262 --dry-run
python scripts/forward_v2/refresh_matchup_results.py --date-from 2026-08-31 --date-to 2026-08-31 --dry-run
refresh_matchup_results(..., date_from=<45 days ago>, date_to=<yesterday>, dry_run=True)
python -m pytest tests/v2 -q
python -m compileall -q src scripts/forward_v2
gh workflow run v2-odds-scheduler.yml --ref main -f dry_run=false
gh workflow run enrich-matchups-results.yml --ref main -f target_date=2026-08-31 -f dry_run=false
git diff --check
git ls-remote origin refs/heads/main
```

Results:

- Scheduler run `33883517434` hade först lyckats skriva 684 snapshots utan
  källfel men föll på
  `ImmutableMatchupObservationConflict` för en redan fryst T-1D-identitet.
  Produktionsjämförelsen visade att den nya kandidaten endast skilde sig i
  `captured_at` och `minutes_to_kickoff`; den lagrade fingerprinten kunde
  dessutom inte räknas om efter BSON:s mikrosekund-till-millisekund-trunkering.
- Enrich run `33870209025` nådde först Cosmos `ExecutionTimeout` (`code 50`)
  under det återkommande 45-dagars legacy-backfillet. Den fortsatte efter
  retry men föll sedan på en terminal resultatkonflikt där en kanonisk
  `away_value` hade ändrats från 14 till 13. Den frysta resultatposten lämnades
  orörd enligt immutabilitetskontraktet.
- Det konkreta materialiseringsprovet mot produktion fann 90 redan frysta
  observationer, 0 nya och 0 konflikter. Den fulla 45-dagarsrefreshen läste
  2 109 kandidater, hoppade över 1 380 legacy-rader och 383 terminala rader,
  behandlade 346 återstående rader och slutfördes på 12,33 sekunder utan fel.
- De riktade regressionstesterna passerade `34/34`. Hela V2-sviten passerade
  `587/587`, Python-kompileringen passerade och `git diff --check` rapporterade
  inga whitespace-fel.
- Fixen är commit `e1e556e` på `origin/main`. Hosted scheduler run
  `33886956225` slutfördes med `success`: 57 målmatcher, 5 due-matcher,
  0 källfel och 270 frysta observationer återanvändes med 0 nya och
  0 konflikter.
- Hosted enrich run `33886961348` för det tidigare konfliktande datumet
  slutfördes med `success`: 16 matchade live-mål, 0 källfel, 0 ombyggda datum,
  383 terminala resultat hoppades över och de 22 återstående raderna gav
  1 uppdatering, 21 oförändrade och 0 konflikter.

New insight:
Immutable lagring kräver att schemaläggaren behandlar en existerande identitet
som avslutad, inte att den bygger om dagens version och jämför den med den
frysta. Tidsmetadata måste dessutom kanoniseras till databasens faktiska
precision före hashing. Samma princip gäller resultat: senare källkorrigeringar
ska granskas separat och får inte skriva om redan terminal forward-evidens.

Unproven or blocked:
Nästa naturliga schedule-event med standardfönstret har ännu inte inträffat på
fixrevisionen. Hosted write-pathen, den tidigare konfliktande dagen och den
fulla 45-dagars läs-/beräkningsmängden är verifierade. Readiness-statusen ändras
inte eftersom detta är driftsäkerhet och ingen ny modellprestandaevidens.

Next justified test:
Kontrollera nästa naturligt schemalagda enrich-run. Om den faller ska nästa
diagnos börja vid live-ingestdelen; legacy-skanningen, terminal omräkning och
observationens replay-konflikt ska inte återinföras.

### 2026-09-04 - Pedagogisk pris- och EV-känslighet

Status: `VERIFIED` lokalt med enhetstester, full frontend-svit,
produktionsbygge och responsiv webbläsarkontroll mot aktuell V2-läsdata.

Objective:
Undersöka vilka analysfunktioner etablerade bet-trackingprodukter använder,
välja en lucka som passar Ullebets nuvarande evidensnivå och implementera den
utan att blanda ihop modellscenario, CLV och bevisad framåteffekt.

Research and decision:

- Delt beskriver CLV, uppskattad sann träffprocent och osäkerhetsintervall;
  Betstamp kombinerar tracking, CLV, no-vig/fair-odds- och EV-kalkyler;
  Pikkit visar automatisk CLV; Action Network och OddsJam betonar odds- och
  linjerörelse. Källor: <https://www.delt.bet/>,
  <https://www.betstamp.com/tracking>, <https://www.betstamp.com/calculators>,
  <https://pikkit.com/closing-line-value>, <https://www.actionnetwork.com/app>
  och <https://dev.oddsjam.com/odds-screen>.
- Ullebets hade redan oddshistorik och CLV. Den valda luckan blev därför en
  pedagogisk pris- och känslighetsdialog på varje giltig EV-rad: modellens
  nollodds `1 / p`, marknadens break-even `1 / odds` och scenario-EV
  `p * odds - 1` från samma frysta sannolikhet.
- Den starkaste felrisken är falsk precision eftersom modellens träffsäkerhet
  ännu inte är tillräckligt bevisad framåt. Dialogen säger därför uttryckligen
  att kalkylen inte är bevisad träffsäkerhet, vinstlöfte eller insatsråd och
  visar gruppens observationsantal och checkpoint. Ingen Kelly- eller
  insatsrekommendation infördes.

Changes:

- Lade matematiken och all indatavalidering i den rena domänmodulen
  `frontend/src/domain/price-sensitivity.ts`. Sannolikheten måste ligga strikt
  mellan noll och ett och decimaloddset måste vara ändligt och större än ett.
- Lade en återanvändbar Radix-dialog i
  `frontend/src/components/PriceSensitivity.tsx` med fokuslås, Escape-stängning,
  unika ARIA-id:n, svenskt decimalstöd, live-resultat och responsiv layout.
- EV-värdet i `Spel & resultat` är nu dialogens trigger. Rader utan giltigt
  sannolikhets-/oddspar behåller sitt vanliga, icke-interaktiva värde.
- Tog bort en blockerande synkron state-återställning i `TeamCrest` och knöt
  fallback-indexet till aktuell källnyckel. Det bevarar återstart på första
  klubbmärket när laget ändras utan en extra effekt/rendering.
- Rättade tre gamla frontendtestförväntningar till nuvarande svenska etikett
  och klubbmärkets faktiska tillgänglighetskontrakt.

Tests:

```text
npm install --offline --ignore-scripts --no-audit --no-fund
.\node_modules\.bin\vitest.cmd run src/domain/price-sensitivity.test.ts src/app/spel-resultat-clv.test.tsx --pool=vmThreads --maxWorkers=1 --fileParallelism=false
npm run typecheck
npm run lint
.\node_modules\.bin\vitest.cmd run src/components/TeamCrest.test.tsx src/domain/price-sensitivity.test.ts src/app/spel-resultat-clv.test.tsx --pool=vmThreads --maxWorkers=1 --fileParallelism=false
npm run build
npm test -- --run
npm run dev
```

Results:

- Prisdomänen och dialogflödet passerade först `13/13`; den utökade riktade
  sviten inklusive klubbmärkesbyte passerade `17/17`.
- `npm run typecheck`, `npm run lint` och `npm run build` passerade. Vite byggde
  `2,910` moduler på `10.07 s`.
- Hela frontendsviten passerade `79/79` tester i `23/23` filer. En första full
  körning gav fyra fel: två femsekunderstimeouter som orsakades av en gammal
  textförväntning och två gamla assertions för etikett/klubbmärke. Efter att
  testerna riktades mot nuvarande semantiska kontrakt passerade hela sviten.
- Chrome verifierade aktuell `/auto`-data på desktop och `390 x 844`: dialogen
  öppnade från EV, fokuserade stängknappen, visade nollodds och break-even,
  accepterade `1,50`, uppdaterade break-even till `66,7 %` och ändrade resultatet
  till negativ EV. Escape stängde dialogen och fokus återgick till triggern.
- Produktändringen är commit `0869180` på `origin/main`. Repositoriet har inga
  push-utlösta GitHub Actions för denna frontendleverans; de senast listade
  schemalagda backendkörningarna på föregående main-revision var slutförda med
  `success`.
- Vercel-preview `dpl_Gr7VJHpbYwFFtmBP1DgBvtXjUWSJ` byggde den verifierade
  checkouten och nådde `READY` efter 10 minuter:
  `https://ullebets-prod-preview-l2ipcne5k-ryds-projects-4371adb0.vercel.app`.
  Ingen manuell produktionspromovering gjordes i denna session.
- Det lokala beroendeträdet saknade `recharts` trots att paketet fanns i både
  manifest och låsfil. Offline-installation från befintlig npm-cache återställde
  beroendet utan ändringar i manifest eller låsfil. Det första riktade
  Vitest-kommandot använde felaktigt repo-rotsökvägar från frontendens
  arbetskatalog och hittade därför inga testfiler; kommandona ovan är de
  korrigerade körningarna.

New insight:
Ett prisverktyg kan göra EV begripligt utan ny modell- eller backendlogik när
alla tre värden härleds från samma frysta sannolikhet. Det minskar risken att
en användare tolkar ett enskilt EV-tal som en stabil egenskap hos spelet när
priset i själva verket är avgörande.

Unproven or blocked:
Funktionen förbättrar transparensen men bevisar inte kalibrering, CLV eller
framåtlönsamhet. Readiness-statusen är därför oförändrad. Den externa
Sitechat-widgeten loggade en icke-blockerande fetch-varning under lokal visuell
QA; Ullebets egna V2-anrop och dialogflödet fungerade.

Next justified test:
När nya officiella T-10-closingvärden och rättade in-domain-val finns, jämför
modellens nollodds med faktisk closing och kalibrering per förregistrerad
formel. Ändra inte känslighetsformeln baserat på redan inspekterade utfall.

### 2026-09-03 - Cosmos session cleanup and bounded matchup repair

Status: `VERIFIED` locally, against the production database, and in hosted
scheduler/enrichment reruns; `PARTIAL` for the next default 45-day scheduled
enrichment window.

Objective:
Diagnose the current failed and timed-out GitHub Actions runs, remove the
Cosmos DB session-exhaustion path, recover the exact missed formula journal
scope, and stop the daily matchup repair from rewriting terminal history.

Changes:

- Formula journal materialization now reuses one explicit Mongo session for
  snapshot, fixture, model-data, score, immutable-replay, and persistence
  operations.
- Formula journal and frozen-model scorer CLIs close their Mongo clients in a
  `finally` block. The shared Mongo client factory also registers process-exit
  cleanup so normal CLI completion sends server-side session cleanup for all
  workflows.
- Historical matchup repair now reads and persists only rows whose outcome is
  not already `resolved`; terminal rows are left untouched. Empty incremental
  dates and unchanged missing-result rows return their summary without writing
  no-op audit/job records or changing only `resolved_at`.
- Scheduled history rebuilding takes the newest missing dates first and is
  capped at two dates per run. Matchup recovery has its own concurrency group
  so a long backfill cannot evict unrelated pending backend jobs. Its runtime
  budget is 90 minutes for bounded rebuilding plus enrichment/result refresh.
- Snapshot replacement no longer sends a large `entry_key: {$nin: [...]}`
  delete to Cosmos. It reads the stored keys for that date, computes the exact
  stale set locally, and deletes only those keys in batches of at most 100.
- History repair now checks score and league-average completion independently
  and consults the latest persisted build status. A failed or interrupted
  partial build is rebuilt; a completed half is reused. The CLI closes its
  client in `finally` after success or failure.
- Repaired the nine exact match keys captured by failed run `33767926969`.

Tests:

```text
$env:PYTHONPATH = (Resolve-Path 'src').Path
python -m pytest tests/v2/test_formula_journal_materialize.py tests/v2/test_formula_journal_observations.py tests/v2/test_matchup_history.py tests/v2/test_matchup_settlement.py tests/v2/test_mongo_client_lifecycle.py tests/v2/test_automation_contract.py tests/v2/test_registered_shadow_model_runner.py tests/v2/test_ev_shadow_candidate.py -q
python scripts/forward_v2/materialize_formula_journal.py --repo-root . --registry models/ev/shadow_formula_registry_v1.json --match-key sofascore:15235456 --match-key sofascore:15235457 --match-key sofascore:16310945 --match-key sofascore:16363262 --match-key sofascore:16416320 --match-key sofascore:16416321 --match-key sofascore:16416324 --match-key sofascore:16416340 --match-key sofascore:16434028
gh workflow run v2-odds-scheduler.yml --ref main -f dry_run=false
gh run watch 33775279173 --exit-status --interval 20
python scripts/forward_v2/repair_matchup_history.py --start-date 2026-07-20 --end-date 2026-09-02 --source-workflow enrich-matchups-results.yml
python -m pytest tests/v2/test_matchups.py tests/v2/test_matchup_history.py tests/v2/test_matchup_settlement.py tests/v2/test_automation_contract.py tests/v2/test_mongo_client_lifecycle.py -q
python -m pytest tests/v2 -q
python scripts/forward_v2/repair_matchup_history.py --start-date 2026-08-30 --end-date 2026-08-30 --max-rebuild-dates 1 --source-workflow enrich-matchups-results.yml --dry-run
python scripts/forward_v2/repair_matchup_history.py --start-date 2026-08-30 --end-date 2026-08-30 --max-rebuild-dates 1 --source-workflow enrich-matchups-results.yml
gh workflow run enrich-matchups-results.yml --ref main -f target_date=2026-09-02 -f dry_run=false
gh run watch 33804520420 --exit-status --interval 20
git diff --check
```

Results:

- GitHub run `33767926969` captured `303` market snapshots and persisted `480`
  frozen-model scores, then failed in formula-observation persistence with
  Cosmos error `TooManyLogicalSessions` (`code 261`). Earlier scheduler runs
  `33715988601` and `33741488402` reached the 60-minute job limit after opening
  the same database path.
- Run `33752059496` completed live enrichment but timed out at 45 minutes in
  the 45-day matchup repair. Already resolved dates were being settled and
  rewritten again; the new unresolved-only contract removes that work.
- Targeted regression coverage passed `51/51`, including explicit session
  propagation, process-exit client cleanup, immutable replay, scorer runner,
  automation order, terminal matchup-row exclusion, write-free unchanged
  outcomes, and newest-first bounded backlog rebuilding.
- An initial test command named the nonexistent
  `tests/v2/test_ev_shadow_scoring.py` and ran no tests; the corrected command
  above passed. A one-off Python import also exposed a stale editable install
  pointing at an older worktree, so validation explicitly used this checkout's
  `src` directory.
- The production repair completed with `19,013` candidate observations:
  `11,154` inserted, `7,859` immutable existing rows reused, `0` conflicts,
  `0` oracle errors, and `0` domain-unverified scores.
  The saved report is
  `data/v2/reports/formula-journal-0f093592888b42c3ac526037c6433ebd.json`.
- Commit `14df823` was pushed and the remote ref was verified. Hosted scheduler
  run `33775279173` completed successfully in 30 seconds on that SHA: 59 target
  matches, 5 due targets, 0 source errors, and 0 new market-snapshot upserts.
  Its all-model stage was correctly skipped, so this run does not by itself
  prove a new hosted journal write.
- Commit `e5703c2` added the bounded, write-free recovery behavior and was
  pushed to `main`; `git ls-remote origin refs/heads/main` confirmed the SHA.
- A production call to
  `repair_matchup_history(database=database, date_from='2026-08-16', date_to='2026-08-16', source_workflow='enrich-matchups-results.yml', max_rebuild_dates=2)`
  using this checkout's `V2Config`/V2 database completed in `8.74` seconds:
  9 fixtures, 0 rebuilt dates, 972 unchanged pending-result rows, 0 changed
  rows, and 0 newly resolved rows. The unchanged path issued no persistence
  calls; missing results remain pending rather than being treated as failure.
- The first full stored-data repair proved another production failure after
  completing August 29 and upserting the August 30 score rows: Cosmos rejected
  the date-replacement `delete_many` with `ExecutionTimeout` (`code 50`) at the
  large `$nin` filter. This is the query removed by the batched stale-key fix.
- The focused post-fix suite passed `45/45`. A production dry run for August 30
  then completed successfully, detected the failed partial build, planned
  `3,042` score and `3,042` league-average rows, and found `6,012` resolvable
  outcomes plus `72` valid missing-actual rows.
- The complete V2 regression suite passed `585/585` after the durable cleanup
  and restart changes.
- The bounded production rerun for August 30 rebuilt `3,042` score and `3,042`
  league-average rows with `matchup_stale_deletes=0` in both phases and no
  timeout. Settlement then resolved `6,012` outcomes; `72` rows remained
  `missing_actual` because the required canonical statistic is absent.
- An immediate identical production rerun completed in `19.11` seconds with
  `rebuilt_dates=0`, `changed_rows=0`, and all `72` missing-actual rows
  unchanged. This proves the completed-date path is idempotent and write-free.
- Commit `0ac6720` was pushed and verified at `origin/main`. Hosted enrichment
  run `33804520420` completed successfully on that SHA in `4m56s`. Its live
  enrichment matched all `10` unresolved targets with `0` errors and produced
  `10` canonical results plus `1,363` canonical stat rows. The requested repair
  date had 0 fixtures, 0 rebuilds, and 0 changed matchup rows; every downstream
  command in the reusable workflow also completed successfully.

Insight:
The visible failure was not a model error. Multiple short-lived CLI clients
left server-side logical-session cleanup to garbage collection, while the
largest journal job relied on implicit-session lifecycle across many database
operations. The separate enrichment timeout combined repeated terminal and
unchanged matchup writes with unbounded rebuilding over the 45-day window.
The live repair also exposed real missing snapshots for August 29/30;
building those consumes substantial time independently of settlement.

Remaining:

- The next due hosted capture must exercise the journal write path, and the
  next default 45-day scheduled enrichment window must prove the backlog cap
  under the normal schedule. The hosted runner and full command chain are now
  verified on an explicitly bounded window.
- The readiness checklist does not change; this repair adds operational
  reliability but no new model-performance or complete-lifecycle evidence.

Next:

- Use the next scheduled enrichment run as full hosted-chain evidence without
  repeating the already successful source fetch manually.

### 2026-08-30 - Högre laggrafer med lutade statetiketter

Status: `VERIFIED` lokalt för komponentkontrakt, typkontroll, lint och
produktionsbygge; `PARTIAL` för browser-renderad referensjämförelse.

Objective:
Efterlikna referensens läsbara 30-kolumnslayout genom att visa statnyckel och
period lutande under varje kolumn samt göra diagrammen och staplarna högre.

Changes:

- Höjde varje FÖR/MOT-plot från `300 px` till `420 px`, inklusive Recharts
  responsiva mätcontainer och initialdimension.
- Samlade statnamn och period i en gemensam axeletikett per kombination och
  roterade den `-50deg` med kolumnens mittpunkt som ankare.
- Gav etikettraden ett eget `112 px` högt utrymme så de lutade etiketterna får
  plats utan att trycka ihop eller flytta staplarnas träffytor.
- Behöll faktisk statnivå horisontellt ovanför respektive lutad etikett.
- Utökade regressionstestet till att kräva `420 px` plotthöjd och exakt 30
  axeletiketter i både FÖR och MOT.

Tests:

```text
npm test -- --run src/app/step2-drilldowns.test.tsx
npm run typecheck
npm run lint
npm run build
git diff --check
```

Results:

- Regressionstestet föll först på den gamla `300 px`-höjden och passerade
  efter ändringen (`3/3`).
- TypeScript, ESLint och Vite-produktionsbygget passerade.
- `git diff --check` passerade.

Insight:
Referensens läsbarhet kommer inte bara från större bredd. Den skapar vertikalt
utrymme åt både längre staplar och diagonala kategorietiketter; att endast göra
horisontell text mindre gör 30 kombinationer svårare att koppla till rätt data.

Remaining:

- Ingen godkänd browser-renderad efterbild eller hoverkontroll finns i denna
  session. Exakt typografi, överlapp och visuell referensmatchning är därför
  fortsatt `BLOCKED` i `design-qa.md`.

Next:

- Fånga samma lagsida i desktopläge och jämför etikettvinkel, stapelhöjd och
  första/mitten/sista hover mot referensen.

### 2026-08-30 - Responsiv laggraf och korrekt hoverposition

Status: `VERIFIED` lokalt för regressionskontrakt, typkontroll, lint och
produktionsbygge; `PARTIAL` för browser-renderad hover- och referenskontroll.

Objective:
Låta FÖR/MOT-graferna använda hela lagsidans tillgängliga bredd utan att
statetiketterna sticker ut och utan att hoverns träffyta förskjuts till en annan
stapel.

Changes:

- Ersatte den fasta `1100 px`-bredden i Recharts med `ResponsiveContainer`, så
  diagrammets synliga bredd och interna pekarkoordinater alltid mäts från samma
  verkliga container.
- Tog bort CSS-regeln som visuellt sträckte en redan fixerad Recharts-wrapper
  samt de hårda minbredderna som skapade horisontellt överhäng.
- Lät lagsidan och båda diagramkorten fylla tillgänglig bredd och justerade den
  30-delade värderaden till samma fasta vänster/högermarginaler som diagrammets
  ritområde.
- Lade till regressionstest som kräver en responsiv container i både FÖR- och
  MOT-grafen.

Tests:

```text
npm test -- --run src/app/step2-drilldowns.test.tsx
npm run typecheck
npm run lint
npm run build
git diff --check
```

Results:

- Regressionstestet föll först eftersom båda diagrammen saknade
  `.recharts-responsive-container`, och passerade efter ändringen (`3/3`).
- TypeScript, ESLint och Vite-produktionsbygget passerade.
- `git diff --check` passerade.

Insight:
Grundfelet var inte sorteringen av statnycklar. En `1100 px` bred Recharts-yta
skalades visuellt till `100%` av CSS, men bibliotekets interna hoverkoordinater
fortsatte använda den fasta bredden. Därför hamnade markeringen flera staplar
från pekaren.

Remaining:

- Sessionen saknar en styrbar in-app-browser. Faktisk hover i renderad browser,
  console och pixeljämförelse mot användarens skärmbild är därför fortsatt
  `BLOCKED` i `design-qa.md`; ingen browserverifiering hävdas.

Next:

- När styrbar browser finns: kontrollera första, mittersta och sista stapelns
  hover vid samma desktopbredd och fånga post-fix-bilden för visuell jämförelse.

### 2026-08-30 - Alla periodkombinationer i sorterade laggrafer

Status: `VERIFIED` lokalt för datakontrakt, frontendbeteende och
produktionsbygge; `PARTIAL` för slutlig renderad referensjämförelse.

Objective:
Samla totalt, första halvlek och andra halvlek för samtliga tio spelbara
statnycklar i samma FÖR-graf respektive MOT-graf och alltid sortera staplarna
från högsta till lägsta procentavvikelse mot ligasnittet.

Changes:

- Varje graf bygger nu alltid 30 unika kombinationer (`10 stats x 3 perioder`)
  i stället för tio rader för en vald period.
- Sorteringen använder liga-relativ procentavvikelse fallande. Alla jämförbara
  positiva och negativa värden behåller en gemensam ordning; kombinationer
  utan ligasnitt ligger sist och visas som saknade i stället för att döljas.
- Tog bort periodväljaren från lagsidan. Hemma/borta är fortsatt det enda
  profilfiltret, medan varje stapel visar statnamn, period och faktiskt värde.
- Minskade stapel- och etikettstorleken så alla kombinationer ryms i samma
  grafyta med bibehållen nollinje och separata FÖR/MOT-paneler.

Tests:

```text
npm --prefix frontend test -- --run src/domain/team-stats.test.ts src/app/step2-drilldowns.test.tsx
npm --prefix frontend run typecheck
npm --prefix frontend run lint
npm --prefix frontend run build
git diff --check
```

Results:

- `4/4` riktade tester passerade.
- Det nya domäntestet bevisar exakt 30 unika stat/period-identiteter, fallande
  sortering på procentavvikelse och att saknade jämförelser hamnar sist.
- Sidtestet bevisar 30 staplar i både FÖR och MOT, tre instanser vardera av
  insparkar/inkast och att periodknapparna inte längre finns.
- TypeScript, ESLint, Vite-produktionsbygge och `git diff --check` passerade.

Insight:
Grundfelet var att perioden modellerades som ett sidfilter och därför togs
bort ur grafens radidentitet. Den hållbara lösningen är att period ingår i den
unika visualiseringsnyckeln och sorteras tillsammans med statnyckeln.

Remaining:

- En ny browser-renderad implementationbild kunde inte fångas i sessionen;
  post-fix pixeljämförelse mot referensen är därför fortsatt `BLOCKED` i
  `design-qa.md` och ingen exakt visuell matchning hävdas.

Next:

- När styrbar browser finns: fånga den hostade lagsidan i samma desktopbredd,
  jämför mot referensen och rätta endast eventuella kvarvarande P0-P2-fel.

### 2026-08-30 - Liga-relativa FÖR/MOT-grafer för lagprofil

Status: `VERIFIED` lokalt för datakontrakt, beteendetester och produktionsbygge;
`PARTIAL` för visuell referensjämförelse och verklig marknadstäckning.

Objective:
Visa samma tio spelbara lagstatistiknycklar i två tydliga liga-relativa grafer
för FÖR och MOT, med hemma/borta samt hela/första/andra halvlek, och utan att
positiva staplar fortsätter under nollinjen.

Changes:

- Ersatte den växlade FOR/AGAINST-tabellen på lagsidan med två samtidiga
  Recharts-grafer för FÖR och MOT, symmetrisk nollinje, grön/gul/röd avvikelse,
  faktiska värden under grafen och explicita saknade värden.
- Låste grafordningen till skott på mål, skott, hörnor, gula kort, frisparkar,
  fouls, tacklingar, offsides, insparkar och inkast.
- Lade till insparkar (`goalKicks`) och inkast (`throwIns`) i frontendetiketter,
  filter, matchupstatlista, Unibet-normalisering och settlement-registret.
- Båda nya nycklarna är settlement-stödda men inte felaktigt markerade som
  modellstödda.

Tests:

```text
python -m pytest tests/v2/test_odds_ingest.py tests/v2/test_stat_registry.py tests/v2/test_teamprofiles.py -q
npm --prefix frontend test -- --run src/app/step2-drilldowns.test.tsx
npm --prefix frontend run typecheck
npm --prefix frontend run lint
npm --prefix frontend run build
git diff --check
```

Results:

- Backend: `23/23` tester passerade, inklusive normalisering av insparkar och
  inkast samt settlement-stöd utan modellflagga.
- Frontend: `3/3` riktade tester passerade och bevisar tio statnycklar i både
  FÖR och MOT samt nollinje som staplarnas ursprung.
- TypeScript, ESLint, Vite-produktionsbygge och `git diff --check` passerade.
- In-app-browserns kontrollverktyg var inte tillgängligt i sessionen. Därför
  saknas den obligatoriska renderade jämförelsebilden mot användarens referens;
  `design-qa.md` är korrekt markerad `blocked` och ingen pixelperfekt matchning
  hävdas.

Insight:
Lagprofilens datakontrakt hade redan `throwIns` och konfiguration för
`goalKicks`, men oddsnormalisering och settlement-register saknade båda. Det
var en kedjelucka, inte bara en presentationsmiss.

Remaining:

- Verkliga provideretiketter och faktisk oddstäckning för insparkar/inkast är
  `UNPROVEN` tills sådana marknader observeras i råa payloads.
- Visuell jämförelse i samma viewport är `BLOCKED` i denna session eftersom
  ingen styrbar in-app-browser kunde väljas.

Next:

- När en styrbar browser finns: rendera en riktig lagprofil i desktopviewport,
  jämför den sida vid sida med referensen och rätta eventuella P0-P2-avvikelser.

### 2026-08-30 - Pedagogisk matchupöversikt och rankingdiagnostik

Status: `VERIFIED` lokalt för API-kontrakt, frontendbeteende och produktionsbygge;
`PARTIAL` tills den pushade versionen är separat verifierad på hostingen.

Objective:
Göra matchupöversikten snabb att tolka utan att blanda ihop rankingpoäng,
predictorträff och spelmarknadsresultat, samt ersätta synliga statusord med
tillgängliga ikoner.

Changes:

- Bytte `Score` till `Rankingpoäng`, markerade att värdet inte är en
  sannolikhet och visar placeringen som `#x av y` inom den filtrerade
  riktningslistan.
- Ersatte synliga träff/miss- och vinst/förlustord med gröna bockar, röda
  kryss, push-/väntarikoner, svenska `aria-label`-värden och tooltips.
- Delade kortet i en kompakt resultatnivå och en tangentbordsöppningsbar detalj
  med predictortröskel, faktiskt utfall, signerat avstånd, exakt marknad,
  oddsrörelse, closing och CLV.
- Delade sammanfattningen i `Prediktor` och `Spelbara marknader` med separata
  nämnare. Lade till medianavstånd, jämförelse mot bästa konstanta riktning på
  samma observationer och fasta rankingintervall med egna stickprovsstorlekar.
- Ersatte otydliga streck med precisa saknasorsaker och flyttade filter samt
  rankingdiagnostik till expanderbara paneler.

Tests:

```text
python -m pytest tests/v2/test_matchup_evaluation_metrics.py tests/v2/test_read_api_contracts.py -q
npm test --prefix frontend -- --run src/app/matchup-evaluation.test.tsx
npm run typecheck --prefix frontend
npm run lint --prefix frontend
npm run build --prefix frontend
git diff --check
```

Results:

- Backendens metric- och API-kontrakt passerade `21/21`.
- Frontendens riktade beteendetest passerade `2/2`, inklusive tillgängliga
  gröna bockar och röda kryss utan synliga statusord.
- TypeScript, ESLint och Vites produktionsbygge passerade utan fel.
- Rankingintervall med noll icke-push-observationer returnerar `null`, inte en
  missvisande träffprocent på noll.
- Ingen readiness-ruta ändrades; arbetet förbättrar presentation och
  deskriptiv diagnostik men tillför inte nytt forwardbevis.

Insight:
En rättvis enkel baseline kan härledas utan ett nytt modellantagande genom att
jämföra prediktorn med alltid OVER respektive alltid UNDER på exakt samma
rättade observationer. Den bästa konstanta riktningen är fortfarande endast en
deskriptiv referens och inte bevis för framtida edge.

Remaining:

- Hosted deployment och den faktiska responsiva renderingen är ännu inte
  verifierade på den pushade committen.
- Den dyraste oprövade premissen är fortsatt om rankingstyrkan överlever fler
  nya in-domain forwardmatcher; historiska eller små score buckets får inte
  beskrivas som bevisad ROI.

Next:

- Leverera till `main`, verifiera `origin/main`, och kontrollera därefter bara
  den nya hostade översikten när deploymenten är klar. Låt nya automatiska
  forwardresultat bygga stickprovet i stället för att återköra historiska
  experiment.

### 2026-08-30 - Historical matchup result recovery and terminal journal isolation

Status: `VERIFIED` for the 2026-08-22 production cards and local regression
coverage; `PARTIAL` for the next hosted automatic run on the final commit.

Objective:
Determine why visible 2026-08-22 matchup cards remained `VÄNTAR` despite
available source statistics, repair that date, and prevent the daily recovery
workflow from either timing out on broad refetches or rewriting frozen legacy
evidence.

Changes:

- Ran the production workflow for exactly 2026-08-22. It populated missing
  canonical results and 258-282 canonical stat rows for each of the four
  visible example fixtures, then bulk-settled the historical matchup outputs.
- Added bounded recovery of up to 10 old `matchups_score` fixtures whose
  outcome is still `pending_result`, including pre-journal rows that have no
  immutable matchup observation.
- Reduced the normal live enrichment window from eight days to yesterday;
  the 45-day ranking/settlement repair remains and now combines with the
  bounded unresolved queue.
- Excluded terminal `legacy_descriptive` observations from the generic result
  refresh. Their dedicated legacy materializer remains the only writer, so the
  immutable conflict gate stays fail-closed.

Verification:

```text
Read-only production dashboard before repair: 40 cards = 14 resolved, 26 pending_result
GitHub Actions run 33295677436 on f2ed2d970c07e255d513b3f914235f9b4a79fd7c, target_date=2026-08-22
Read-only production dashboard after settlement: 40 cards = 40 resolved; 28 hit, 12 miss
python -m pytest tests/v2/test_matchup_evaluation_results.py tests/v2/test_matchup_evaluation_legacy.py tests/v2/test_match_enrichment.py tests/v2/test_automation_contract.py -q
python scripts/forward_v2/refresh_matchup_results.py --date-from 2026-08-22 --date-to 2026-08-22 --dry-run
```

Results:

- All 40 visible top cards for 2026-08-22 are now corrected; no visible card
  remains `VÄNTAR`.
- The production settlement resolved 5,760 combined score/league rows. It
  retained 648 `pending_result` rows for Olympique de Marseille - RC Strasbourg
  and Real Betis - Real Sociedad because neither V2 canonical storage nor the
  read-only legacy `teamstats` source currently contains a finished result or
  stats for those two fixtures. Udinese - Como retains 36 combined
  `missing_actual` rows for stat contexts absent from its otherwise complete
  261-row canonical payload.
- The run then correctly exposed a terminal conflict after inserting 1,380
  legacy observations/results: generic refresh classified those descriptive
  rows as excluded. The final code fixes the writer boundary rather than
  weakening conflict detection.
- Related regression coverage passes `41/41`. The exact-date dry refresh now
  selects zero legacy observations and returns zero conflicts.

Remaining:

- Hosted run 33295677436 is `FAILED` only at the now-fixed final refresh step;
  its enrichment, settlement, legacy materialization, and live dashboard
  publication completed. A later scheduled run must prove terminal hosted
  success on the final commit.
- The two fixtures with no finished canonical or legacy source payload remain
  unresolved by design; the bounded daily recovery queue will retry them
  without blocking new match days.

Next:

- Push the final recovery/journal-boundary commit and use the next scheduled
  run as hosted acceptance evidence; do not repeat the already-successful
  2026-08-22 provider fetch solely for verification.

### 2026-08-29 - Automatic historical matchup repair and immutable evaluation

Status: `VERIFIED` locally and for the bounded ranking/settlement production
backfill; `PARTIAL` for hosted automation and legacy-evaluation publication.

Objective:
Repair missing historical matchup dates, correct every resolvable matchup
predictor independently of odds coverage, and automate immutable T-1D market,
closing, and CLV evaluation without relying on mutable ranking rows.

Changes:

- Added independent `matchup_observations` and `matchup_results` collections,
  immutable T-1D observation identity/fingerprints, exact 1.80-2.20 offer
  selection, terminal result conflict checks, and separate predictor/market
  metrics.
- Added bounded legacy-descriptive backfill and historical ranking repair. The
  daily workflow repairs 45 days from stored V2 data, limits normal live
  enrichment to yesterday, and selectively retries a bounded unresolved queue.
- Wired T-1D materialization before model scoring, post-match result refresh,
  exact-line T-10/T-30 CLV, API/card presentation, and accessible odds movement.
- Replaced serial matchup-settlement writes with bounded 100-row bulk upserts.

Verification:

```text
python -m pytest tests/v2/test_matchup_evaluation_observations.py tests/v2/test_matchup_evaluation_results.py tests/v2/test_matchup_evaluation_legacy.py tests/v2/test_matchup_evaluation_metrics.py tests/v2/test_matchup_settlement.py tests/v2/test_read_api.py tests/v2/test_read_api_contracts.py tests/v2/test_match_enrichment.py tests/v2/test_automation_contract.py tests/v2/test_parity_framework.py -q
python -m pytest tests/v2 -q
python -m pytest tests/v2/test_read_api_cache.py tests/v2/test_read_api.py tests/v2/test_read_api_contracts.py -q
npm test -- --run src/app/matchup-evaluation.test.tsx src/app/App.test.tsx src/app/spel-resultat-clv.test.tsx
npm run typecheck
npm run lint
npm run build
python scripts/forward_v2/repair_matchup_history.py --start-date 2026-08-22 --end-date 2026-08-28 --source-workflow manual-matchup-history-bulk-repair-2026-08-29
```

Results:

- Targeted backend coverage passed `92/92`; the full V2 run reached `567/568`
  before exposing one missing-optional-collection cache regression, and the
  corrected read/cache subset then passed `39/39`.
- Frontend targeted tests passed `7/7`; TypeScript, ESLint, and production
  build passed.
- Production repaired six previously absent ranking dates over 22-28 August.
  The terminal run settled `12,780` score/league rows. Dates 25-27 had complete
  profile coverage; 23, 24, and 28 retained explicit missing-profile coverage
  of 3, 1, and 2 fixtures instead of inventing rankings.
- The interrupted serial write job was marked failed explicitly and superseded
  by the successful bounded bulk run.

Remaining:

- Git delivery and hosted Vercel/workflow evidence are not yet recorded in this
  entry. The bounded legacy evaluation backfill must populate the new
  collections before historical aggregate cards are called published.
- Historical rows remain `legacy_descriptive`; only new immutable T-1D rows can
  contribute to forward predictor evidence.

Next:

- Push `main`, dispatch the bounded evaluation workflow, then verify the live
  dashboard/API separately without rerunning unrelated model experiments.

### 2026-08-28 - Matchup settlement and market-coverage design audit

Status: `PARTIAL`

Objective:
Determine how matchup rankings can be evaluated honestly as predictors, and
whether every matchup has an exact odds market suitable for win/loss, ROI, and
CLV reporting. Convert the approved product contract into a test-driven
implementation plan without changing product code or runtime state.

Changes:

- Added the approved design specification at
  `docs/superpowers/specs/2026-08-28-matchup-predictor-evaluation-design.md`.
- Added the implementation plan at
  `docs/superpowers/plans/2026-08-28-matchup-predictor-evaluation.md`.
- No database, runtime, workflow, model, API, or frontend state was mutated.

Tests:

```text
Read src/ullebets_v2/matchups/service.py,
src/ullebets_v2/matchups_settlement/service.py,
src/ullebets_v2/read_api/service.py, and the current frontend matchup types/card.
Queried ullebets_v2.matchups_score and ullebets_v2.market_snapshots with
read-only projections; joined exact match/stat/period/scope identities and
excluded invalid or post-kickoff snapshots.
Ran CodeGraph status/current-index inspection and mapped the storage,
checkpoint, settlement, read-API, workflow, and frontend call paths.
Ran plan placeholder scans, Markdown fence-count validation, and
git diff --check.
```

Results:

- `matchups_score` contains 15,876 rows: 5,544 `resolved`, 8,640
  `pending_result`, 72 `missing_actual`, and 1,620 without outcome status.
- Current settlement persists canonical actual values but does not define a
  matchup win/loss against a frozen baseline or market line. The read API does
  not expose those stored actual fields on matchup cards.
- Only 805/5,544 resolved rows (14.5%) have an exact prematch market context
  with odds for the ranked direction; 623/5,544 (11.2%) have any such odds in
  the 1.80-2.20 interval. Only 641/5,544 (11.6%) have T-30/T-10 closing-price
  coverage, all currently T-30 in the resolved sample.
- Resolved exact-price coverage is concentrated in corner kicks (450 rows),
  followed by yellow cards (148), shots on goal (75), total shots (75), and
  offsides (57). Fouls, free kicks, throw-ins, and tackles have zero exact odds
  coverage in current snapshots.
- The 2026-08-22 visible top-20 sets contain 40 rows; only 4 have exact
  direction odds and only 1 has odds inside 1.80-2.20.
- A matchup score is a normalized relative rank, not a calibrated probability.
  Existing rows also lack a row-level immutable creation timestamp; 9,270 of
  15,876 lack the current `rolling_12_weighted_45d` method identity.
- The approved plan has nine implementation tasks, balanced Markdown fences,
  no unresolved placeholder markers, and no whitespace errors.

Insight:
A single odds-based win/loss denominator would discard roughly 85% of resolved
matchup evidence and overrepresent the few offered stat markets. Predictor
quality and market/betting quality must therefore be separate contracts. The
1.80-2.20 interval is suitable for deterministic comparable-market selection,
not as the definition of whether a predictor was correct.

Remaining:

- The hybrid product definition and immutable T-1D capture contract are
  approved and planned, but implementation has not started.
- Existing historical rows can be shown as descriptive legacy evidence but do
  not prove leakage-safe forward predictor quality without a frozen timestamp.
- Old pending/missing matchup outcomes and exact fixture lifecycle state still
  require a dedicated settlement audit before history can be called complete.

Next:

- The written specification was approved. Execute the test-driven plan in
  `docs/superpowers/plans/2026-08-28-matchup-predictor-evaluation.md` using the
  selected execution workflow, then record local and hosted evidence
  separately.

## Current project state

### Repository and data boundaries

- `VERIFIED`: V2 is preserved on `feature/ullebets-v2-backend`, merged to
  `main`, and deployed through active GitHub Actions workflows.
- `VERIFIED`: V2 writes target only `ullebets_v2`.
- `VERIFIED`: `app` and `ullebets_unibet` are read-only reference sources.
- `VERIFIED`: raw and canonical/derived data are separated.
- `VERIFIED`: V2 collection names are suffix-free; old `*_v2` names are legacy
  cleanup aliases only.
- `VERIFIED`: the full V2 Python test suite currently passes, `555/555` in
  the all-formula production-hardening checkout.

### Backend

- `VERIFIED`: support sync, fixture ingest, finished-match enrichment,
  teamprofiles, Kambi event linking, raw odds, normalized offers, model
  snapshots, analysis, prediction exports, forward rows, settlement jobs, and
  audit jobs run against `ullebets_v2`.
- `VERIFIED`: four finished Brazil matches were enriched with raw statistics,
  incidents, shotmaps, results, canonical results, and 27 canonical primary
  stat rows per match.
- `VERIFIED`: settlement, CLV, and forward results share the timing contract
  `odds_snapshot_time <= prediction_created_at < match_start_time`.
- `VERIFIED`: three rows violating prediction-freeze timing are retained for
  audit but excluded from outcomes, PnL, ROI, and CLV.
- `VERIFIED`: simulated write-time snapshots were invalidated without changing
  raw Kambi payloads or immutable predictions.
- `VERIFIED`: production now contains valid T-30 fallback and official T-10
  closing materialization. The current read-only audit found `5,203`
  `closing_lines`, including `976` official T-10 rows over `13` matches.
- `FAILED`: official CLV coverage still does not intersect the current forward
  sample. Across `230` canonical tracked bets, CLV status is `69`
  `tracked_fallback_t30`, `161` `missing_closing_line`, and `0` official T-10;
  the official T-10 matches currently have no forward bets.
- `VERIFIED`: the final Brazil match was enriched with statistics, incidents,
  shotmap, result, canonical result, and 27 canonical primary-stat rows.
- `VERIFIED`: post-match settlement now contains 64 valid settled operational
  rows and 3 timing-excluded rows; forward results match those counts.
- `FAILED`: the scheduled fixture source returned no successful category batch
  on 2026-08-23, while the workflow still reported success and persisted zero
  canonical records. Enrichment and odds evidence does not establish current
  fixture-schedule coverage.
- `VERIFIED`: scheduled `V2 EV Shadow Forward` runtime drift exposed by run
  `30668128118` is fixed. Production write-mode run `30672830616` passed all
  four frozen scorers on the manifest-compatible runtime.
- `VERIFIED`: scheduled workflows are write-mode by default. Their command
  templates include `--dry-run`, but the shared runner removes that flag when
  the workflow input is false. Manual dry-run remains available as a safety
  control.
- `VERIFIED`: the latest completed match date for every followed league is now
  stored in V2. Across 41 matches, raw statistics, incidents, shotmaps,
  results, canonical results, and all 1,107 primary stat rows are complete.
- `VERIFIED`: live T-2D capture has 161 valid prematch rows across two
  matches, and live T-1D capture has 244 valid rows across three matches.
- `VERIFIED`: the hourly production scheduler is active. Hosted run
  `30949327663` succeeded, saw all 10 upcoming Brazil fixtures, correctly
  found zero due checkpoints, and persisted audit/health status `ok`.
- `VERIFIED`: a current read-only Kambi dry-run linked 10/10 upcoming
  fixtures, returned 11 raw payload documents and 607 normalized offers, with
  zero source or mapping errors.
- `PARTIAL`: a bounded runner-owned closing watcher now polls from its own
  clock, persists lease/heartbeat state, retries transient failures, accepts
  T-30 for product CLV, and upgrades to T-10 when available. The code and
  current read-only database path are verified, but this branch has not yet
  produced a hosted watch session or a new overlapping T-10 selection close.
- `VERIFIED`: the 5-8 August production window persisted valid T-3D `678`,
  T-2D `799`, T-1D `817`, and T-2H `242` odds rows. All rows are before
  kickoff, and the current-cycle duplicate-snapshot-key audit found `0` groups.
- `FAILED`: hosted closing workflow run `31271905639` failed before its capture
  command. Its lean runner installs only `pymongo`, but then imports
  `ullebets_v2.automation`; the source package is neither installed nor on
  `PYTHONPATH`. At `2026-08-08T18:51Z`, eight minutes before Grêmio - São
  Paulo, no T-30/T-10 row or closing line had been stored.
- `VERIFIED`: commit `030a401` adds the repository's `src/` directory to the
  shared runner `PYTHONPATH`. Hosted dry-run `31273361050` completed the
  formerly failing import and closing command with zero errors. It had zero
  due targets because the next fixture was still outside its closing window.
- `PARTIAL`: V6 scoring is now downstream of each production checkpoint or
  closing capture that persists at least one new snapshot. The separate
  ten-minute scoring schedule is removed; a hosted write-mode due window must
  still prove the complete chain.
- `VERIFIED`: V2 rebuilt the full dated teamprofile snapshot in the production
  database: 585 matches, 147,408 canonical stat rows, 1,107 incidents, 1,105
  shotmaps, and 265 teamprofiles. The completed job recorded matched parity
  plus `ok` audit and health reports.
- `VERIFIED`: teamprofile persistence now uses the database's existing unique
  identity (`team_key`, `profile_date`, `match_type`) rather than an
  unindexed `profile_key`. The immediate full idempotent rebuild succeeded;
  its write stage completed in 123.7 seconds after the historical read/build.
- `VERIFIED`: V6 score persistence now compares raw feature values with an
  absolute `1e-12` tolerance and independently validates their derived feature
  fingerprint. A production-database rerun reused 105 frozen scores with zero
  conflicts; 49 were precision-equivalent rows. It created zero forward bets.
- `VERIFIED`: post-match recovery now selects by the canonical Stockholm
  fixture date and independently discovers every started forward exposure
  whose actual is unresolved. The production repair enriched all 7 affected
  22 August matches and settled all 11 V6 journal exposures: 5 wins, 6 losses,
  and 0 missing actuals.
- `VERIFIED`: every registered active EV formula now writes an immutable,
  first-capture shadow observation for each exact odds snapshot. Positive EV is
  a virtual 1u evaluation; non-positive scores remain stake-free calibration
  evidence. This journal is separate from the real V6 forward-selection
  policy.
- `VERIFIED`: production replay run `32796556700` reused all 9,358 active
  observations with zero inserts and zero immutable conflicts. Settlement run
  `32796715652` created 9,358 formula-result rows; all remain legitimately
  pending because the four underlying matches had not finished.
- `VERIFIED`: the live formula-performance API and `/modell` UI expose formula,
  statkey, scope, period, direction, league, checkpoint, status, and all-score
  versus +EV filters. Open virtual bets are excluded from stake, PnL, and ROI,
  so the current 2,913 open +EV observations render ROI as unavailable rather
  than as a false 0% result.
- `UNPROVEN`: all-formula forward ROI, official CLV, and comparative model
  efficacy require completed matches and future official T-10 closings.

Detailed backend state:
[v2-backend-verification-status.md](v2-backend-verification-status.md).

Overall product readiness:
[app-readiness-checklist.md](app-readiness-checklist.md).

### Recommended EV model

- `VERIFIED`: the serialized V6 artifact exists and its SHA-256 matches its
  manifest.
- `VERIFIED`: registry V5 resolves to 20 immutable policies with fingerprint
  `5b8a699fc874d9f967aaaab81b68ff85f61c28dbf5fb634860f768b04889794d`.
- `VERIFIED`: the strongest historical policy is
  `v6_scope_interaction_corners_away_total_primary_challenger`.
- `VERIFIED`: policy definition is corners, away or total scope, ALL/1ST/2ND,
  model EV strictly above 7.5% and below 25%, rolling 90-day training, and a
  45-day recency half-life.
- `VERIFIED`: historical result is 156 bets over 99 matches, +44.70 units,
  +28.65% ROI, and a match-clustered 95% interval of +11.33% to +45.27%.
- `VERIFIED`: one bet per match returned +30.02%; a 0.10 decimal price haircut
  retained +22.05%; every leave-one-league/window result remained positive.
- `PARTIAL`: the result is historically positive but not forward-confirmed.
- `BLOCKED`: the latest direct V2 score-archive audit found 48 V6 score rows,
  all from Brasileirão Série A and all outside the fitted training domain.
  There are 0 in-domain V6 scores, selections, settlements, ROI rows, or CLV
  rows.
- `VERIFIED`: the broader all-formula journal is evaluation infrastructure,
  not a promotion of the JS heuristics or older ML artifacts. Only the frozen
  V6 registry remains attached to real production selection; all other
  registered formulas are shadow-only.

Supported V6 leagues are A-League Men, Bundesliga, La Liga, Ligue 1, Premier
League, and Italian Serie A. Brazilian scores must remain diagnostic only.

Detailed model history:
[ev-model-experiments.md](ev-model-experiments.md).

### Model-search conclusion

- `VERIFIED`: experiments 000-077 are documented.
- `REJECTED`: count residuals and count/V6 ensembles did not improve V6.
- `REJECTED`: movement and alternate-line ladder features slightly improved
  calibration but did not prove incremental ROI over V6.
- `REJECTED`: the 90/5/5 V6/movement/ladder blend returned +31.97%
  descriptively, but its paired improvement interval crossed zero.
- `REJECTED`: prequential microstructure weighting also failed the paired
  retention gate.
- `REJECTED`: exact-as-of HGB returned -8.42% on the V6 corner policy.
- `REJECTED`: exact-as-of market-residual HGB returned -12.20%.
- `REJECTED`: small positive total-shots HGB slices had only 27-28 bets and
  failed window stability.
- `VERIFIED`: the conservative historical comparison family is now 454.
- `BLOCKED`: further filtering or weighting on the same November-May outcomes
  is data mining, not new evidence. The next justified model test is untouched
  in-domain forward settlement.

## Do not rerun without a changed reason

- Do not rerun experiments 000-077 on the same inputs merely to search for a
  higher historical ROI.
- Do not alter registry V5 from inspected history.
- Do not use current Brazilian OOD scores as model ROI or promotion evidence.
- Do not rerun already accepted support, fixture, enrichment, odds, analysis,
  and export windows unless related code, credentials, mappings, or source
  behavior changed.
- Do not simulate future timestamps in write mode.
- Do not treat missing T-10/closing evidence as a code failure before a real
  due window exists.

## Next justified tests

1. Verify the next hosted `update-teamstats-and-teamprofiles.yml` run executes
   the repaired teamprofile persistence on `main`.
2. Verify the next hosted V6 checkpoint/scorer rerun records no immutable
   conflict on `main`.
3. Merge and push the durable watcher branch, then verify the first hosted
   lease/heartbeat session from the merged `main` SHA.
4. Prove a new T-30 capture and preferred T-10 upgrade for the same immutable
   forward selection in a real hosted lifecycle.
5. Deploy the unified `Spel & resultat` read/UI contract and repeat the
   protected production browser/API checks separately from Git delivery.
6. Refresh promotion-eligible T-10 CLV for the next overlapping forward-bet
   lifecycle.
7. Evaluate forward ROI and CLV only after sufficient untouched observations
   exist.

## Chronological entries

### 2026-08-28 - Calendar date propagation and scheduled-job failure repair

Status: `VERIFIED` - both production defects are reproduced and repaired; the
current main SHA, Vercel deployment, live date endpoints, and hosted dry-run
workflow paths are verified.

Objective:

Make the shared date picker control both the match rail and `Spel & resultat`,
remove the datatunga dashboard timeout, and repair the two currently failed
scheduled workflows.

Root causes and changes:

- production `/api/v1/dashboard?date=2026-08-29` and `2026-08-30` both returned
  `504` after roughly 30 seconds, while 31 August returned `200`; dashboard
  fallback performed one full teamprofile read per home/away context;
- current profiles are now loaded in one indexable `$or` batch on exact
  `team_key`/`profile_date=current`/`match_type` identities. The real 30 August
  read fell from more than 30 seconds to `2.09s`, returning 22 matches and 40
  computed matchup rows;
- the shared `date` query is now forwarded to `/auto`, whose backend resolves
  match identities by indexed `fixtures_canonical.fixture_date_stockholm` and
  returns only selections from that Stockholm fixture day;
- scheduled teamstats run `33193180143` failed because market-bias ingestion
  passed unsupported `shotsPerTenMinutes` rows into a three-stat domain that
  intentionally accepts only corners, shots on goal, and total shots. The
  loader now excludes and audits unsupported rows instead of aborting the job;
- scheduled settlement run `33200657415` failed when Cosmos timed out the
  combined `$in` read over `ev_model_scores` after 121 seconds. The archive
  evaluator now issues one indexable equality read per model;
- teamprofile CLI logging no longer prints `profile_docs`; the failed hosted
  run emitted about 181 MB of logs although those documents are already
  represented by compact counts.

Evidence:

- `python -m pytest -q tests/v2/test_read_api.py tests/v2/test_market_bias_forward.py tests/v2/test_ev_score_archive_cli.py tests/v2/test_teamprofile_cli.py`
  -> `23 passed`;
- `npm test -- --run src/app/step1-navigation.test.tsx` -> `8 passed`;
- `npm run typecheck` -> passed;
- direct read-only production-database `read_dashboard(...,
  source_date='2026-08-30')` -> `2.09s`, 22 matches, 40 matchups,
  `computed_read_only`;
- `refresh_market_bias.py` production-data dry-run for 27 August -> exit 0,
  9 accepted observations, 239 explicitly audited unsupported rows, zero
  duplicate observation keys;
- `evaluate_ev_score_archive.py --dry-run` against current production data ->
  exit 0 after the formerly timing-out score load.
- commit `6f74034` is pushed to `origin/main`; Vercel status for that SHA is
  `success`, deployment `3xVR6Utzr9VYRxLVgZH9b2mojF3J`;
- the formerly failing live 30 August dashboard now returns `200`, 22 matches,
  40 matchup rows, and `computed_read_only` (cold request `23.22s`; warm
  production-data read `2.09s`);
- live `/auto` date filtering returned 61 groups for 29 August and correctly
  zero for 30/31 August, proving that the selected calendar date now reaches
  both read contracts;
- hosted teamstats dry-run `33206458108` on `6f74034` completed `success` in
  1m13s through the formerly failing market-bias step;
- hosted settlement dry-run `33206458437` on `6f74034` completed `success` in
  10m39s through the formerly timing-out score-archive evaluation.

What remains unproven:

- the next natural schedule occurrence in write mode has not happened yet.
  Hosted dry-runs prove the repaired failure paths without adding duplicate
  production writes; the next justified operational check is that natural
  scheduled occurrence, not another manual rerun.

### 2026-08-28 - Open-selection exact-market odds history repair

Status: `VERIFIED` - root cause, regression coverage, current read-only V2
data, Git delivery, and the exact production API row are verified.

Objective:

Show the stored odds movement for open selections instead of claiming that no
history exists before settlement.

Root cause and change:

- `read_auto` previously sourced `oddsHistory` only from
  `forward_results.price_history`; open selections have no result document yet;
- the read contract now loads immutable `market_snapshots` only for the exact
  `match_key`/`offer_key` pairs on the requested page, retaining the existing
  compound-index prefix and excluding invalid model snapshots;
- result/closing history is merged and deduplicated by the existing read model;
- the selected point is identified by exact `snapshot_key` when older forward
  rows lack `snapshot_label`.

Evidence:

- the production API reproduced the defect for RC Strasbourg-RC Lens, away
  corners, full match, under 5.5: selected odds `1.74`, `oddsHistory=[]`;
- read-only V2 inspection found three valid rows for the exact offer key:
  T-3D `1.74`, T-2D `1.77`, and T-1D `1.80`;
- the new open-selection contract test first failed with an empty list and then
  passed after the source fix;
- the focused open and settled history contracts pass `2/2`;
- the repaired read contract against the current V2 database returns the three
  prices in time order and marks T-3D `1.74` as the selected point.
- commit `1b375e4` was pushed to `origin/main`; production deployment
  `dpl_ACL3W5WhHy5z9TpqQc22eygCeMtg` reached `READY` and the permanent live API
  returned the same three points with T-3D `1.74` selected.

Files changed:

- `src/ullebets_v2/read_api/service.py`
- `tests/v2/test_read_api_contracts.py`

Remaining:

No repair remains for this defect. Later T-2H/T-30/T-10 points will appear only
after their immutable snapshots have actually been captured.

### 2026-08-28 - Durable closing watcher and unified CLV results implementation

Status: `PARTIAL` - implementation, regression coverage, current V2 data,
local browser behavior, Git delivery, and production deployment are verified;
the first hosted watcher session and next real closing lifecycle remain
unproven.

Objective:

Remove the narrow T-10 schedule dependency without paid or trial services,
accept T-30 as truthful product closing while retaining T-10 as the stronger
promotion checkpoint, and replace duplicate Auto/Resultatloop surfaces with
one `Spel & resultat` view.

Changes:

- preserved exact checkpoint provenance through the forward adapter;
- versioned closing policy `accepted_t30_t10_v2` now records separate
  `accepted_for_product_clv` and `eligible_for_promotion_clv` decisions;
- added atomic `closing_watch_sessions` lease, heartbeat, expiry takeover,
  terminal/missed states, runner-clock planning, and downstream retries;
- replaced five-minute precision scheduling and dynamic workflow enablement
  with a 15-minute seed schedule that starts a bounded 320-minute watcher,
  polling once per minute inside the runner;
- exposed accepted CLV totals, T-30/T-10 counts, beat-close distance, global
  family-aware result/ROI summaries, and exact-market odds history from the
  Auto read contract;
- reduced primary navigation to four destinations, renamed Auto to
  `Spel & resultat`, redirected legacy `/resultatloop` links to the settled
  filter, and added an accessible hover/focus/click/touch odds-movement panel.

Commands and scenarios verified:

```text
python -m pytest tests/v2/test_closing_watch_session.py tests/v2/test_closing_watch.py tests/v2/test_closing_downstream.py tests/v2/test_closing_capture.py tests/v2/test_forward_exposures.py tests/v2/test_workflow_runner.py tests/v2/test_automation_contract.py tests/v2/test_read_api_contracts.py -q
npm test -- --run
npm run lint
npm run build
python scripts/forward_v2/watch_closing_window.py --repo-root C:\dev\ullebets-prod --lookahead-hours 4 --dry-run
codegraph sync
git push origin main
git ls-remote origin refs/heads/main
vercel inspect https://ullebets-prod-preview-2x7oqj366-ryds-projects-4371adb0.vercel.app --json
```

The database scenario called `read_auto(database, status='settled', limit=1)`
directly against the guarded `ullebets_v2` connection and printed only its
count and summary fields.

Browser scenarios used the current V2 database through the local read API at
desktop and 390px widths. The settled filter, accepted CLV card, positive,
negative, and matched-close rows, desktop hover, mobile click/touch layout,
focus behavior, outside close, and Escape close were exercised. The supplied
screenshots were used as the visual reference.

Exact results:

- closing/read/automation subset: `77/77` passed;
- complete frontend suite through the VM-isolated single-thread pool: `61/61`
  passed;
- strict TypeScript production build and ESLint: passed;
- the configured Vitest fork pool was stopped after repeatedly replacing a
  Windows worker without producing a result. The project test command now uses
  one VM-isolated thread with a five-second async UI bound; all 19 files retain
  isolation and pass;
- current settled read contract: `100` observations in `61` groups, `40`
  wins, `60` losses, `-21.48%` descriptive ROI, `69` accepted T-30 CLV
  comparisons, `18/69` beating close, mean accepted CLV `-0.2072%`, and `0`
  T-10 comparisons;
- current primary V6 family: `96` observations in `57` groups, `39` wins,
  `57` losses, `-20.46875%` descriptive ROI, and the same `69` accepted T-30
  comparisons;
- the current watcher dry-run was read-only, found no fixture in the next
  four hours, attempted no capture, and returned `status=dry_run` with zero
  errors;
- local browser console noise was limited to the separately hosted SiteChat
  widget/CORS and favicon path; the unified read/UI requests returned data.
- `origin/main` resolved to implementation SHA `eb69ac8`, production deployment
  `dpl_BLiTd5NDqyxhXEEXiCm5c2VdebMh` was `READY`, and its permanent production
  alias returned HTTP 200 for `/auto?status=settled`;
- the live settled Auto API returned `126` observations in `70` groups, `69`
  accepted T-30 comparisons, `18` beating close, `0` T-10 comparisons, and the
  new family-aware summary. These live counts are time-specific and supersede
  the earlier local data snapshot above for current product display only.

Insight:

The missing-CLV complaint was a read-contract defect, not absence of odds.
T-30 comparisons already existed, but the old UI counted only official T-10.
The new product contract reports accepted T-30 honestly while model promotion
continues to require the stricter T-10 evidence. A second defect found during
browser verification was page-scoped result/ROI cards; summaries are now
computed before pagination and split by V6 versus legacy family.

Remaining:

- commits `bce4888` through `1716d53` are integrated on `main`; Git delivery
  and the production page/API are verified separately as described above;
- no hosted watcher has yet demonstrated lease recovery or a real T-30/T-10
  capture from the merged workflow;
- the current forward sample still has `0` promotion-eligible T-10 CLV rows,
  so model-quality CLV remains failed/unproven despite accepted product T-30.

Next:

Observe the first hosted bounded session, then verify the next real overlapping
T-30/T-10 close as a separate lifecycle gate.

### 2026-08-27 - Durable free closing watcher and unified results design

Status: `VERIFIED` for user-approved design; implementation and live lifecycle
remain `NOT STARTED` in this entry.

Objective:

Lock a zero-cost, no-trial production design that removes exact T-10 timing
from GitHub scheduled events, accepts T-30 as product closing, preserves T-10
quality, and consolidates Auto/Resultatloop into one truthful product surface.

Files changed:

- `docs/plans/2026-08-27-durable-closing-and-unified-results-design.md`;
- `docs/work-log.md`.

Commands or scenarios verified:

- `gh repo view ulle73/ullebets-prod --json nameWithOwner,visibility,isPrivate,defaultBranchRef,url` proved the repository is public;
- current `run-unibet-closing.yml`, `v2-odds-scheduler.yml`, closing watch
  planner, CLV/closing persistence, read contracts, routes, and frontend CLV
  rendering were inspected against the approved design;
- GitHub's current public documentation was checked for public-runner cost,
  scheduled-event delay/drop behavior, and the six-hour hosted-job limit.

Exact result and new insight:

- Standard hosted runners are available without Actions-minute charges for
  this public repository, but GitHub scheduled events are explicitly not a
  reliable precision clock. The approved design starts a bounded watcher
  several hours early and makes MongoDB lease/heartbeat state recoverable.
- T-30 becomes accepted product CLV under a versioned policy while T-10 remains
  preferred and the existing T-10-only model-promotion evidence is not changed
  retroactively.
- The design also covers the adapter provenance defect, a single server read
  contract, one `Spel & resultat` route, signed beat/miss distance, and an
  accessible exact-market odds timeline.

Unproven and next justified test:

- No implementation or live runtime state is claimed by this design entry.
- Next create the test-driven implementation plan, then prove the watcher and
  contracts locally before any hosted write-mode acceptance window.

### 2026-08-27 - CLV presentation and closing-coverage root-cause audit

Status: `VERIFIED` for persisted T-30/T-10 closing capability and the current
read-only counts; `FAILED` for official CLV coverage on tracked bets and honest
fallback presentation; `PARTIAL` for the scheduled near-close lifecycle.

Objective:

Explain why Auto and Resultatloop report missing CLV despite multiple captured
odds checkpoints, and define the smallest maintainable product/backend scope
before implementation is locked.

Files or subsystems inspected:

- `frontend/src/pages/AutoPage.tsx`, `ResultsLoopPage.tsx`,
  `components/ForwardResultTable.tsx`, `components/TopNav.tsx`, and the forward
  read types;
- `src/ullebets_v2/read_api/service.py`, closing/CLV services, checkpoint
  policy, V2 forward adapter, score persistence, and forward prediction path;
- production read-only collections `market_snapshots`, `closing_lines`,
  `forward_bets`, `forward_results`, `clv_tracking`, and `ev_model_scores`;
- current `run-unibet-closing.yml` workflow configuration and hosted run
  timing.

Commands or scenarios tested:

- `git status --short --branch`;
- `python scripts/forward_v2/refresh_clv_tracking.py --mode paths-or-db --dry-run`;
- read-only joins from each canonical forward bet to its source score,
  `market_snapshots`, same-market closing rows, CLV row, and settlement state;
- read-only closing-quality aggregation by match and forward-bet overlap;
- `gh run list --repo ulle73/ullebets-prod --workflow run-unibet-closing.yml`
  plus individual `gh run view` timing/log inspection for the T-30/T-10
  production windows.

Exact results:

- The canonical audit reduced `293` raw tracked rows to `230` bets after `46`
  combo exclusions, `8` shadow exclusions, and `9` duplicate collapses.
- CLV status is `69` `tracked_fallback_t30`, `161`
  `missing_closing_line`, and `0` official; the health, audit, and parity gates
  remained `ok` in dry-run.
- Of the `100` settled rows currently shown by the product, `69` have a valid
  T-30 fallback comparison and `31` lack a matching close; none has an
  official T-10 close.
- Production contains `5,203` closing rows. `976` are official T-10 rows over
  `13` matches, but those matches have `0` forward bets and therefore cannot
  create official selection CLV.
- A hosted window proved the code path: run `32783401333` persisted `73` T-30
  rows and run `32786170511` later persisted `73` official T-10 rows. Other
  tracked-match windows jumped from T-30 to after kickoff or outside the
  5-14-minute T-10 acceptance window.
- Resultatloop converts every non-official CLV row to `CLV saknas`, so all `69`
  valid fallback comparisons are hidden even though their signed CLV values
  exist.
- The V2 forward adapter omits `snapshot_label` and `snapshot_type`. Current
  forward rows therefore show `bäst saknas` even when their source
  `market_snapshots` row is labelled, for example, `T_MINUS_3D`.
- Closing and CLV documents retain exact-market `price_history`, but neither
  the Auto nor results read contract exposes that timeline to the frontend.

New technical/data insight:

Multiple T-3D/T-2D/T-1D/T-2H observations prove price history, not closing.
Official CLV intentionally requires a T-10 closing row; T-30 remains useful
preliminary evidence and must neither be hidden as missing nor promoted to
official CLV. The dominant operational defect is relying on delayed GitHub
scheduled events for a ten-minute acceptance window. Separately, the frontend
has two overlapping result surfaces and drops already persisted fallback and
movement detail at the read/presentation boundary.

Unproven or blocked:

- No immutable forward bet currently overlaps an official T-10 closing row,
  so official mean CLV and beat-close rate remain `UNPROVEN`.
- No product change was made in this audit; unified navigation, truthful CLV
  states, odds-history interaction, provenance repair, and a durable watcher
  remain proposed work.

Next justified test:

After approval, first regression-test and repair snapshot provenance and the
unified read contract. Then replace the narrow-window scheduler dependency and
prove one untouched forward bet through T-30, T-10, settlement, official CLV,
and the final product row without relabelling fallback evidence.

### 2026-08-25 - Immutable all-formula EV journal and comparison UI

Status: `VERIFIED` for implementation, immutable replay, hosted automation,
live read API, and responsive UI; `UNPROVEN` for settled comparative efficacy
and official CLV.

Objective:
Score every registered active formula at every exact odds capture, retain each
score as leakage-safe forward evidence, treat every valid positive-EV signal as
a virtual 1u evaluation, settle it from canonical post-match data, attach only
official closing evidence, and make the comparison understandable and
filterable without changing the real V6 selection policy.

Permanent contract:

- `models/ev/shadow_formula_registry_v1.json` freezes 16 JS formulas and the
  five existing frozen ML artifacts. Registry identity, source or artifact
  fingerprint, formula version, exact odds-snapshot identity, inputs,
  probability, EV, domain status, checkpoint, and capture time are immutable.
- `formula_observations` owns first-capture evidence. A replay validates the
  stored formula fingerprint and reuses the row; it never recomputes mutable
  support/team context into the identity of an already captured price. Direct
  conflicting writes still fail closed.
- Active JS evidence uses schema `js-v3`, canonical numeric precision, and a
  line-ending-independent runtime hash
  `e1168ea08c0efda1034343397d89525097654130495312269490180dbfd67cd5`.
  Earlier unversioned and `js-v2` rows are retained for audit with 0u and are
  excluded from active result refresh.
- `formula_results` shares the canonical settlement and closing-line
  contracts. Valid positive-EV observations use 1u; non-positive observations
  use 0u but can contribute calibration after settlement. Out-of-domain rows
  never enter ROI, CLV, calibration, or promotion evidence.
- The read API aggregates only after filtering and reports observation count,
  virtual bets, settled bets, unique matches, flat-stake PnL/ROI, official CLV,
  beat-close rate, Brier score, and log loss. Groups are ordered by evidence
  volume, not inspected ROI.
- `/modell` keeps the broad shadow comparison visibly separate from the real
  registered V6 forward proof. Its summary, explanations, evidence labels,
  filters, query-string state, all-score view, and comparison table use the
  same read contract.

Files and subsystems changed:

- formula registry, immutable observation/materialization/result services,
  settlement integration, storage collections/indexes, read API, CLI runners,
  checkpoint/closing/settlement workflows, model page, query state, filters,
  comparison table, responsive styles, and backend/frontend contract tests;
- design and execution records in
  `docs/specs/2026-08-25-all-model-shadow-journal.md` and
  `docs/plans/2026-08-25-all-model-shadow-journal.md`.

Exact verification:

- `python -m pytest -q`: 555 passed in 32.12 seconds after the final hosted
  cold-start guard was added;
- `npm --prefix frontend test -- --run`: 18 files and 59 tests passed;
- `npm --prefix frontend run lint`: passed;
- `npm --prefix frontend run build`: passed, 2,347 modules transformed and a
  production bundle built in 7.82 seconds;
- hosted replay run `32796556700`: 9,358 candidates, 8,896 JS plus 462 ML
  observations, 2,913 positive-EV virtual bets, 0 inserts, 9,358 immutable
  replays, 0 conflicts, 0 oracle errors, and 0 domain-unverified rows;
- hosted settlement run `32796715652`: 9,358 result documents inserted, 9,358
  pending, 0 settled, 0 excluded, and 0 official CLV observations;
- Vercel production deployment `dpl_7XCf1Hmv5sFcGQvdwRq6Rj8YPWmk` was `Ready`
  on the production aliases. The live positive-EV API returned 2,913 open
  virtual bets over 4 matches, 0 settled, 0 stake units, and null ROI. The
  combined `cornerKicks` + `away` + `ALL` + `T_MINUS_3D` filter returned 109
  observations over 3 matches;
- real-browser desktop and 390px mobile checks of `/modell` confirmed the
  summary, null ROI/CLV states, filter URL state, comparison table, and
  responsive layout. Switching that combined slice to `all_scores` showed 480
  scores while preserving 109 virtual +EV bets.
- the first cold protected API request reproduced Vercel's former 10-second
  function timeout, while the warm request completed in roughly 2-3 seconds.
  The read-only Python function budget is now 30 seconds, retaining edge cache
  and stale-while-revalidate behavior; a regression test freezes that minimum.
  The first protected request to the new deployment then completed successfully
  with the same 2,913/0/null-ROI contract in 9.96 seconds end to end through
  Vercel CLI.

Failures that produced permanent safeguards:

- run `32793933250` exposed capture-time instability; JS prediction time is
  now the immutable odds-snapshot time;
- run `32794550081` exposed floating-point replay drift; active evidence now
  uses canonical precision and schema-versioned formula identities;
- run `32796005030` exposed mutable support-data recomputation on replay;
  materialization now treats the earliest captured evidence as authoritative.
- the live cold-read timeout exposed an unsafe serverless duration margin;
  `vercel.json` now allows 30 seconds for the existing filtered aggregation
  instead of failing a legitimate cold database connection at 10 seconds.

New technical and data insight:
Idempotency is not merely rebuilding the same formula today. Forward evidence
must preserve what the formula knew when the price was captured. Mutable
support features may be used on the first capture, but cannot later be
recomputed into the same immutable observation identity.

What remains unproven:

- none of the current 9,358 rows had a finished-match outcome at verification
  time, so no all-formula win/loss, ROI, calibration, or comparative ranking is
  yet evidence;
- no current row has an official T-10 closing line, so CLV and beat-close rate
  remain unavailable;
- the current surface covers only the statkeys and contexts present in the four
  safe forward fixtures. Coverage expands from future odds captures; it is not
  fabricated for unsupported markets.

Next justified test:
Allow the scheduled post-match workflow to run after these four fixtures have
finished, then verify exact canonical actuals, win/loss/push settlement,
idempotent result replay, stake/PnL/ROI, and any genuinely official closing
coverage without changing formulas, thresholds, or stored observations.

### 2026-08-25 - Ullebets chatbot tenant binding repair

Status: `VERIFIED` for the deployed loader and the exact-origin SiteChat chat
contract; a manual visual click-through in a user browser remains unobserved.

Objective:
Repair the hosted Ullebets widget's tenant binding after its generic chat error
was traced to the Golfkuponger site ID being embedded on the Ullebets origin.

Changes:

- `frontend/index.html` now loads the Coastworks SiteChat widget with Ullebets
  site ID `56e53c18828b`; it no longer identifies the Ullebets origin as
  Golfkuponger (`dc0db006c4de`).
- `frontend/src/app/chatbot-loader.test.ts` now locks the Ullebets ID.

Tests:

```text
cd frontend && npm test -- --run src/app/chatbot-loader.test.ts
cd frontend && npm run build
PowerShell source/built-template/assertion check for data-site-id="56e53c18828b"
```

Results:

- The isolated Vitest command started but did not reach test execution or
  produce a pass/fail result; its local process was stopped after it hung.
- The production build passed: TypeScript completed and Vite built 2,347
  modules in 6.99 seconds.
- The exact Ullebets ID is present in the source template, built `dist` HTML,
  and the regression assertion.
- Vercel production deployment `dpl_DEYhRR5cSMAWMCqJaPLLN9VRiBo9` is `Ready`
  and its `ullebets-prod-preview.vercel.app` alias serves
  `data-site-id="56e53c18828b"` with HTTP `200`.
- A production `POST /api/chat` with Origin
  `https://ullebets-prod-preview.vercel.app`, the Ullebets site ID, and a
  valid session ID returned HTTP `200`, that exact CORS origin, a 183-character
  answer, and 3 sources.

Insight:

The crawler and the SiteChat index were not the cause of this particular chat
failure. The widget was requesting the Golfkuponger tenant from the Ullebets
browser origin, so SiteChat's tenant/origin boundary rejected the browser
request and the widget rendered its generic fallback.

Remaining:

- `UNPROVEN`: a manual visual click-through of the hosted widget in a user
  browser has not been recorded. Its deployed loader, browser-origin CORS, and
  chat response contract are verified.

Next:

- Refresh the Ullebets page and send a normal widget message; it should now
  receive the verified Ullebets response rather than the generic error.

### 2026-08-23 - Self-healing post-match enrichment and settlement recovery

Status: `PARTIAL`

Objective:
Diagnose why completed 22 August V6 journal exposures remained open in
`/auto`, repair the underlying automation and date contract, backfill the
missing production outcomes, and prove that future missed runs recover
automatically.

Root cause:

- GitHub Actions run `32620243134` for the daily teamstats/enrichment workflow
  was queued behind ML training run `32620200522` and then cancelled when
  fixture run `32620592959` became the single pending member of the shared
  `ullebets-v2-backend` concurrency group. Recent daily runs had therefore not
  fetched completed results.
- Finished-match enrichment selected mutable source dates instead of the
  product contract `fixture_date_stockholm`. The 7 affected fixtures belonged
  to 22 August in Stockholm but carried source dates of 23 or 30 August.
- The hourly settlement workflow reran correctly, but canonical actuals did
  not exist, so all 11 affected exposures remained `pending_result`.

Changes:

- Finished-match selection, persisted enrichment dates, and enrichment audits
  now consistently use `fixture_date_stockholm` with source date only as a
  compatibility fallback.
- Enrichment can now include exact match keys from started forward exposures
  in `pending_result` or `missing_actual`, guarded by the shared settlement
  timing contract and a configurable minimum match age.
- The hourly post-match workflow now owns recovery enrichment before
  settlement, CLV, result refresh, and audits. It has a dedicated concurrency
  group; the daily teamstats workflow has its own group and also runs the
  unresolved-forward recovery path.
- Automation verification now rejects the former global concurrency group and
  requires the recovery command, minimum-age guard, and job order.
- The negative workflow-contract test now removes its target line through
  `splitlines(keepends=True)` and byte-preserving rewrite, so the same gate
  executes under both LF and CRLF checkouts.

Verification:

- Regression tests were observed failing before implementation and passing
  afterward; targeted result: `32 passed in 2.53s`.
- The first merged-main run exposed the LF-only test mutation on Windows:
  `1 failed, 527 passed`. After the newline-neutral test repair, the exact
  regression passed `1/1` and the full merged-main suite passed
  `528 passed in 44.14s`.
- Production recovery dry-run selected 7 exact affected matches and produced
  7/7 raw statistics, incidents, shotmaps, results, and canonical results,
  1,821 canonical stat rows, matched parity, zero source errors, and `ok`
  audit status.
- The equivalent guarded write run persisted those 7 match outcomes. The
  settlement/result chain then produced 55 canonical forward exposures: 15
  settled and 40 legitimately open for current or future matches.
- Exact 22 August audit: 11/11 V6 journal exposures are `settled`, with 5
  wins, 6 losses, and 0 missing actuals. The protected production
  `/api/v1/auto` response exposes the same statuses and actual values.
- `MONGODB_DB=ullebets_v2 python scripts/forward_v2/healthcheck_v2.py`
  returned `overall_status=ok`.

Insight:
Settlement cannot repair missing upstream actuals. Durable recovery must be
driven by unresolved immutable forward identities, not only by a calendar
schedule that can be cancelled or by a provider's mutable date label.

Remaining:
The code and data repair are production-database verified. Merge/push, hosted
execution of the new workflow definition, and final Vercel source/deployment
verification remain separate delivery gates.

Next justified test: run the post-match workflow from the merged `main` SHA,
verify its complete hosted chain, and then confirm the protected production
read API still returns all 11 affected rows as settled.

### 2026-08-23 - V6 full-domain checkpoint journal

Status: `PARTIAL`

Objective:
Implement the forward-only journal that records every supported positive-EV
V6 checkpoint observation as a separate 1u play, settles each observation,
tracks CLV by horizon, and groups only the read presentation.

Changes:

- Added immutable registry `forward_policy_registry_v2` and policy
  `v6_full_domain_checkpoint_journal_v2`; frozen V1 was not modified.
- Registered the honest V6 domain: corners over/under and shots on goal/total
  shots over-only, for home/away/total and 1ST/2ND/ALL.
- Made forward identity granularity-aware so checkpoint observations remain
  separate through persistence, settlement, CLV, and forward results.
- Added read-only grouping by policy, match, stat, scope, period, direction,
  and line. Best observed EV is the representative row; stake, PnL, ROI, and
  official CLV counts are aggregated over every underlying observation.
- Added stat/scope/period/direction/checkpoint filters, model-support status on
  match offers, grouped Auto/Resultat UI, and automatic score -> settle -> CLV
  -> forward-result workflow wiring.
- Fast-forward merged the verified feature branch to `main`, pushed commit
  `1243355` to `origin/main`, and removed only the clean owned feature
  worktree/branch. The unrelated `.playwright-cli/` directory was preserved.
- Deployed the same product commit explicitly to Vercel Production because the
  project is not Git-linked. Deployment `dpl_7yabEkwkhqdA2dkcQkeEph1DFUFa`
  reached `Ready` and received the production alias
  `https://ullebets-prod-preview.vercel.app`.

Tests:

```text
python -u -m pytest tests/v2/test_ev_policy_registry.py tests/v2/test_ev_score_evaluation.py tests/v2/test_ev_forward_predictions.py tests/v2/test_forward_exposures.py tests/v2/test_settlement.py tests/v2/test_clv_tracking.py tests/v2/test_forward_results.py tests/v2/test_read_api.py tests/v2/test_read_api_contracts.py tests/v2/test_automation_contract.py -q
python -u -m pytest tests -q
npm test -- --run
npm run typecheck
npm run lint
npm run build
python -u scripts/forward_v2/score_ev_shadow_model.py --repo-root C:\dev\ullebets-prod --artifact <worktree>/models/ev/ev_scope_interaction_recency45_asof_capped_v6_shadow/ev_scope_interaction_recency45_asof_capped_v6_shadow.joblib --manifest <worktree>/models/ev/ev_scope_interaction_recency45_asof_capped_v6_shadow/model_manifest.json --score-only --selection-policy-registry <worktree>/models/ev/forward_policy_registry_v2.json --selection-policy-id v6_full_domain_checkpoint_journal_v2 --dry-run
git push origin main
vercel deploy . --prod -y --scope ryds-projects-4371adb0
vercel inspect dpl_7yabEkwkhqdA2dkcQkeEph1DFUFa --scope ryds-projects-4371adb0
```

Results:

- Backend feature/contract gate: `103 passed`; the subsequent full V2 suite
  and the post-merge `main` suite both passed `522/522`.
- Frontend gate under Node 24.19: `57 passed`; TypeScript, ESLint, and
  production build all exited `0` before and after the merge.
- One deliberately parallel pre-merge backend/frontend gate produced a
  frontend cold-import timeout in the Auto route plus two Vitest worker-start
  timeouts while the backend suite and an unrelated package installation were
  consuming the machine. No production code was changed for that run. The
  isolated rerun passed all `57/57`, and the sequential merged-main gates then
  passed `522/522` backend and `57/57` frontend tests.
- The first unscoped post-merge `python -m pytest -q` process also ended with
  exit `1` near completion without a pytest failure report during the same
  resource contention. The explicit repository collection found exactly 522
  tests, and `python -m pytest tests -q` passed all `522/522` in `35.42s`.
- Real database dry-run read `1,391` snapshot rows, built `249` canonical
  markets and `402` scores across 17 matches, excluded 96 Brazil OOD scores,
  and produced 44 registered V2 checkpoint-journal selections.
- Dry-run persistence was exactly zero inserts, existing rows, and conflicts.
- Registry fingerprint:
  `7d3c1a2fe659a86a8b8078a22d1af1e93bd57316138b8d5ca0ac76aa5a0b805e`.
- GitHub `origin/main` resolved to `1243355`; Vercel built 2,343 frontend
  modules plus both read-only Python route depths and reported production
  deployment `dpl_7yabEkwkhqdA2dkcQkeEph1DFUFa` as `Ready`.

Insight:
The same market can be one display group without becoming one evaluation
unit. Horizon ROI and CLV remain honest only when every captured checkpoint
keeps its own prediction key, 1u stake, price, settlement, and CLV row.

Remaining:

- `UNPROVEN`: no V2 journal row has yet been persisted by a hosted write-mode
  checkpoint run.
- `UNPROVEN`: no complete future in-domain journal observation has yet passed
  through official T-10 CLV and untouched settlement.
- Historical or dry-run selections are not forward model ROI evidence.

Next:
Verify the next due hosted checkpoint writes the V2 policy observations, then
audit the later scheduled settlement, official CLV refresh, and grouped read
result without changing the policy or model.

### 2026-08-23 - Vercel-routing för liga-, lag- och matchdetaljer

Status: `VERIFIED`

Objective:
Reproduce and permanently repair the production defect where the dashboard
loaded but every clicked league, team, and match rendered an API error.

Changes:

- Replaced the incompatible Vercel Python catch-all entrypoint with the two
  filesystem route depths Vercel supports: `api/v1/[resource]` and
  `api/v1/[resource]/[resource_id]`.
- Moved the complete HTTP adapter (V2-only database guard, JSON responses,
  ETags, compression, cache policy, and write rejection) to the single shared
  module `ullebets_v2.read_api.vercel_adapter`. The two Vercel files only
  declare route entrypoints; they do not duplicate API behavior.
- Added regression coverage that starts both entrypoints and verifies that a
  single-segment path reaches the read dispatcher and an unknown league detail
  receives V2 JSON `league_not_found`, rather than a Vercel filesystem page.

Tests:

```text
python -m pytest -q tests/v2/test_vercel_read_api.py -k detail_function
python -m pytest -q tests/v2/test_vercel_read_api.py -k single_segment
python -m pytest -q tests/v2/test_vercel_read_api.py
python -m compileall -q api src/ullebets_v2/read_api
npm --prefix frontend run lint
npm --prefix frontend run build
vercel deploy --yes
vercel deploy --prod --yes --scope ryds-projects-4371adb0
vercel inspect dpl_DcbJPcrn5eHBH642oPpmekLStz6J --scope ryds-projects-4371adb0
```

Results:

- The two new tests each failed first because the required Vercel dynamic
  entrypoint did not exist. The final focused backend suite passed `6/6`.
- Compile and whitespace checks, frontend ESLint (zero warnings), and the
  TypeScript/Vite production build passed.
- A local `vercel build` first exposed the unsupported catch-all/dynamic-route
  collision. After the route-depth change it reached dependency installation
  and stopped only because this workstation has no local `uv`; Vercel's remote
  build supplies `uv` and completed successfully.
- Preview deployment `dpl_8ZMAkBm8gLQngtFujRswKW3cMBxp` and production
  deployment `dpl_DcbJPcrn5eHBH642oPpmekLStz6J` are `Ready`. Each contains
  exactly `api/v1/[resource]` and `api/v1/[resource]/[resource_id]` Python
  functions at `14.8 MB`. Production alias:
  `https://ullebets-prod-preview.vercel.app`.
- Authenticated production reads returned V2 JSON for
  `/api/v1/leagues/brasileirao-serie-a` (`league, teams, ranking, matches`),
  `/api/v1/teams/brasileirao-serie-a%3A1954`
  (`team, league, contexts, matches`), and
  `/api/v1/matches/sofascore%3A15235438` (complete match-detail payload).
- A real-browser Playwright check clicked the same league, Cruzeiro, and
  Cruzeiro - Flamengo links. The loaded headings were Brasileirão Série A,
  Cruzeiro, and Cruzeiro mot Flamengo; none rendered the former read error.

Insight:

The previous Python catch-all looked correct in local proxy tests but Vercel
never invoked it for two-segment filesystem paths. Declaring supported route
depths while sharing one adapter makes the deployment contract explicit and
prevents local mocks from masking a routing failure.

Remaining:

- The browser reported pre-existing CORS failures from the independent
  Coastworks chatbot widget. They do not affect the verified Ullebets API or
  the three drilldown routes and were not changed in this repair.

Next:

- Treat the drilldown routing as complete; only re-run the focused route test
  and production smoke when the Vercel function layout or read API contract
  changes.

### 2026-08-23 - Coastworks SiteChat widget endpoint update

Status: `VERIFIED`

Objective:
Update the embedded chatbot widget in the frontend HTML shell to point to the
Coastworks SiteChat production endpoint (`https://coastworks-sitechat.vercel.app`).

Changes:
- Replaced the local development chatbot script loader in `frontend/index.html`
  with the production Coastworks SiteChat widget script tag (`data-site-id="dc0db006c4de"`, `data-api-url="https://coastworks-sitechat.vercel.app"`).
- Updated `frontend/src/app/chatbot-loader.test.ts` to assert against the new
  Coastworks SiteChat widget attributes.

Tests:
```text
cd frontend && npm test -- --run src/app/chatbot-loader.test.ts
cd frontend && npm test -- --run
cd frontend && npm run typecheck
cd frontend && npm run lint
cd frontend && npm run build
git diff --check
python -m pytest tests/v2 -q
```

Results:
- Frontend isolated test `chatbot-loader.test.ts` passed 1/1.
- Full frontend test suite passed 17 files / 57 tests.
- TypeScript check, ESLint (0 warnings), and Vite production build passed.
- `git diff --check` passed with 0 whitespace issues.
- Backend regression passed 480/480.

Insight:
The chatbot widget is now loaded directly from the hosted Coastworks SiteChat
production service rather than the local development server.

Remaining:
- Live browser interaction with the hosted chatbot widget in production.

Next:
- Observe chatbot appearance and responsiveness in live frontend sessions.

### 2026-08-23 - Fail-closed fixture ingestion after current-day coverage loss

Status: `VERIFIED`

Objective:
Reproduce why the 23 August dashboard shows four fixtures although the supplied
day schedules show 19, then prevent an upstream outage from being recorded as a
successful empty import.

Changes:

- `fixtures/live.py` now rejects a live date when any supported league category
  has no HTTP-successful scheduled-fixture source; an HTTP-successful empty
  response remains a valid empty category.
- `fixtures/service.py` creates the V2-safe job run before live retrieval and
  records it as `failed` if source retrieval aborts. No raw, canonical, link,
  parity, or audit documents are written for a failed date.
- Updated fixture regression tests and the readiness checklist to distinguish
  complete empty days from a provider outage.

Tests:

```text
vercel curl '/api/v1/dashboard?date=2026-08-23' --scope ryds-projects-4371adb0
gh run view 32629154864 --log
python -m pytest tests/v2/test_fixture_live.py::test_live_fixture_ingest_fails_closed_when_a_category_has_no_reachable_source -q
python -m pytest tests/v2/test_fixture_live.py -q
python -m pytest tests/v2 -q
python -m compileall -q src scripts
git diff --check
vercel deploy --prod --yes --scope ryds-projects-4371adb0
gh workflow run import-fixtures-rolling.yml -f start_date=2026-08-23 -f end_date=2026-08-23 -f dry_run=false
gh run watch 32631232032 --exit-status
gh workflow run import-fixtures-rolling.yml -f start_date=2026-08-23 -f end_date=2026-08-23 -f dry_run=false
gh run watch 32634363672 --exit-status
```

Results:

- The protected production API and the V2 canonical query both returned exactly
  four fixtures for `2026-08-23`: Cruzeiro - Flamengo, Brighton - Aston Villa,
  Manchester City - Bournemouth, and Angers - Lille.
- The latest scheduled Actions run `32629154864` was marked `success` although
  it reported `processed_dates=8`, `raw_docs=8`, `canonical_docs=0`, and
  `source_link_docs=0`.
- Direct diagnostics found all 12 configured RapidAPI keys returned 429 or 403
  across the scheduled-fixture endpoints; the public fallback returned 403.
  The configured SofaSport provider does not expose a scheduled-events endpoint
  (its responses were HTTP 404). No missing fixtures exist in V2 under another
  timestamp or date field.
- New fixture regression coverage passed: `16 passed in 0.32s`; the complete
  V2 suite passed `482` tests in `17.18s`. Compile and whitespace checks
  passed. The red tests first reproduced both the old false-success behavior
  and the HTTP-200 error-payload gap.
- Vercel production deployment `dpl_JDRoSvYcrSw6bdJpnNk3tE9LDwJd` is `Ready`
  with the `api/v1/[...path]` function at `14.79 MB`.
- A write-mode, one-date production verification run
  `32631232032` failed in `52s` exactly as intended. Its V2 job run
  `41f8eca2a72e4c9c91e9141a49b270ca` has `status=failed`,
  `processed_dates=0`, and `FixtureSourceUnavailableError` listing the
  RapidAPI `429/403` responses plus public fallback `403`; it did not create
  a new canonical fixture batch.
- The local `.env.local` now contains `15` `RAPIDAPI_KEYS`. The same secret
  was replaced in GitHub Actions and in Vercel Production as a sensitive
  server-side environment variable; neither platform exposed the value during
  verification.
- The subsequent one-date, write-mode GitHub Actions run `32634363672`
  succeeded. It processed `1` date and reported `8` raw documents, `38`
  canonical upsert operations, and `38` source-link operations. A direct V2
  read then confirmed exactly `19` canonical documents, `19` unique identity
  keys, and no duplicate identities for `2026-08-23`.
- The protected production dashboard now returns exactly `19` matches for
  `2026-08-23`: Brasileirão Série A `6`, Serie A `4`, Premier League `3`,
  La Liga `3`, and Ligue 1 `3`.

Insight:

The initial fault was a live-source entitlement/capacity outage, compounded by
a workflow bug that treated zero successful source batches as a valid empty
day. New active credentials restore the schedule; the fail-closed behavior
remains necessary for the next provider outage.

Remaining:

- `UNPROVEN`: the new credential pool's sustained capacity for the rolling
  D0-D7 schedule is not yet proven; only the repaired D0 import has current
  runtime evidence.

Next:

- Observe the next scheduled rolling D0-D7 import and require nonzero source
  coverage plus canonical counts before accepting sustained provider capacity.

### 2026-08-23 - Stockholm-baserat fixture-datum för matchlistan

Status: `VERIFIED`

Objective:
Åtgärda den reproducerade datumblandningen i dashboarden utan att förvanska
källproveniens eller historiska rådata.

Changes:

- Lade till det härledda canonical-fältet `fixture_date_stockholm`, beräknat
  från `start_time` i `Europe/Stockholm`; `source_date` bevaras oförändrat som
  den externa källans inläsningsetikett.
- Uppdaterade dashboarden samt date-bundna matchup- och league-average-läsningar
  till att använda produktdatumet och lade till ett sammansatt index för
  `fixture_date_stockholm` och `start_time`.
- Lade till en V2-säker, idempotent backfill som endast skriver det härledda
  fältet. Den produktionsanslutna körningen uppdaterade `755/755` canonical
  fixtures; en efterföljande dry-run krävde `0` ändringar.
- Lade till regressionstester för tidszonsgräns, 21/22/23-augusti-kontraktet,
  indexet och backfillens idempotens.
- Lade till root-förankrade Vercel-exkluderingar så att lokala historik- och
  offlinefiler inte blir deployade. Funktionens runtime använder enbart
  `requirements.txt`; det lokala `pyproject.toml` med ML-beroenden bevaras för
  offline-jobben men skickas inte till Vercel.

Tests:

```text
python scripts/forward_v2/backfill_fixture_date_stockholm.py --dry-run
python scripts/forward_v2/backfill_fixture_date_stockholm.py --batch-size 100
python scripts/forward_v2/backfill_fixture_date_stockholm.py --dry-run
python -m pytest tests/v2 -q
cd frontend && npm test -- --run
cd frontend && npm run typecheck
cd frontend && npm run lint
cd frontend && npm run build
python -m compileall -q src scripts
git diff --check
vercel deploy --prod --yes --scope ryds-projects-4371adb0 --no-wait
vercel inspect dpl_AYky64hNFyiPfThuZSPMEsd2SiX1 --logs --scope ryds-projects-4371adb0
vercel curl '/api/v1/dashboard?date=2026-08-22' --deployment dpl_AYky64hNFyiPfThuZSPMEsd2SiX1
```

Results:

- Första dry-run: `scanned=755`, `eligible=755`, `would_update=755`.
  Skrivkörningen uppdaterade exakt `755`; andra dry-run rapporterade
  `already_correct=755` och `would_update=0`.
- Det nya indexet finns i den anslutna `fixtures_canonical`-kollektionen.
- Det aktuella dashboard-kontraktet för `2026-08-22` returnerar `19` matcher:
  Arsenal - Coventry City (`2026-08-21` Stockholm) utesluts och Hull City -
  Manchester United (`2026-08-22 13:30` Stockholm) inkluderas. Den bevarade
  källbatchen innehåller fortfarande fördelningen `3/19/4` över 21/22/23.
- Backend: `480 passed in 23.98s`. Frontend: `17` filer och `57` tester.
  TypeScript, lint, produktionsbygge (`2,343` moduler), compileall och
  whitespace-kontroll passerade.
- Vercel-produktion `dpl_AYky64hNFyiPfThuZSPMEsd2SiX1` är `Ready`. Bygget
  passerade på `15s` och den read-only Python-funktionen är `14.79 MB`.
  Den skyddade, autentiserade produktionskontrollen returnerade
  `selectedDate=2026-08-22` och `19` matcher, med Hull City men utan Arsenal.
  Oautentiserade direkta HTTP-anrop går avsiktligt till Vercel SSO (HTTP 302)
  innan appen, inte till en felaktig API- eller frontend-fallback.

Insight:

En lyckad inläsning av en källdag betyder inte att alla matcher startar samma
lokala kalenderdag. Produktens datumfilter måste baseras på den canoniska
avsparkstiden, medan `source_date` endast ska användas för spårbarhet.

Remaining:

- Ingen öppen brist i datumkontraktet. Vercel-skyddet innebär att framtida
  automatiserade HTTP-prober måste använda auktoriserad bypass eller köras av
  en inloggad användare.

Next:

- Observera nästa vanliga fixture-inläsning och dess dashboarddatum som
  rutinmässig livscykeluppföljning; ingen historisk datakörning är motiverad.

### 2026-08-23 - Dashboardens datumfilter blandar avsparksdagar

Status: `FAILED`

Objective:
Verifiera varför den valda matchdagen `2026-08-22` visar matcher från andra
Stockholm-datum i den produktionsanslutna skrivskyddade V2-vyn.

Changes:

- Ingen produktkod, databasdata eller konfiguration ändrades.
- Dokumenterade den reproducerade read-kontraktsdefekten och sänkte endast den
  berörda frontend-readiness-raden till `PARTIAL`.

Tests:

```text
Read-only audit: fixtures_canonical.find({"source_date": "2026-08-22"})
Read-only contract call: read_dashboard(db, source_date="2026-08-22")
```

Results:

- Båda läsningarna returnerade 26 matcher för `source_date=2026-08-22`.
- Avsparksdatum i `Europe/Stockholm` var 3 matcher den 21:a, 19 den 22:a och
  4 den 23:e. Arsenal - Coventry City startar `2026-08-21T21:00:00+02:00`;
  Hull City - Manchester United startar `2026-08-22T13:30:00+02:00`.
- `read_dashboard()` filtrerar `fixtures_canonical` på den externa
  inläsningsetiketten `source_date`. Fixture-normaliseringen kopierar i sin
  tur payloadens/frågans datum till samma fält även när händelsens
  `start_time` tillhör en annan lokal kalenderdag.

Insight:

`source_date` är källproveniens, inte ett säkert användarvalt speldatum.
Datumvyn måste filtrera på ett separat, härlett datum från `start_time` i
`Europe/Stockholm`; rått källdatum ska bevaras oförändrat för spårbarhet.

Remaining:

- `FAILED`: den produktionsanslutna matchlistan kan blanda dagar när
  datuminläsningen innehåller evenemang utanför den begärda kalenderdagen.
- Ingen regression täcker skillnaden mellan `source_date` och lokalt
  avsparksdatum.

Next:

- Implementera ett separat, indexerat Stockholm-baserat fixture-datum,
  migrera/rebygg bara det härledda fältet från befintliga `start_time`-värden,
  och lägg till en regression med 21/22/23-augusti-fixtures.

### 2026-08-22 - Stable lazy-route frontend gate

Status: `VERIFIED`

Objective:
Make the complete frontend route-surface gate deterministic when its first
lazy-loaded page is transformed from a cold test process.

Changes:

- Made the Auto route's existing asynchronous heading assertion wait up to five
  seconds instead of relying on Testing Library's one-second default. No
  production route, API, or lazy-loading behavior changed.

Tests:

```text
cd frontend && npm test -- --run src/app/remaining-routes.test.tsx
cd frontend && npm test -- --run
```

Results:

- The isolated route-surface test passed 5/5.
- The complete frontend suite passed 17 files and 57 tests after the
  cold-load timing failure was reproduced only in the original merge gate.
- The merged `main` backend regression passed 476/476; frontend lint and the
  TypeScript/Vite production build passed, and `git diff --check` reported no
  whitespace errors.

Insight:

`AutoPage` is the first lazy module exercised by this route test. Its module
load can exceed the generic one-second async-query timeout in a cold serial
Vitest process; that is test timing, not an Auto API or rendering failure.

Remaining:

- The verified local `main` commit still needs to be pushed and compared with
  `origin/main`; this does not itself prove a Vercel deployment.

Next:

- Push the green merged `main` branch and verify the remote ref.

### 2026-08-22 - Neutral public match URLs and preview API diagnosis

Status: `PARTIAL`

Objective:
Ensure public match URLs never expose the internal source provider, preserve
legacy links, and identify why the active preview cannot load match details.

Changes:

- Added `frontend/src/domain/match-route.ts`. Internal keys such as
  `sofascore:16283044` now generate the neutral public URL
  `/matcher/match-16283044`.
- Centralized match-link generation through that route helper, including the
  generic entity links, Auto page, active match rail, and legacy source-key
  redirects.
- Updated the read API to resolve a `match-<source-id>` URL identifier to one
  canonical fixture only, while retaining the internal `match_key` for every
  downstream database lookup.

Tests:

```text
RED: cd frontend && npm test -- --run src/domain/match-route.test.ts
RED: python -m pytest tests/v2/test_read_api.py -q
RED: cd frontend && npm test -- --run src/pages/match-detail/MatchAnalytics.test.tsx
GREEN: python -m pytest tests/v2 -q
GREEN: cd frontend && npm test -- --run
cd frontend && npm run lint
cd frontend && npm run build
git diff --check
codegraph sync
```

Results:

- The source-contract tests failed first because the neutral route helper and
  public-ID resolver did not exist; the legacy-route UI test also reproduced
  the same failed match state shown in the preview.
- Direct public request to
  `/api/v1/matches/sofascore%3A16283044` returned Vercel `404 NOT_FOUND`,
  before the V2 handler could run. The deployed preview is therefore a
  static-only deployment despite the checked-out repository containing the
  tested `api/v1/[...path].py` read function.
- Backend: `476 passed in 59.68s`. Frontend: `17` files / `57` tests passed
  in `95.94s`. Lint, production build (`2,343` modules), diff check, and
  CodeGraph sync passed.

Insight:

The displayed fallback was correct client behavior for a missing API, not a
missing match or a frontend rendering defect. A rewritten URL alone would not
fix the preview until the serverless read function is deployed with the app.

Remaining:

- `BLOCKED`: the live preview still returns Vercel's infrastructure `404` for
  every `/api/v1/*` request. The deployment must include the repository root,
  `vercel.json`, and `api/v1/[...path].py`; runtime health remains unverified.

Next:

- Deploy the verified repository-root Vercel configuration, then check
  `/api/v1/health` and a neutral `/matcher/match-16283044` URL.

### 2026-08-22 - Local chatbot widget loader

Status: `PARTIAL`

Objective:
Load the supplied chatbot widget from the shared frontend document head without
changing application, API, model, or data behavior.

Changes:

- Added the asynchronous widget loader to `frontend/index.html` with site ID
  `dc0db006c4de` and the supplied local widget/API endpoints.
- Added `frontend/src/app/chatbot-loader.test.ts` to lock the required loader
  URL, async flag, dataset values, and head insertion contract.

Tests:

```text
RED: cd frontend && npm test -- --run src/app/chatbot-loader.test.ts
GREEN: cd frontend && npm test -- --run src/app/chatbot-loader.test.ts
cd frontend && npm run lint
cd frontend && npm run build
git diff --check
```

Results:

- RED failed as expected with `1 failed`: the loader URL was absent from the
  page template.
- GREEN passed with `1 passed` after adding the loader.
- Lint passed with zero warnings; the production build transformed `2,342`
  modules and completed successfully; `git diff --check` passed.

Insight:

`127.0.0.1:8000` resolves in each visitor's browser, so the widget can load
only where that local chatbot service is running.

Remaining:

- `UNPROVEN`: live widget startup and interaction against that local service;
  no service or runtime behavior was changed in this session.

Next:

- Start the local widget service and open the frontend only when live widget
  behavior needs verification.

### 2026-08-21 - V2 market bias production bootstrap and matchup UI

Status: `VERIFIED` for the historical bootstrap, immutable replay, persisted
matchup attachment, read API, and frontend contract. `UNPROVEN` for the first
scheduled completed-match forward refresh.

Objective:
Build an auditable, presentation-only indicator of how each team has performed
against comparable Unibet prematch main lines without changing matchup ranks,
V6, selections, ROI, or CLV.

Changes and findings:
- Added immutable `market_bias_observations`, reproducible rolling
  `market_bias_profiles`, database indexes, audits, health rows, offline
  bootstrap, and V2-only completed-match refresh automation.
- The real bootstrap exposed and fixed three production defects before final
  acceptance: N+1 Cosmos existence reads, nondeterministic duplicate legacy
  line selection, and a final join that could reintroduce a non-selected price.
- Full bootstrap now chooses one deterministic latest authoritative line and
  one direction price nearest even odds before calculating the observation.
  Two independent full source builds produced identical 16,528 keys, hashes,
  and odds with `diff_count=0`.
- Failed partial bootstrap rows were deleted only after proving they were
  rebuildable `offline_v1_bootstrap` derivatives, contained no forward data,
  had produced no profiles, and had no accepted successful lifecycle.

Persisted evidence:
- Successful bootstrap run `6821fc78adbf42ff9e26bb994f527853` inserted
  16,528 observations and 2,112 profiles with zero mapping, timing, duplicate,
  missing-actual, or source-hash failures.
- Immediate rerun `6267c0b6141b41669ee400fcaf0f986a` inserted zero
  observations, replayed all 16,528 immutable rows, and inserted zero profiles.
- Final collections contain 16,528 observations and 2,112 profiles with the
  intended unique/context indexes and zero running refresh jobs.
- The 367 qualifying-line rejections are markets without an OVER price in the
  configured 1.70-2.30 main-line window, not identity or timing failures.
- Rebuilt 2026-08-22 outputs contain 3,222 rows in each matchup collection.
  Each has 1,080 primary-stat rows; 520 have an exact team/stat/scope/period
  bias profile. Missing contexts remain explicit rather than guessed.
- Fresh read API smoke on isolated port 8790 returned HTTP 200 with 26 matches,
  40 top matchup cards, typed camelCase bias summaries, and no secret lineage
  fields. The old local process on port 8787 was deliberately left untouched.

Verification:
```text
python -m pytest tests/v2 -q
python -m compileall -q src scripts
git diff --check
cd frontend && npm test -- --run
cd frontend && npm run typecheck
cd frontend && npm run lint
cd frontend && npm run build
```

Results:
- Backend: `475 passed in 30.81s`; compileall and diff check passed.
- Frontend: `54 passed in 119.05s`; typecheck, lint, and production build
  passed.

Remaining:
- `UNPROVEN`: the first scheduled `v2_forward` market-bias refresh after a
  newly completed match. Historical bootstrap success is not live evidence.
- `PARTIAL`: 560/1,080 primary matchup rows for the tested date lack an exact
  profile context and correctly render no bias; season-wide coverage remains
  to be measured as new observations accumulate.

Next:
Inspect the next completed-match workflow's `refresh_market_bias` job metrics
and require immutable inserts/replays plus zero timing and mapping failures.

### 2026-08-21 - V2 market-bias Tasks 6-8 integration

Status: `PARTIAL`

Objective:
Attach the independent market-bias profile context to matchup reads, expose a
typed read contract, and render it on matchup cards without changing ranking,
V6, selection, ROI, or CLV behavior.

Results:
- Task 6 matchup regression passed `9/9`: entry keys, scores, sort keys,
  rank positions, and membership remain invariant with bias profiles present.
- Task 7 API contract regression passed `22/22`: only typed camelCase
  summaries are exposed, total profiles are home/away ordered, and absent
  profiles are `null`.
- Task 8 component and app regression passed `5/5`; full frontend suite
  passed `54/54` in `111.28s`; typecheck, lint, and production build passed.

Insight:
Market bias is loaded from `market_bias_profiles` independently of
teamprofiles and only when its `as_of` is strictly before fixture kickoff.

Remaining:
- `UNPROVEN`: a live completed forward market-bias lifecycle.

Next:
Observe a completed-match forward refresh before treating the feature as
operationally proven.

### 2026-08-21 - V2 market-bias Tasks 4-5 adapters

Status: `PARTIAL`

Objective:
Add the read-only offline bootstrap adapter and V2-only forward refresh
foundation without bootstrap writes, matchup changes, or model changes.

Results:
- Historical dry-run command completed read-only with `16,386` accepted,
  `0` unmatched, `0` ambiguous, `0` timing-invalid, `0` missing actuals,
  `0` duplicate keys, and `438` qualifying-line rejections. It created no
  observations or profiles because `--write` was not supplied.
- Exact source IDs resolved `25,286` team identities; no name fallback or
  configured alias was needed. The compact local audit records the accepted distributions and
  bounded metrics without embedding observation/profile documents.
- Focused adapter suites passed `43/43` in `5.97s`; full V2 suite passed `464/464` in
  `61.97s`; `python -m compileall -q src scripts`, `git diff --check`, and
  `codegraph sync` passed.
- Observation persistence now batch-fetches immutable evidence by
  `observation_key` in bounded `$in` queries before bulk insert; it no longer
  performs one Cosmos `find_one` per candidate. The focused market-bias suites
  passed `23/23` in `2.88s`; the full V2 suite passed `470/470` in `22.01s`;
  `python -m compileall -q src` and `git diff --check` passed.

Insight:
The source adapter must select an exact `match_id + bet_key` outcome for the
chosen OVER price, not a match-level row. Its line-independent context grouping
now chooses only one main line per market context.
Existing observation replay is bounded to `100` exact-context clauses per
Cosmos `$or` query, verified with a `101`-context service regression test.
An empty `market_bias_observations` collection now exits after one projected
`find_one` instead of issuing context queries; interrupted write-mode refreshes
mark their `job_run` as failed before re-raising.
For nonempty collections, persistence resolves all candidate keys in bounded
Cosmos-safe `$in` batches, compares immutable fingerprints locally, then sends
only absent documents to unordered bulk writes. Existing or concurrent
duplicate-key errors remain failures rather than silently accepting a possible
hash conflict.

Remaining:
- `UNPROVEN`: a deliberate bootstrap write and its immutable persistence
  lifecycle; this batch was explicitly read-only.
- `UNPROVEN`: live scheduled forward refresh against a completed match.

Next:
Review the compact bootstrap audit and authorize a separately audited write
only if the historical import is needed; otherwise observe a completed-match
forward refresh.

### 2026-08-21 - V2 market-bias Tasks 1-3 foundation

Status: `PARTIAL`

Objective:
Implement only the V2 market-bias storage contracts, pure domain calculation,
and immutable refresh-service foundation. Matchup ranking, V6, model, ROI,
CLV, API, and frontend were intentionally unchanged.

Changes:
- Added suffix-free `market_bias_observations` and `market_bias_profiles`
  collection contracts plus unique and context lookup indexes.
- Added deterministic prematch main-line selection, exact outcome/context
  observations, leakage-safe rolling profiles, immutable persistence, audit /
  health rows, and `job_runs` lifecycle orchestration.

Tests:
```text
python -m pytest tests/v2 -q
python -m compileall -q src
git diff --check
```

Results:
- Full V2 regression: `452 passed in 23.73s`; `compileall` passed and
  `git diff --check 44c6d50..HEAD` reported no errors.

Insight:
The initial foundation is database-adapter-neutral and fails closed on source
evidence changes, duplicate observation keys, post-kickoff snapshots, and
outcomes unavailable at the explicit profile cutoff.

Remaining:
- `UNPROVEN`: audited Parquet bootstrap mapping/coverage, V2 forward candidate
  adapter, production database index application, scheduled orchestration,
  matchup/read-API integration, and frontend rendering.
- No database write or live market-bias result occurred in this task group.

Next:
Implement the audited bootstrap adapter with dry-run identity/mapping report
before permitting the first V2 market-bias database write.

### 2026-08-21 - V2 market-bias production design

Status: `NOT STARTED` for implementation. The architecture and acceptance
contract are approved and documented; no production code, database data,
matchup ranking, or V6 behavior changed in this session.

Objective: replace the empty legacy-compatible `market_bias` field with an
auditable team tendency against comparable Unibet prematch lines.

Evidence and decisions:

- Current V2 contains 15,208 market snapshots, including 14,711 valid
  prematch rows, but only 135 finished primary-market contexts currently join
  directly to canonical actuals.
- The audited offline corpus contains 11,917 preliminary eligible main-line
  contexts over 1,017 matches before canonical V2 team/league mapping.
- The selected architecture uses a one-time audited Parquet bootstrap followed
  by idempotent forward refreshes from V2-only collections.
- Bias uses the latest valid prematch capture, an over line nearest 2.00 within
  1.70-2.30, exact stat/scope/period outcomes, a rolling 12-match window,
  45-day recency half-life, and neutral small-sample shrinkage.
- Bias remains matchup context only. Matchup ranking and frozen V6 model,
  prediction, selection, ROI, and CLV paths remain unchanged.

Design:

- [2026-08-21-market-bias-v2-design.md](superpowers/specs/2026-08-21-market-bias-v2-design.md)

Remaining:

- Execute the reviewed implementation plan.
- Audit exact historical team/league mapping before any bootstrap write.
- Implement, verify, and deploy the observation, profile, automation, API, and
  frontend layers.

Next:

- Execute the implementation plan task by task with TDD and stop the bootstrap
  before its first write if the mapping/leakage acceptance gate fails.

Implementation plan:

- [2026-08-21-market-bias-v2-implementation.md](superpowers/plans/2026-08-21-market-bias-v2-implementation.md)

### 2026-08-14 - Matchup ranking form, day replacement, and Cosmos persistence

Status: `PARTIAL`. The V2 matchup presentation layer is verified against the
production V2 database. It does not change V6, backtest features, artifacts,
or frozen forward predictions.

Objective: rank today's matchups from each team's recent, scope-correct form
without stale fixture rows distorting the visible top 20.

Changes:

- Added a matchup-only `rolling_12_weighted_45d` form transform: 12 latest
  matches per existing home/away profile, with a 45-day recency half-life.
- Reranked against full current league profiles, not only the teams playing on
  the selected day, while leaving stored model/teamprofile values unchanged.
- Replaced same-day matchup snapshots safely after current rows are upserted;
  dashboard ranking is now contiguous among current fixtures.
- Fixed matchup CLI dry-runs to retain read access to `ullebets_v2` profiles.
- Replaced sequential Cosmos matchup writes with 100-row unordered batches and
  added the supporting league/profile index.
- Added the visible `Form 12` card marker and stabilised `npm run test` on the
  single forked worker configuration used by this machine.

Tests:

- `python -m pytest tests/v2 -q` -> `432 passed`.
- `cd frontend; npm run test` -> `14 files, 52 tests passed`.
- `cd frontend; npm run typecheck; npm run lint; npm run build` -> all passed.
- `python scripts/forward_v2/build_matchups_score.py --date 2026-08-17 --dry-run`
  -> 9 fixtures, 88 full-league profiles, 1,278 entries, all form window 12.
- Production rebuilds: `matchups_score` run
  `f739f98a6e7644c58f33987d02406d7b` and `matchups_league_avg` run
  `4cb7278827e8419d851cf1496b098243` both `succeeded`.
- Read API audit -> 40 cards: 20 OVER plus 20 UNDER, both ranked continuously
  1-20; each collection has 1,278 unique entry keys and no duplicate rows.

Insight:

The old global rank filter could hide valid current cards when deleted or
rescheduled fixtures had occupied earlier positions. The new build and read
contracts make current-day ranking self-contained. A sequential rewrite took
long enough to exceed the local operator timeout after 1,045 writes; the run
was explicitly marked failed and the batch rerun completed successfully.

Remaining:

- Real Racing Club - Villarreal is excluded because the V2 database has no
  verified Real Racing Club home profile. Do not fabricate this mapping.
- Output parity against the old repository and matchup outcome settlement over
  finished dates remain unproven.
- The current Vercel alias correctly reads the rebuilt 40-card ranking, but
  still runs the prior read adapter and therefore cannot display `Form 12`.
  Source commit `3786f64` is on `main`; the project is not Git-linked and the
  local Vercel CLI session lacks access to the hosting team, so this requires
  the existing Vercel deployment path rather than a code or database rerun.

Next:

- Repair the source/support mapping that produces the missing home profile,
  then rerun only the affected matchup acceptance audit.

### 2026-08-14 - Vercel production MongoDB configuration

Status: `VERIFIED` for the deployed read-only V2 API. This does not prove the
separate live odds, closing, CLV, or in-domain V6 forward lifecycle.

Objective: configure the existing Vercel production project with server-only
V2 database access and prove the deployed frontend API can read the production
database without accepting writes.

Changes:

- Added sensitive `Production`-only `MONGODB_URI` and `MONGODB_DB` variables
  to Vercel project `ullebets-prod-preview`; no value was committed, logged, or
  exposed to the browser.
- Corrected the URI value after the first deployment showed that outer quotes
  from the local dotenv file had been included in the Vercel secret.
- Redeployed the same source with the corrected environment as
  `dpl_9TDuhSF4VsPA12fAfpA3YEoFk6VF`.

Tests:

- `GET https://ullebets-prod-preview.vercel.app/api/v1/health`
  -> `200 {"status":"ok"}`.
- `GET https://ullebets-prod-preview.vercel.app/api/v1/dashboard?date=2026-08-14`
  -> `200`, with a valid empty fixture response for that date.
- `POST https://ullebets-prod-preview.vercel.app/api/v1/health`
  -> `405`, preserving the read-only boundary.
- Vercel runtime-errors query for the redeployment -> no runtime errors.

Insight:

Quoted dotenv values must be unquoted before being pasted into Vercel's secret
manager. A health route that reaches `read_api_database_unavailable` proves
that configuration is present but invalid; only the subsequent `200` proves
the deployed function can connect to `ullebets_v2`.

Remaining:

- Existing `vercel.app` SSO protection remains intentional until an access
  policy or custom-domain decision is made.
- Production operation, monitoring, and a full in-domain lifecycle remain
  separate readiness requirements.

Next:

- Verify only the next live checkpoint, closing, and in-domain forward windows
  when source data makes them due.

### 2026-08-13 - Vercel production adapter for the V2 read surface

Status: `PARTIAL`. The deployable source and its local gates are verified; the
public production deployment and its private MongoDB environment are the
remaining runtime gate.

Objective: host the existing Style-1 frontend without exposing MongoDB to the
browser and without replacing the existing V2 read contract.

Changes:

- Added `api/v1/[...path].py`, a Vercel Python adapter that delegates every
  read request to the existing `dispatch_get` contract and keeps one process
  scoped Mongo client.
- The adapter only accepts `GET` and `HEAD`, preserves ETags, gzip for large
  payloads, no-store error/health responses, and uses bounded edge-cache
  headers for safe read endpoints.
- Added `vercel.json` to build `frontend/`, retain `/api/v1/*` as functions,
  and route non-API SPA paths to `index.html`.
- Added a minimal Vercel runtime dependency manifest and documented the two
  required private production variables in `README.md`.

Tests:

- `python -m pytest tests/v2/test_vercel_read_api.py tests/v2/test_read_api_cache.py -q`
  -> `6 passed`.
- `cd frontend; npm run typecheck; npm run lint; npm run build` -> all passed.
- `Get-Content vercel.json -Raw | ConvertFrom-Json` -> valid JSON.
- Existing Vercel project `ullebets-prod-preview` was inspected before this
  change: it was `READY` but `/api/v1/health` returned `404`, proving it was a
  static-only deploy rather than a working product deployment.
- The first production deploy `dpl_Eoe8D4dR6bK1sFPmnL7ymCwMxaMS` was rejected
  before runtime with `unused_function`: Vercel requires a glob key under
  `functions`, not the literal dynamic route filename. The configuration now
  uses the valid `api/**/*.py` glob and must be deployed again.
- The second deploy `dpl_DVg36LZehjz2AW71HsB5f6U9REQ9` repeated the same
  build failure because the deployment upload omitted `[...path].py`: the
  PowerShell uploader treated its brackets as a wildcard. The next upload uses
  `-LiteralPath` and verifies that the function is present before deployment.
- The third deploy `dpl_4hDwUCGwXXkc8f6ibi7KSmW5fRE8` built and published the
  Python function and SPA successfully. The public SPA route returned `200`,
  but API calls returned Vercel's pre-handler `FUNCTION_INVOCATION_FAILED`.
  The adapter now defers V2 imports until request handling and searches both
  function and repository source roots; this makes the next runtime attempt
  diagnosable without exposing internal errors to clients.
- The fourth deploy `dpl_8xdsKDnPFvgrvzP3aAM6adghF2vN` proved the function
  loads and reaches its own request handler: `/api/v1/health` returned the
  V2-controlled `read_api_failure` response instead of a Vercel crash. This
  isolates the remaining failure to server configuration/database access.
  Missing `MONGODB_URI` now returns the explicit but non-sensitive `503`
  `read_api_unconfigured` response; a regression test covers that guard.
- The fifth deploy `dpl_GyLTo9WAPXvCUijm5e1L9fypZE7q` remained a V2-owned
  `read_api_failure` rather than `read_api_unconfigured`. That means the
  configured environment is not simply missing `MONGODB_URI`; the next
  adapter revision distinguishes an unsafe database target from a PyMongo
  connection failure and records only the exception class in server logs.
- The sixth deploy `dpl_D8NRsedoxnLdsZ75H2RVReW3sPxx` exposed a Python
  exception-handler scoping problem in that classification attempt and
  returned Vercel's pre-handler `FUNCTION_INVOCATION_FAILED`. The next
  revision removes that import-dependent exception branch; it classifies
  PyMongo failures from the caught exception module inside the already-proven
  generic safety handler.
- The seventh deploy `dpl_C8kJb5GsA4Tm6YUjtt9hmuDnFRJZ` uploaded the complete
  `src/ullebets_v2` package rather than a partial static dependency closure.
  Production now returns the controlled `503 {"error":"read_api_unconfigured"}`
  for `/api/v1/health`, proving that Vercel has no `MONGODB_URI`. The root SPA
  returned `200` and `POST /api/v1/health` returned `405` with
  `Allow: GET, HEAD`, so the hosting, routing, and write boundary are proven.
- Vercel project protection is `SSO all_except_custom_domains`. This is a
  deliberate access-control setting, not an application failure; the
  `vercel.app` URL therefore requires the owner's Vercel sign-in unless a
  custom domain is attached or the protection policy is changed.

New insight: static Vite hosting alone cannot work because local development
depends on the port `8787` proxy. The API must be deployed on the same public
origin; the new serverless adapter makes that boundary explicit and keeps
MongoDB credentials server-only.

Blocked: set the Vercel **Production** variables `MONGODB_URI` and
`MONGODB_DB=ullebets_v2` through an account-authorized Vercel environment
manager. This session's connected Vercel deploy tool does not expose an
environment-variable write operation, and the local Vercel CLI token is
invalid; no secret was copied to source code or the frontend.

Next justified test: after those variables are set and Vercel redeploys, call
the public health and dashboard routes and confirm current data. Decide
separately whether the existing SSO protection should remain until a custom
domain is attached.

Next justified test: deploy this exact source to `ullebets-prod-preview`, set
only the two server-side production variables, and run the public acceptance
requests.

### 2026-08-13 - Cloud/local reconciliation and read-surface contract repair

Status: `VERIFIED` for the reconciled local `style-1` branch. This does not
change independent production, live-closing, or in-domain forward-model
readiness gates.

Objective: reconcile the cloud `style-1` frontend/read-surface work with the
preserved local V2 forward-ledger and match-analytics changes without losing
either side's behavior.

Changes:

- Rebased the three preserved local commits on top of `origin/style-1`, whose
  base already contains the cloud merge into `origin/main`.
- Restored the complete read contract in the merged V2 API: cache-safe public
  dispatch, stable semantic ETags, bounded dashboard matchup reads, canonical
  Auto/Results exposure rows, and match-detail forward selections/results.
- Restored URL-driven Auto filters and server pagination, league/team/match
  navigation, and an accessible mobile dialog shell while keeping the match
  rail lazy-loaded.
- Made the new analytics view accept older V2 match-detail responses without
  profiles, and display persisted normalized market offers, settlement rows,
  and forward evidence when available.
- Corrected CLV presentation to use V2's stored percentage-point unit; for
  example, `5.5` is rendered as `+5.5 %`, not `+550 %`.
- Added a regression proving match detail returns canonical V6 selection,
  settlement, and CLV evidence from V2 collections.

Tests:

- `python -m compileall -q src; python -m pytest -q` -> `449 passed`.
- `npm test -- --run` -> `14` files / `52` tests passed.
- `npm run lint` -> passed with zero warnings.
- `npm run build` -> Vite production build passed.
- `git diff --check` -> passed.

New insight: the merge conflict was not merely visual. It exposed two
production-facing contract defects: an older API response could crash the
analytics page, and the generic fractional-percent formatter could inflate
stored V2 CLV percentage points by 100. Both are now regression-tested.

Unproven: hosted CI/deployment of this new commit, live T-30/T-10/closing
capture, closing-based CLV, and in-domain V6 forward settlement remain
separate runtime gates.

Next justified test: verify the hosted CI run after the reconciled branch is
pushed; merge to `main` only through the normal reviewed branch flow.

### 2026-08-13 - Style-1 frontend and read-only product surface

Status: `VERIFIED` for the implemented product surface on `style-1`; production deployment and the in-domain model lifecycle remain separate readiness gates.

Objective: build the complete styled Ullebets frontend against typed, read-only V2 contracts without changing model, prediction, odds-capture, settlement, database-write, or production workflow behavior.

Verified implementation sequence:

- Step 1 commit `ae75e1a`: stable read contracts, Stockholm-owned product date, entity navigation, league route, real 404, typed Auto/Results contracts, and watchlist resolution.
- Step 2 commit `ba775d7`: match, team, and league drilldowns with persisted odds, actuals, forward evidence, teamprofile contexts, league-relative deviations, rankings, and clickable history.
- Step 3 commit `4aae1ff`: shareable read-only filters, server pagination, persisted history rows, and stable pagination with previous data retained while the next page loads.
- Step 4 commit `202df85`: persisted model/policy runtime statuses and visible jobs/health/audits; observation counts are explicitly not treated as proof of forward ROI or CLV.
- Step 5 commit `37ba528`: keyboard skip link, date-only shared navigation state, mobile access to model/system tools, narrow-layout hardening, and route-shell regression coverage.

Final hosted verification on `style-1` commit `37ba528d00446e6b788d288e381609d962c29e45`:

- frontend Actions run `31648971262`: dependency audits found 0 vulnerabilities; hardcoded-preview guard passed; TypeScript passed; ESLint passed; 12 Vitest files / 45 tests passed; Vite production build passed;
- backend-isolation run `31648971290`: complete Python suite passed `434/434`;
- the frontend runtime does not contain the known preview match/card fixtures guarded by CI, and the UI does not infer proof from row counts;
- read-side additions are confined to `src/ullebets_v2/read_api/**` plus read-API tests. No model training/scoring policy, prediction write, odds acquisition, settlement, or database write path was changed by the frontend work.

Remaining truth boundary: model-specific in-domain forward ROI, model-specific in-domain CLV/beat-close evidence, live T-30/T-10/closing lifecycle proof, production deployment, and complete operational acceptance remain `UNPROVEN`, `BLOCKED`, `PARTIAL`, or `NOT STARTED` exactly as their independent evidence requires.

### 2026-08-12 - Production-database teamprofile and V6 rerun

Status: `PARTIAL`

Objective: run the two remaining V2 code paths against real current data,
then diagnose and repair any real failure before accepting them.

Production-database evidence in `ullebets_v2`:

- `build_teamprofiles` run `cd422e097d584acfa1996caf05088a66` succeeded with
  265 inserted dated profiles from 585 canonical results, 147,408 stat rows,
  1,107 incidents, and 1,105 shotmaps. Its parity, audit, and health reports
  were `matched`, `ok`, and `ok`.
- A read-only phase measurement showed `242.565 s` for canonical loading and
  `2.536 s` for profile building. The original write path then spent about 15
  minutes on 265 sequential upserts because it queried unindexed
  `profile_key`, while the collection's unique index is
  `team_key + profile_date + match_type`.
- Persistence now uses that indexed identity. The idempotent full rerun
  `62deff7b22704dc5a229ee6b39101100` succeeded with all 265 profiles and
  `0` duplicate writes; its write stage was `123.665 s`. The full local
  command including historical data loading took `407.641 s`.
- The first V6 rerun, `6b5e26b5a61c491494ef7eda8a6a5ec7`, correctly failed
  closed. The stored and rebuilt values differed only in
  `feature_values.market_anchor_lambda` by approximately `4e-16`, but its
  derived `feature_fingerprint_sha256` differed and bypassed the earlier
  tolerance rule.
- The corrected V6 rerun `33145640a5c54676b20bd6716ca74dbe` succeeded on 308
  valid prematch snapshots across five future fixtures. It reused all 105
  frozen score rows with `0` conflicts; 49 were precision-equivalent. It kept
  42 in-domain La Liga scores and excluded 63 Brazilian out-of-domain scores;
  it created zero forward bets.

Changes:

- `teamprofiles/persistence.py` now upserts through the canonical unique
  profile identity.
- `forward_scores.py` validates the feature fingerprint independently but
  compares actual feature values, not a derivative hash, for tolerant
  immutable reuse.

Tests:

- targeted teamprofile and score regression tests: `10 passed`;
- full V2 suite: `415 passed`;
- `python -m compileall -q src` and `git diff --check`: passed.

New insight: the two V2 database code paths are verified in write mode, but
the exact GitHub Actions runners still need one hosted run on the deployed
commit before the automation layer can be called fully verified.

### 2026-08-12 - Cosmos teamprofile and V6 score-idempotency repair

Status: `PARTIAL`

Changed `src/ullebets_v2/teamprofiles/service.py` and
`src/ullebets_v2/ev_model/forward_scores.py`, with regression coverage in
`tests/v2/test_teamprofiles.py` and `tests/v2/test_ev_forward_scores.py`.

Root-cause evidence from the production-read-only investigation:

- a single `match_stats_canonical` request for 579 historical `match_key`
  values timed out in Cosmos DB with `ExceededTimeLimit`;
- a stored V6 score and a rerun score had identical inputs, artifact, features,
  and policy, but differed by `5.55e-17` in probability and `1.11e-16` in EV,
  producing different exact JSON fingerprints.

The reader now sends the historical date constraint to Cosmos, projects only
needed fields, batches every dependent `match_key` query in groups of 50, and
uses an in-memory result index rather than repeatedly scanning every result.
Score persistence now reads the existing immutable row in full, validates the
derived feature fingerprint, and accepts only raw values that differ by
numeric machine precision within an absolute `1e-12` tolerance. It never
overwrites an existing score; material field changes and corrupted stored
fingerprints still fail closed.

Tests run:

- failing regression run before implementation:
  `python -m pytest -q tests/v2/test_teamprofiles.py tests/v2/test_ev_forward_scores.py`
  resulted in `3 failed, 7 passed`;
- same targeted command after implementation: `10 passed`;
- `python -m pytest -q`: `415 passed`;
- `python -m compileall -q src` and `git diff --check`: passed.

The code-level and database-read reproduction are verified. A full hosted
teamprofile build and the next scheduled V6 rerun are still required to prove
the repaired production executions.

### 2026-08-08 - Capture-triggered V6 scoring

Status: `PARTIAL`

Objective:
Remove redundant ten-minute EV recalculation and score V6 immediately after a
checkpoint actually saves new odds snapshots.

Changes:

- `v2-odds-scheduler.yml` now runs V6 only after a T-3D/T-2D/T-1D/T-2H
  checkpoint capture persists new snapshot rows.
- `run-unibet-closing.yml` now runs the same V6 command only after a T-30/T-10
  closing capture persists new snapshot rows.
- Both capture services surface the actual `market_snapshot_upserts` count in
  their CLI summary. The workflows use that persisted count, not the planned
  snapshot list, and skip the full model dependency install and V6 scorer for
  duplicates, empty windows, and manual dry-runs.
- Removed the independent ten-minute schedule from `ev-shadow-forward.yml`;
  it remains available for manual recovery only.
- Added workflow-contract regressions for the new capture-to-score chain and
  for the manual-only scorer workflow.

Tests:

```text
RED: python -m pytest tests/v2/test_automation_contract.py -q
     2 expected failures before workflow implementation
GREEN: python -m pytest tests/v2/test_automation_contract.py -q
       20 passed
python -m pytest tests/v2/test_checkpoint_capture.py tests/v2/test_closing_capture.py tests/v2/test_ev_forward_scores.py tests/v2/test_ev_forward_predictions.py tests/v2/test_automation_contract.py -q
55 passed
python -m pytest -q
413 passed
python -c "import yaml; ..."
yaml-ok
git diff --check
passed
Hosted workflow_dispatch: v2-odds-scheduler.yml, dry_run=true
run 31274563877 passed on main@4c19ea7
```

Results:

- No new V6 score job starts on an empty, duplicate, or dry-run capture.
- A successfully persisted odds snapshot starts the frozen V6 scorer in the
  same GitHub Actions job, before that job completes.
- Hosted scheduler smoke run `31274563877` passed on `main@4c19ea7`: it
  inspected nine due targets, built `744` dry-run snapshots with zero source
  errors, parsed the new persisted-upsert field safely, and correctly skipped
  V6 because a dry-run never persists snapshots.
- V6 score and forward-bet immutability remain unchanged: later snapshots add
  immutable score evidence and never rewrite an existing forward prediction.

Insight:
The scheduler frequency is now only used to discover due capture windows. It
does not imply repeated EV model execution while no new snapshot is persisted.

Remaining:

- A hosted write-mode T-3D/T-2D/T-1D/T-2H or T-30/T-10 capture must prove that
  the inline V6 scorer completes against persisted new snapshots before
  kickoff.

Next:

- Dispatch dry-run workflow smoke tests after deployment, then inspect the
  first due production checkpoint for persisted scorer evidence.

### 2026-08-08 - EV scorer and snapshot-cadence audit

Status: `PARTIAL`

Objective:
Verify whether V6 calculates and persists a score immediately after each
T-3D/T-2D/T-1D/T-2H/T-30/T-10 odds capture.

Changes:

- Updated operational documentation only; no code, workflow, or database
  write was made by this audit.

Tests:

```text
Read .github/workflows/v2-odds-scheduler.yml
Read .github/workflows/ev-shadow-forward.yml
Read scripts/forward_v2/score_ev_shadow_model.py
Read latest score_ev_shadow_model job_runs and ev_model_scores from ullebets_v2
Read current hosted EV Shadow Forward runs
```

Results:

- Capture jobs persist `market_snapshots`; they do not invoke V6 scoring.
- The V6 workflow is separately scheduled at minutes `5,15,25,35,45,55` and
  each run reads every timing-valid future snapshot available at run time.
- Latest production scorer job `c5858755ed6b403b9126446f70fa4796` succeeded at
  `2026-08-08T19:06Z`: `2,347` input snapshots, `135` canonical markets,
  `216` V6 side scores, and `24` newly persisted immutable scores.
- All current Brazilian scores were excluded from forward selection because
  Brasileirão Série A is outside V6's trained league domain.
- GitHub scheduled scorer starts were observed at `17:52Z`, `18:22Z`, and
  `19:06Z`, so the configured ten-minute cadence is not an exact runtime
  guarantee.

Insight:
Every new snapshot can be scored on the next scorer pass and score keys retain
the source snapshot key, but the system does not yet guarantee a score before
kickoff after a late T-30/T-10 capture. Forward bets are immutable: a later
snapshot produces a new score, not a mutation of an existing selection.

Remaining:

- Define and implement the production rule for fresh pre-kickoff EV: either
  score synchronously after each capture or explicitly freeze V6 selection at
  a declared earlier checkpoint.

Next:

- Decide and implement a capture-to-score contract before treating T-30/T-10
  as prediction-refresh checkpoints.

### 2026-08-08 - Closing runner import repair deployed

Status: `PARTIAL`

Objective:
Repair the production runner failure that prevented T-30/T-10 capture before
the closing command could start.

Changes:

- Added `PYTHONPATH=${{ github.workspace }}/src` to the reusable V2 Python
  runner used by lean workflows.
- Added a regression test that executes the same internal package import from
  a stripped Python process with only the V2 source path available.

Tests:

```text
python -m pytest tests/v2/test_automation_contract.py tests/v2/test_workflow_runner.py -q
python -m pytest -q
Hosted workflow_dispatch: run-unibet-closing.yml, dry_run=true
Hosted run: 31273361050
```

Results:

- Regression test first failed because the reusable workflow did not expose
  the source package.
- Targeted tests passed `21/21`; full suite passed `409/409`.
- Commit `030a401` was pushed to `main`.
- Hosted dry-run `31273361050` ran on that commit, imported
  `ullebets_v2.automation`, reached `capture_closing_snapshots.py`, and
  completed successfully with zero errors.
- It correctly reported zero due targets because the next fixture was
  Remo - Atlético Mineiro at `2026-08-08T21:30:00Z`, outside T-30/T-10.
- Dry-run made no database writes, so it is runner proof only, not closing or
  CLV evidence.

Insight:
The ordinary checkpoint scheduler works because it runs its capture script
directly. The closing workflow uses the reusable runner, so its lean profile
needed an explicit V2 source import path before command rendering.

Remaining:

- A successful scheduled production T-30/T-10 capture, closing-line
  materialization, and CLV refresh.

Next:

- Inspect the next live T-30/T-10 window after the deployed fix; do not mark
  closing or CLV complete from the manual dry-run.

### 2026-08-08 - Live checkpoint pass and closing-runner failure

Status: `PARTIAL`

Objective:
Verify the currently due Brazil odds checkpoints and determine whether the
closing chain works during a real T-30/T-10 window.

Changes:

- Updated verification documentation only; no code, workflow, or database
  write was made by this audit.

Tests:

```text
Read-only MongoDB audit of current-cycle fixtures, raw_odds_kambi,
market_snapshots, closing_lines, clv_tracking, and job_runs
gh run list --repo ulle73/ullebets-prod --workflow run-unibet-closing.yml ...
gh run view 31271905639 --repo ulle73/ullebets-prod --log-failed
```

Results:

- Valid current-cycle snapshots: T-3D `678` over 10 matches, T-2D `799` over
  10 matches, T-1D `817` over 10 matches, and T-2H `242` over three matches.
- The latest T-2H job succeeded at `2026-08-08T17:50Z`, wrote two raw Kambi
  payloads and `85` snapshots, with zero errors.
- The latest raw odds payload was stored at `2026-08-08T17:49:58Z`.
- All current-cycle snapshot rows are valid prematch rows; duplicate valid
  snapshot-key groups are `0`.
- `closing_lines = 0`; CLV remains `860` missing closing line and `3` invalid
  snapshot timing rows.
- Closing workflow run `31271905639` failed at `2026-08-08T18:26Z` with
  `ModuleNotFoundError: No module named 'ullebets_v2'`, before it could fetch
  or persist any closing odds.
- The workflow is active, but no succeeding 5-minute closing run was recorded
  through `2026-08-08T18:53:50Z`.

Insight:
The normal checkpoint pipeline is operational in production. The separate
closing workflow is blocked by a reusable-runner dependency setup defect, not
by Kambi data, timing validation, or database persistence.

Remaining:

- Repair and deploy the lean shared runner, then capture a real T-30/T-10,
  materialize closing lines, and refresh CLV.
- Observe in-domain V6 selections and untouched settlement.

Next:

- Change the reusable lean runner so `ullebets_v2` is importable without
  installing the full ML dependency profile, then run targeted workflow tests
  and verify the next real closing window.

### 2026-08-04 - Current production checkpoint audit

Status: `PARTIAL`

Objective:
Verify the latest scheduled odds state and identify exactly which production
checkpoints are proven before the 8-9 August Brazil window.

Changes:

- Updated the work log, readiness checklist, and backend verification status.
- No production code, database data, or workflow configuration changed.

Tests:

```text
Read-only MongoDB audit of fixtures_canonical, market_snapshots,
raw_odds_kambi, closing_lines, clv_tracking, and job_runs
python scripts/forward_v2/ingest_unibet_odds.py --mode fixture-db --max-days-ahead 7 --dry-run
gh run list --workflow v2-odds-scheduler.yml --limit 3 --json ...
gh run list --workflow ev-shadow-forward.yml --limit 3 --json ...
```

Results:

- 10 future canonical Brazil fixtures exist; the next is Grêmio - São Paulo
  at `2026-08-08T19:00:00Z`.
- Valid persisted snapshots: T-2D `161` rows over two matches and T-1D `244`
  rows over three matches.
- No valid T-3D, T-2H, T-30, or T-10 row exists. All `248` stored T-10 rows
  are old invalid timing rows and remain excluded.
- Latest raw odds write remains `2026-07-30T00:28:39.392Z`; this is expected
  because no current fixture was due at the latest scheduler run.
- Scheduled run `30949327663` succeeded with 10 target matches, zero due
  matches, zero fetch errors, and audit/health status `ok`.
- Current Kambi dry-run linked `10/10` matches, produced `11` raw documents
  and `607` normalized offers, and returned zero errors.
- `closing_lines` remains empty, so official closing CLV is still unavailable.

Insight:
The source, fixture linkage, and scheduler empty-window behavior are currently
healthy. T-3D is not failed: the first new fixture was still about 93.5 hours
from kickoff, outside the 60-84 hour T-3D policy window.

Remaining:

- Real persisted T-3D, T-2H, T-30, T-10, closing-line, and CLV evidence.
- In-domain V6 predictions and untouched settlements.

Next:

- Inspect the first scheduler run after `2026-08-05T07:00:00Z`; it should
  persist T-3D data for Grêmio - São Paulo when GitHub Actions executes within
  the broad 24-hour checkpoint window.

### 2026-08-01 - V6 registered forward-policy activation

Status: `PARTIAL`

Objective:
Make frozen V6 scores, rather than the legacy JS EV formula or V3, the only
source for new model-specific forward selections.

Changes:

- `ev-shadow-forward.yml` now runs only the frozen V6 artifact.
- Added immutable `forward_policy_registry_v1`, preserving V5 unchanged while
  registering the exact V6 corners + away/total policy for forward testing.
- Added a policy materialization boundary from immutable `ev_model_scores` to
  immutable `forward_bets`, with policy fingerprint, source score key, timing,
  artifact, odds, probability, EV, and feature-fingerprint provenance.
- Added policy/match dedupe and an index supporting that lookup.
- Removed the production schedule from legacy `run-unibet-backtests.yml`; it
  remains manually available as `V2 Legacy EV Parity Replay`.

Tests:

```text
python -m pytest tests/v2/test_ev_forward_predictions.py tests/v2/test_ev_score_evaluation.py tests/v2/test_automation_contract.py -q
python -m pytest tests/v2/test_ev_policy_registry.py tests/v2/test_ev_forward_predictions.py tests/v2/test_ev_score_evaluation.py tests/v2/test_automation_contract.py -q
python -m pytest -q
python scripts/forward_v2/healthcheck_v2.py
python -m compileall -q src/ullebets_v2 scripts/forward_v2
python scripts/forward_v2/bootstrap_indexes.py
python scripts/forward_v2/score_ev_shadow_model.py --repo-root . --artifact models/ev/ev_scope_interaction_recency45_asof_capped_v6_shadow/ev_scope_interaction_recency45_asof_capped_v6_shadow.joblib --manifest models/ev/ev_scope_interaction_recency45_asof_capped_v6_shadow/model_manifest.json --score-only --selection-policy-registry models/ev/forward_policy_registry_v1.json --selection-policy-id v6_corners_away_total_forward_v1 --dry-run
python scripts/forward_v2/score_ev_shadow_model.py --repo-root . --artifact models/ev/ev_scope_interaction_recency45_asof_capped_v6_shadow/ev_scope_interaction_recency45_asof_capped_v6_shadow.joblib --manifest models/ev/ev_scope_interaction_recency45_asof_capped_v6_shadow/model_manifest.json --score-only --selection-policy-registry models/ev/forward_policy_registry_v1.json --selection-policy-id v6_corners_away_total_forward_v1 --now 2026-07-30T00:30:00Z --dry-run
gh workflow run ev-shadow-forward.yml --ref main
gh run watch 30717651924 --exit-status
```

Results:

- Full suite: `408 passed`.
- Healthcheck: `overall_status=ok`, zero missing/invalid workflow contracts.
- Current real-time dry-run: zero future persisted `market_snapshots`, a valid
  empty result with the new V6 policy loaded.
- Historical prematch dry-run: `319` input snapshots, `30` canonical markets,
  `48` V6 side scores, zero future-stat observations used.
- All `48` scores were excluded because Brasileirão Série A is outside V6's
  six-league training domain; registered forward selections remained `0`.
- Both scorer runs were dry-runs and made no database writes.
- Index bootstrap applied `selection_policy_match` to `forward_bets`; all 36
  collection plans completed with `0` repaired and `0` deleted documents.
- Commit `f607338` was pushed to `main`. Hosted write-mode run `30717651924`
  succeeded and loaded only V6 with `forward_policy_registry_v1` and policy
  `v6_corners_away_total_forward_v1`; `dry_run=false`.
- The hosted run had `0` future input snapshots and therefore persisted `0`
  scores/selections. This was a valid empty run, not a scorer failure.

Insight:
V6 is now the configured production forward model, but it still fails closed
outside its fitted domain. This is an orchestration activation, not new proof
that the historical `+28.65%` survives forward testing.

Remaining:

- Observe a real prematch score and immutable selection from a V6-supported
  league, then settle it and measure model-specific ROI/CLV.

Next:

- After deployment, inspect the first hosted V6 run with an in-domain fixture;
  do not use Brazil to bypass the domain contract.

### 2026-08-01 - Current legacy-EV backtest path verification

Status: `PARTIAL`

Objective:
Verify whether the V2 replacement for the original `run-unibet-backtests`
path currently performs live Kambi discovery, normalizes every available
line, and calculates the legacy EV outputs.

Changes:

- No code, database, model, or policy changes.
- Exercised the current fixture-database path against live Kambi data in
  read-only dry-run mode.

Tests:

```text
python scripts/forward_v2/build_model_snapshots.py --mode fixture-db --snapshot-mode backtest --source-workflow current-backtest-verification-2026-08-01 --max-days-ahead 7 --dry-run
```

Results:

- The exact seven-day window contained one match, Grêmio - São Paulo.
- Event linkage succeeded `1/1`; two raw payload documents and `59` normalized
  market offers were produced in memory.
- The V2-owned legacy JS EV runtime generated `108` directed line rows with
  EV details, zero source errors, and zero model errors.
- Parity, audit, and health status were all `matched`/`ok`.
- Dry-run made no database writes. Three additional future fixtures were just
  outside the exact seven-day cutoff.

Insight:
The original-style `odds -> line sides -> legacy EV` mechanism works on a
current live market. It is not the V6 model and does not prove that the legacy
EV formulas are profitable. The existing 370 historical replay rows also
lack primary EV values and settlement, so they are not a completed historical
backtest acceptance sample.

Remaining:

- Persist a non-empty scheduled `run-unibet-backtests.yml` execution and
  settle its rows from canonical outcomes.
- Keep legacy-EV output separate from V6 forward evidence and promotion.

Next:

- Inspect the next scheduled non-empty backtest run; do not rerun the live
  dry-run unless source behavior, mappings, or model runtime changes.

### 2026-08-01 - Resilient T-2H/T-30/T-10 closing policy

Status: `PARTIAL`

Objective:
Reduce missed closing coverage under delayed GitHub Actions schedules without
misreporting an earlier price as the true closing line.

Changes:

- Added `T_MINUS_30M` with a broad 15-50 minute capture window.
- Promoted T-2H collection into the hourly production checkpoint job while
  retaining its historical research classification for model evidence.
- Reserved T-30 and T-10 exclusively for the five-minute closing workflow.
- Materialized T-30 as `t30_fallback`; a later T-10 upgrades the same closing
  row to official `t10` quality.
- Prevented T-2H/T-1D or older rows from becoming closing lines when both
  near-close checkpoints are missing.
- Propagated closing quality through CLV and forward results. T-30 CLV uses
  `tracked_fallback_t30` and is excluded from official model promotion CLV.

Tests:

```text
python -m pytest tests/v2/test_checkpoint_capture.py tests/v2/test_closing_capture.py tests/v2/test_clv_tracking.py tests/v2/test_forward_results.py tests/v2/test_ev_forward_evaluation.py tests/v2/test_ev_score_evaluation.py tests/v2/test_ev_snapshot_integrity.py tests/v2/test_automation_contract.py -q
python -m pytest -q
python scripts/forward_v2/capture_closing_snapshots.py --mode fixture-db --source-workflow near-close-production-preflight --max-days-ahead 7 --dry-run
```

Results:

- Targeted checkpoint/closing/CLV/promotion tests passed `61/61`.
- Full regression suite passed `402/402`.
- Current real-time read-only preflight completed with audit and health `ok`.
  It found zero fixtures in the next seven days, so no live capture was due.
- Hosted production write-mode run `30674861895` succeeded on commit `f6a6ea0`.
  It found zero fixtures in the source horizon, persisted parity/audit/health
  reports with zero errors, and kept the closing watcher safely disabled.
- Synthetic timing contracts prove T-30 fallback creation, T-10 upgrade,
  duplicate prevention, and exclusion of fallback CLV from promotion metrics.

Insight:
A T-30 fallback improves Actions tolerance, but it is not market close. The
quality label must remain part of every closing, CLV, and promotion report.

Remaining:

- Persist a real T-2H/T-30/T-10 lifecycle on the next fixture with Kambi
  markets. Code and dry-run evidence do not replace that live proof.

Next:

- Inspect the first scheduler activation with a real future fixture and verify
  that T-30 persists even if T-10 is delayed, then verify that a later T-10
  upgrades the closing and official CLV.

### 2026-08-01 - Production odds scheduler idempotency repair

Status: `PARTIAL`

Objective:
Ensure the deployed match-aware scheduler cannot abort regular checkpoint
capture merely because the T-10 workflow is already in the requested state.

Changes:

- Made closing-workflow enable/disable transitions idempotent by reading the
  current GitHub workflow state before applying a change.
- Added an automation contract regression for the no-op state path.
- Deployed the repair on `main@cdb83b9`.

Tests:

```text
python -m pytest tests/v2/test_automation_contract.py tests/v2/test_closing_watch.py tests/v2/test_checkpoint_capture.py tests/v2/test_closing_capture.py tests/v2/test_closing_downstream.py tests/v2/test_clv_tracking.py -q
python -m pytest -q
gh workflow run v2-odds-scheduler.yml --ref main -f lookahead_hours=2 -f days_ahead=7 -f dry_run=false
gh run watch 30673575119 --exit-status
```

Results:

- The previous scheduled run `30672553536` failed with GitHub HTTP `403`
  because it tried to disable an already disabled workflow.
- Targeted closing/checkpoint tests passed `44/44`; the full suite passed
  `394/394`.
- Hosted production write-mode run `30673575119` completed all steps.
- The current workflow state was `disabled_manually`; the new path treated it
  as a successful no-op and continued to checkpoint capture.
- With no fixture inside the current watch window, the persisted checkpoint
  job `0e4b84a64e4f44eb82412b5ba0753ed8` correctly finished `succeeded` with
  `0` due matches, `0` errors, and audit/health status `ok`.

Insight:
GitHub workflow enable/disable commands are not idempotent. State inspection
must precede mutation or an expected disabled state can suppress unrelated
checkpoint collection.

Remaining:

- The next real fixture window must still prove automatic enablement, valid
  T-10 capture, closing-line materialization, and CLV refresh.

Next:

- Inspect the first scheduler run with a fixture inside two hours, then verify
  persisted T-10, closing, and CLV evidence without simulating time.

### 2026-08-01 - Scheduled forward-scoring runtime audit

Status: `VERIFIED`

Objective:
Answer whether the current model, match-data, statistics, and odds lifecycle is
fully operational using the latest persisted and hosted-run evidence.

Changes:

- Pinned the frozen model runtime dependencies in `pyproject.toml`.
- Changed enrichment persistence to use 200-operation bulk batches.
- Updated the local ignored `.env.local` target from `app` to `ullebets_v2`.
- Fetched and stored the latest completed match dates for all seven followed
  leagues.

Tests:

```text
gh run list --limit 20 --json databaseId,name,workflowName,status,conclusion,event,createdAt,updatedAt,headSha,url
gh run view 30668128118 --log-failed
gh run watch 30672830616 --exit-status
python -m pytest -q
python scripts/forward_v2/ingest_fixtures_window.py --mode live --start-date 2026-05-16 --end-date 2026-05-24 --source-workflow production-latest-completed-2026-08-01
python scripts/forward_v2/ingest_fixtures_window.py --mode live --date 2026-07-31 --source-workflow production-latest-completed-2026-08-01
python scripts/forward_v2/backfill_match_enrichment.py --source-mode db --start-date 2026-05-18 --end-date 2026-05-24 --source-workflow production-latest-completed-rebuild-2026-08-01
```

Results:

- Latest scheduled `V2 EV Shadow Forward` run `30668128118` failed on
  `main@69e6455`.
- All four frozen scorer invocations reject the hosted runtime: manifests
  expect `numpy 2.2.2` and `pandas 2.2.3`; the unpinned install produced
  `numpy 2.5.1` and `pandas 3.0.5`.
- The shared workflow runner was inspected and its existing contract tests
  prove scheduled jobs strip command-template `--dry-run`; the earlier claim
  that production scoring was forced to dry-run was incorrect.
- Exact runtime pins now match all frozen manifests: `numpy 2.2.2`,
  `pandas 2.2.3`, `joblib 1.5.0`, and `scikit-learn 1.7.1`.
- Production fixture ingest stored 181 canonical fixtures for 16-24 May and 6
  for 31 July, with zero unmatched fixture identities.
- The first 39-match enrichment fetched every required source successfully but
  exposed one CosmosDB timeout on a single 10,085-operation canonical bulk.
- Raw statistics, incidents, shotmaps, results, and canonical results were
  preserved for all 39 affected matches. Batched canonical rebuilding then
  completed successfully from raw without refetching sources.
- Across the latest completed date per league: 41/41 matches have all four raw
  enrichment payload families, scored canonical results, and exactly 27
  corners/shots/shots-on-goal period/scope rows. There are 1,107 primary rows,
  zero duplicate primary keys, and zero missing actual values.
- Full regression suite: `394 passed`.
- Hosted run `30672830616` completed successfully in write mode on
  `main@f188c52`; V3, V4, V5, and V6 each returned `status=ok`.
- All four scorers returned zero canonical markets because no current upcoming
  model-ready markets existed. This is a valid empty production result, not a
  dry-run or source failure.

Insight:
The frozen model correctly fails closed on runtime drift. Production workflow
write mode was already correct; reproducible dependency pinning was the actual
scorer defect. Large historical enrichment batches also require bounded bulk
writes on CosmosDB even though normal daily windows are smaller.

Remaining:

- Prove one hosted scoring write before kickoff on an in-domain fixture.

Next:

- Wait for an in-domain prematch fixture, then verify the first persisted score
  and eventual untouched settlement without changing the frozen policy.

### 2026-07-31 - Match-aware GitHub Actions odds scheduling

Status: `VERIFIED`

Objective:
Retain GitHub Actions while avoiding permanent five- and ten-minute polling.

Changes:

- One hourly workflow now captures production T-3D/T-2D/T-1D checkpoints.
- The same workflow enables `run-unibet-closing.yml` only when an uncaptured
  fixture exists within two hours and disables it otherwise.
- The T-10 watcher keeps five-minute precision only during that active match
  window and still captures at most one valid T-10 snapshot per match.
- T-12H/T-2H remain available for manual research but are excluded from the
  production schedule.
- Scheduler and closing jobs use a lean `pymongo` runtime instead of installing
  the full ML dependency set on every check.

Tests:

```text
python -m pytest -q
python scripts/forward_v2/plan_closing_watch.py --lookahead-hours 2
```

Results:

- `392 passed`.
- A clean virtual environment containing only `pymongo` imported the planner,
  checkpoint, and closing CLIs successfully.
- The real read-only planner check against `ullebets_v2` returned
  `action=disable`, with zero fixtures in the next two hours.
- GitHub dry-run
  [30667410766](https://github.com/ulle73/ullebets-prod/actions/runs/30667410766)
  completed in 14 seconds with zero due targets and no workflow-state change.
- GitHub write/state run
  [30667457674](https://github.com/ulle73/ullebets-prod/actions/runs/30667457674)
  completed in 14 seconds and disabled the T-10 workflow because no fixture
  was due within two hours.
- Official runner dependencies were updated to `actions/checkout@v7`,
  `actions/setup-python@v7`, and `actions/setup-node@v7` after the first hosted
  run exposed the Node 20 deprecation warning.
- Final v7 hosted dry-run
  [30667644513](https://github.com/ulle73/ullebets-prod/actions/runs/30667644513)
  completed in 17 seconds with zero annotations. At verification time the
  match-aware scheduler was active, the T-10 workflow was disabled, and the
  manual checkpoint workflow had no cron schedule.

Insight:
GitHub Actions cannot create dynamic future cron events per fixture. Toggling a
short-interval workflow from an hourly fixture-aware planner is the closest
reliable Actions-native equivalent without wasting 288 full runs every day.

Remaining:

- The enable/capture/disable lifecycle still needs persisted proof from the
  next real fixture window.

Next:

- Inspect the next hourly planner activation and subsequent valid T-10 capture.

### 2026-07-31 - T-10 scheduler ownership and release verification

Status: `VERIFIED`

Objective:
Make the deployed scheduler, rather than a manual monitor, own repeated odds
capture and closing/CLV updates.

Changes:

- The regular checkpoint workflow captures all configured horizons except
  `T_MINUS_10M`.
- The five-minute closing workflow exclusively owns `T_MINUS_10M` to prevent
  a checkpoint race from suppressing closing-line materialization.
- A successful closing-line materialization now refreshes CLV tracking and
  forward results in the same workflow.
- Pytest uses importlib mode so the complete V1 and V2 suites can be collected
  together despite duplicate test basenames.

Tests:

```text
python -m pytest -q
```

Results:

- `386 passed`.
- Targeted checkpoint, closing downstream, and workflow contract tests:
  `23 passed`.
- `git diff --check` found no whitespace errors.
- Feature commits `7557729` and `6009db9` were merged without conflicts in a
  clean worktree based on `origin/main`; the merged checkout also passed
  `386/386` tests.
- `main` was pushed at `5aae938`; GitHub registered all 24 V2 workflows as
  active.
- Repository secrets `MONGODB_URI`, `RAPIDAPI_KEYS`, and the compatibility
  `RAPIDAPI_KEY` were configured from the ignored local environment without
  committing or printing their values.
- GitHub Actions run
  [30647673244](https://github.com/ulle73/ullebets-prod/actions/runs/30647673244)
  completed successfully on `main` in 1m45s,
  proving repository checkout, dependency installation, Mongo connectivity,
  fixture-database inspection, and the V2 healthcheck command in the hosted
  runner environment.

Insight:
The backend code already contained the capture mechanisms, but an undeployed
workflow and overlapping T-10 ownership made the live behavior unreliable.
The closing job is now the single T-10 owner and its derived outputs are part
of the same automated path.

Remaining:

- A future live fixture is still required to prove a persisted production
  T-10 snapshot, closing line, and CLV row end to end.

Next:

- Inspect the next scheduled real T-10 job run and its persisted snapshots,
  closing lines, CLV tracking, and forward results rather than running another
  manual polling loop.

### 2026-07-31 - Brazil post-match completion and missed T-10 audit

Status: `PARTIAL`

Objective:
Verify the final post-match chain and determine whether any real T-10,
closing-line, or CLV evidence was persisted.

Changes:

- Refreshed live match enrichment for source date `2026-07-30`.
- Refreshed forward settlement, CLV tracking, and forward results.
- Stopped the obsolete heartbeat after the final T-10 window was missed.

Tests:

```text
python scripts/forward_v2/ingest_match_enrichment.py --mode live --fixture-source db --date 2026-07-30 --source-workflow postmatch-final-live
python scripts/forward_v2/settle_forward_bets.py --source-workflow postmatch-final-live
python scripts/forward_v2/refresh_clv_tracking.py --mode paths-or-db
python scripts/forward_v2/refresh_forward_results.py
```

Results:

- Final match `Coritiba 0-1 Cruzeiro` has raw statistics, incidents, shotmap,
  result, canonical result, 252 canonical stat rows, and 27 primary-stat rows.
- Its 9 forward rows settled: 4 wins and 5 losses.
- Across all 67 current forward rows: 64 settled, 3 timing-excluded, 26 wins,
  and 38 losses.
- The five timing-valid EV shadow rows settled at 2 wins, 3 losses, and
  `-1.17` units (`-23.40%` descriptive ROI). They are Brazilian
  out-of-domain diagnostics, not valid V6 forward evidence.
- There are 0 valid T-10 snapshots, 0 closing lines, 0 tracked CLV rows, and 0
  duplicate snapshot-key groups.
- CLV remains 64 `missing_closing_line` and 3 `invalid_snapshot_timing`.

Insight:
The post-match backend works, but the closing acceptance failed operationally,
not mathematically. A local uncommitted workflow schedule and a delayed
thread heartbeat are not a production scheduler.

Remaining:

- Deploy a real scheduler.
- Capture a future T-10 window.
- Materialize closing odds and calculate CLV.

Next:
Select the next fixture with active Kambi markets only after the closing job is
running in the actual execution environment.

### 2026-07-30 - Real T-10, closing, and CLV preflight

Status: `PARTIAL`

Objective:
Prepare and monitor the first non-simulated T-10 capture through closing-line
materialization and CLV refresh.

Changes:

- Closing and CLV dry-runs now read the real V2 database while remaining
  write-free.
- Manual closing workflow labels no longer crash parity reporting.
- Heartbeat `ullebets-v2-postmatch-pass-30-juli` now covers the actual T-10
  windows and post-match follow-ups on 30-31 July.

Tests:

```text
python -m pytest tests/v2/test_checkpoint_capture.py tests/v2/test_closing_capture.py tests/v2/test_clv_tracking.py tests/v2/test_config_and_safety.py -q
python scripts/forward_v2/capture_closing_snapshots.py --mode fixture-db --source-workflow manual-t10-preflight --date 2026-07-30 --date 2026-07-31 --dry-run
python scripts/forward_v2/refresh_clv_tracking.py --mode paths-or-db --dry-run
```

Results:

- `27/27` targeted tests pass.
- Six future Brazil fixtures are present.
- Four kick off at `2026-07-30T18:00:00Z`, one at `22:30:00Z`, and one at
  `2026-07-31T00:30:00Z`.
- Current target history contains `319` valid T-2D/T-1D market snapshots.
- Current targets contain `31` forward bets, `0` closing lines, and `31`
  persisted CLV rows waiting on a closing line.
- Full CLV dry-run reads `67` tracked bets: `64` missing closing lines and `3`
  excluded for invalid snapshot timing.
- Preflight correctly selects `0` due matches before the first T-10 window.
- A later real-time check at `2026-07-30T23:39Z` found that five of the six
  fixture windows had passed with `0` valid T-10 snapshots and `0` closing
  lines. The final fixture starts at `2026-07-31T00:30Z`.

Insight:
The current zero closing/CLV coverage is not a database failure, but the first
five live windows were missed by the scheduled heartbeat. The final current
acceptance window opens at approximately `2026-07-31T00:15Z`.

Remaining:

- Capture a real due target without `--now` or `--dry-run`.
- Prove raw Kambi, valid T-10 snapshots, closing lines, and refreshed CLV in
  `ullebets_v2`.

Next:
The heartbeat now polls every five minutes through the final live T-10 window.
Run the real write path there and update this log only from persisted evidence.

### 2026-07-30 - End-to-end app readiness checklist

Status: `VERIFIED`

Objective:
Create one saved checkbox view showing what already works and every remaining
requirement before the complete app can be considered production-ready.

Changes:

- Added `docs/app-readiness-checklist.md`.
- Added the checklist to the mandatory `AGENTS.md` reading order.
- Linked the checklist from README and this work log.
- Applied a strict rule: only fully evidenced behavior receives `[x]`.

Results:

- Backend foundation, tested live ingest, canonical enrichment, odds ingest,
  analysis, settlement mechanics, audits, and model artifacts are checked.
- Live T-10, closing/CLV, in-domain V6 evidence, full output parity, standalone
  V2 runtime, frontend, deployment, alerting, and operational acceptance remain
  unchecked with short reasons.

Insight:
The backend is substantially implemented, but the complete app is not ready.
The remaining work is now visible without reading the full technical reports.

Next:
Update the same checklist whenever new runtime evidence changes a readiness
statement.

### 2026-07-30 - Persistent work log and agent protocol

Status: `VERIFIED`

Objective:
Create one durable first-read log so future work does not repeat expensive
tests or lose negative findings.

Changes:

- Added root `AGENTS.md`.
- Added this `docs/work-log.md`.
- Added the mandatory reading order and log link to `README.md`.
- Standardized evidence vocabulary and required log-entry fields.

Verification:

- Confirmed `AGENTS.md` and `docs/work-log.md` exist.
- Confirmed README links resolve locally.
- Confirmed the work log points to both detailed status documents.

Insight:
The project already had detailed reports, but no single mandatory entry point
that told a new agent what not to rerun.

Next:
Every later code, data, configuration, or runtime-verification session must
append or update an entry before completion.

### 2026-07-30 - Experiment 077 exact-as-of HGB

Status: `REJECTED`

Objective:
Test whether a genuinely nonlinear model family beats V6 after applying the
final leakage-safe snapshot-as-of contract.

Test:

```powershell
python scripts/offline_v2/run_ev_exact_asof_hgb_challenger.py `
  --bootstrap-iterations 100000
```

Results:

- Exact V6/HGB prediction universe: 8,822/8,822.
- Timing, forbidden-feature, duplicate-key, and universe violations: 0.
- HGB corner away/total: 424 bets, -8.42%, 2/6 positive windows.
- Residual HGB: 275 bets, -12.20%, 1/6 positive windows.
- Both paired intervals versus V6 were entirely negative.
- Full V2 regression suite: 355 passed.

Insight:
Nonlinear boosting is materially worse than regularized logistic V6 on the
corrected feature contract. More model complexity is not the missing edge.

Artifacts:
`data/v2/ev_model/experiment_077_exact_asof_hgb/`.

### 2026-07-30 - Experiments 075-076 combined microstructure

Status: `REJECTED`

Objective:
Combine snapshot movement and simultaneous alternate-line ladder information
without using future snapshots or current-window outcomes.

Results:

- Rebuilt movement and ladder matrices matched cached 14,033-row artifacts.
- All model prediction universes matched at 8,822 rows.
- 90% V6 / 5% movement / 5% ladder: 146 bets, +31.97%.
- Paired improvement versus V6: +3.31 ROI points, 95% interval -1.63 to +9.01.
- Prequential version: 147 bets, +30.91%.
- Prequential paired interval: -2.08 to +7.35.
- Neither variant proved incremental edge.

Insight:
Microstructure improves calibration slightly, but nearly every selected bet
already belongs to V6. It is a calibration shadow, not a new betting policy.

Artifacts:

- `data/v2/ev_model/experiment_075_combined_microstructure/`
- `data/v2/ev_model/experiment_076_prequential_combined_microstructure/`

### 2026-07-30 - Live timing, enrichment, and score-domain audit

Status: `PARTIAL`

Objective:
Verify only the remaining live/post-match lifecycle items for the Brazil
window.

Results:

- Four finished matches enriched successfully.
- A transport `TimeoutError` was normalized into the existing fallback path.
- Three post-freeze odds rows were excluded from settlement, ROI, and CLV.
- Real T-10 closing capture remains unproven.
- Direct V6 evaluator dry-run found 48/48 scores outside the training domain.
- V6 in-domain scores, selections, settlements, ROI, and CLV: all 0.

Insight:
Brazil data proves pipeline mechanics but cannot prove the European/Australian
model. Domain filtering is correctly failing closed.

### 2026-07-28 - V2 backend acceptance pass

Status: `VERIFIED`

Objective:
Exercise the V2 backend chain against the real `ullebets_v2` database.

Results:

- Support sync, fixture ingest, finished-match enrichment, teamprofiles, odds
  ingest, normalized offers, model snapshots, analysis, exports, and forward
  persistence completed.
- Six of six tested upcoming fixtures linked to Kambi events.
- Empty source dates were treated as valid empty responses rather than system
  failures.

Detailed evidence:
[v2-backend-verification-status.md](v2-backend-verification-status.md).

## Entry template

Copy this section for future work and insert the new entry above older entries.

````markdown
### YYYY-MM-DD - Short title

Status: `VERIFIED|PARTIAL|FAILED|UNPROVEN|BLOCKED|REJECTED`

Objective:
What was being proved or changed.

Changes:
- Files, collections, jobs, or configuration changed.

Tests:
```text
exact command or scenario
```

Results:
- Exact counts, pass/fail state, and important errors.

Insight:
What became known that was not known before.

Remaining:
- What is still unproven or blocked.

Next:
- The next justified test, not a generic wish list.
````
