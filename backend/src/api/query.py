from fastapi import Query

from src.constants import CURR_YEAR, FIRST_SEASON

active_query = Query(None, description="Whether the team has played in the last year.")

ascending_query = Query(
    None,
    description="Whether to sort the returned values in ascending order. Default is ascending",
)

country_query = Query(
    None, description="Capitalized country name, e.g. `USA` or `Canada`."
)

district_query = Query(
    None, description="District or region code as published by FTCScout."
)

elim_query = Query(None, description="Whether the match is an elimination match.")

event_query = Query(None, description="Event key, e.g. `2025AEDUS1`.")

event_type_query = Query(
    None, description="Event type as published by FTCScout, e.g. `Qualifier`."
)

limit_query = Query(
    None,
    ge=1,
    le=1000,
    description="Maximum number of events to return. Default is 1000.",
)

match_query = Query(None, description="Match key, e.g. `2025AEDUS1_qm1`.")

metric_query = Query(
    None,
    description="How to sort the returned values. Any column in the table is valid.",
)

offset_query = Query(None, ge=0, description="Offset from the first result to return.")
state_query = Query(None, description="Capitalized two-letter state code, e.g. `NC`.")

team_query = Query(None, ge=0, lt=100000, description="FTC team number, e.g. 34237.")

week_query = Query(
    None,
    ge=0,
    le=8,
    description="Internal week marker: 0 for regular events, 8 for FIRST Championship.",
)

year_query = Query(
    None,
    ge=FIRST_SEASON,
    le=CURR_YEAR,
    description="FTC season starting year, e.g. 2025 for 2025-2026.",
)
