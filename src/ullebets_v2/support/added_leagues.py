"""Leagues followed since the test of 218 was locked on seven leagues, 26 December 2026. League key and its id at SofaScore.

218 bets on them, but their prices never reach its weights or its proof (train_average_model.py). The old formulas only know
the seven leagues, and every match costs their journal about 30 MB, so they skip the added ones (resume_checkpoint_processing.py).
The leagues have no team list in leagues-and-teams.json: with one the models would give them a name of their own, which 306 advised against.
"""
ADDED_LEAGUES = {"championship": 18, "eredivisie": 37}
