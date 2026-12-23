"""Tests for the offseason club-change backfill.

Season aggregates are keyed by (Player, Team) because that is how the season
was played; current squad lists carry a player at their NEW club the moment a
trade lands. Without a fallback those players show no season at all and the
dashboard renders them as "NA" at the new club.
"""

import pandas as pd

from utils.club_changes import fill_club_changes


def _agg(rows):
    return pd.DataFrame(rows, columns=["Player", "Team", "Matches_mr", "Rating_mr"])


def _roster(rows):
    df = pd.DataFrame(rows, columns=["Player", "Team"])
    df["Matches_mr"] = pd.NA
    df["Rating_mr"] = pd.NA
    return df


def test_backfills_a_player_who_changed_clubs():
    agg = _agg([("Lachie Neale", "Brisbane", 27, 14.17)])
    roster = _roster([("Lachie Neale", "Collingwood")])

    out = fill_club_changes(roster, agg, ["Matches_mr", "Rating_mr"], "Matches_mr")

    assert out.loc[0, "Matches_mr"] == 27
    assert out.loc[0, "Rating_mr"] == 14.17


def test_leaves_rows_the_team_join_already_matched():
    agg = _agg([("Nick Daicos", "Collingwood", 24, 15.0)])
    roster = _roster([("Nick Daicos", "Collingwood")])
    roster.loc[0, "Matches_mr"] = 24  # the (Player, Team) merge already filled it
    roster.loc[0, "Rating_mr"] = 15.0

    out = fill_club_changes(roster, agg, ["Matches_mr", "Rating_mr"], "Matches_mr")

    assert out.loc[0, "Matches_mr"] == 24


def test_refuses_to_guess_when_two_players_share_a_name():
    """The 2026 lists carry two different Max Kings.

    St Kilda's (born 2000) played the season; Sydney's (born 2007) has never
    played a senior game. A name-only match would hand the teenager the other
    man's season, so an ambiguous name must be left alone.
    """
    agg = _agg([("Max King", "St Kilda", 1, 0.6)])
    roster = _roster([("Max King", "St Kilda"), ("Max King", "Sydney")])
    roster.loc[0, "Matches_mr"] = 1  # St Kilda's matched on (Player, Team)
    roster.loc[0, "Rating_mr"] = 0.6

    out = fill_club_changes(roster, agg, ["Matches_mr", "Rating_mr"], "Matches_mr")

    assert out.loc[0, "Matches_mr"] == 1
    assert pd.isna(out.loc[1, "Matches_mr"]), "Sydney's Max King must stay empty"


def test_refuses_when_the_aggregate_itself_is_ambiguous():
    agg = _agg([("Sam Smith", "Carlton", 10, 8.0), ("Sam Smith", "Essendon", 12, 9.0)])
    roster = _roster([("Sam Smith", "Geelong")])

    out = fill_club_changes(roster, agg, ["Matches_mr", "Rating_mr"], "Matches_mr")

    assert pd.isna(out.loc[0, "Matches_mr"])


def test_no_op_on_empty_inputs():
    agg = _agg([("A B", "Carlton", 5, 7.0)])
    empty = _roster([]).iloc[0:0]

    assert fill_club_changes(empty, agg, ["Matches_mr"], "Matches_mr").empty
    assert fill_club_changes(_roster([("A B", "Geelong")]), agg.iloc[0:0],
                             ["Matches_mr"], "Matches_mr")["Matches_mr"].isna().all()
