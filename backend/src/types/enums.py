from enum import Enum


class MatchWinner(str, Enum):
    RED = "red"
    BLUE = "blue"
    TIE = "tie"


class MatchStatus(str, Enum):
    UPCOMING = "Upcoming"
    COMPLETED = "Completed"


class CompLevel(str, Enum):
    INVALID = "invalid"
    QUAL = "qm"
    SEMI = "sf"
    FINAL = "f"
    DOUBLE_ELIM = "de"


class EventStatus(str, Enum):
    INVALID = "Invalid"
    UPCOMING = "Upcoming"
    ONGOING = "Ongoing"
    COMPLETED = "Completed"


class EventType(str, Enum):
    INVALID = "invalid"
    SCRIMMAGE = "Scrimmage"
    LEAGUE_MEET = "LeagueMeet"
    QUALIFIER = "Qualifier"
    LEAGUE_TOURNAMENT = "LeagueTournament"
    CHAMPIONSHIP = "Championship"
    FIRST_CHAMPIONSHIP = "FIRSTChampionship"
    SUPER_QUALIFIER = "SuperQualifier"
    OFFSEASON = "OffSeason"
    PREMIER = "Premier"
    KICKOFF = "Kickoff"
    WORKSHOP = "Workshop"
    DEMO_EXHIBITION = "DemoExhibition"
    VOLUNTEER_SIGNUP = "VolunteerSignup"
    PRACTICE_DAY = "PracticeDay"
    INNOVATION_CHALLENGE = "InnovationChallenge"
    OTHER = "Other"

    def is_champs(self: "EventType") -> bool:
        return self == EventType.FIRST_CHAMPIONSHIP
