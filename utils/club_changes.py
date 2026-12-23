"""Attribute a player's season to them after an offseason club change.

Season aggregates -- Wheelo workbook rows, ``match_ratings_<year>.csv`` -- are
keyed by ``(Player, Team)`` because that is how the season was actually played.
The current squad lists, by contrast, carry a player at their NEW club as soon
as a trade or free-agency move lands. Every join between the two therefore
misses every player who moved: they land in the roster with ``Matches = 0`` and
no rating, and the dashboard renders them as "NA" at their new club.

``fill_club_changes`` repairs those rows by falling back to the player's name
alone, with one deliberate restriction -- see the docstring.
"""

from __future__ import annotations


def fill_club_changes(target_df, agg, value_cols, indicator_col, name_col="Player"):
    """Backfill ``value_cols`` for roster rows the ``(Player, Team)`` join missed.

    Only applies where the name identifies exactly one player on BOTH sides.
    The 2026 lists carry two different Max Kings -- St Kilda's (born 2000, 84
    games) and a 2007-born Sydney listee -- and a name-only match would hand
    one of them the other's season. When a name is ambiguous the row is left
    untouched rather than guessed at, so an unresolved mover shows no season
    rather than someone else's.

    Args:
        target_df: roster frame, already left-merged with ``agg`` on
            ``(Player, Team)``, so the aggregate columns are present but NaN
            for unmatched rows. Mutated in place.
        agg: the season aggregate, one row per ``(Player, Team)``.
        value_cols: aggregate columns to copy across.
        indicator_col: the column whose NaN marks a row as unmatched.
        name_col: the player-name column, present in both frames.

    Returns:
        ``target_df``, for chaining.
    """
    if target_df.empty or agg.empty or indicator_col not in target_df.columns:
        return target_df

    # Names appearing exactly once in the season aggregate...
    agg_once = agg[~agg[name_col].duplicated(keep=False)]
    if agg_once.empty:
        return target_df
    # ...and exactly once in the target roster.
    counts = target_df[name_col].value_counts()
    unique_names = set(counts[counts == 1].index)
    lookup = agg_once[agg_once[name_col].isin(unique_names)].set_index(name_col)
    if lookup.empty:
        return target_df

    missing = target_df[indicator_col].isna()
    if not missing.any():
        return target_df
    idx = target_df.index[missing]
    sel = idx[target_df.loc[idx, name_col].isin(lookup.index).to_numpy()]
    if len(sel) == 0:
        return target_df

    src_names = target_df.loc[sel, name_col]
    for col in value_cols:
        if col in lookup.columns:
            target_df.loc[sel, col] = lookup.loc[src_names, col].to_numpy()
    return target_df
