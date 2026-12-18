from hypothesis import strategies as st
from egc import EgcVote, EgcBallot
from .contest_dicts import example_contest_dicts, example_contest_dict_lists
from .manifests import manifest_from_contests


"""
Interactive usage:

>>> from pprint import pprint
>>> pprint( manifest_ballot_pairs().example() )
(EgcManifest(contests=[EgcContest(type=<EgcContestType.office: 'office'>,
                                  question='Great Khan',
                                  answers=['Genghis Khan (Temüjin)',
                                           'Ögedei Khan',
                                           'Möngke Khan',
                                           'Kublai Khan',
                                           'Güyük Khan']),
                       EgcContest(type=<EgcContestType.office: 'office'>,
                                  question='President of the United States',
                                  answers=['Selina Meyer',
                                           'Jonah Ryan',
                                           "Bill O'Brien",
                                           'Tom James']),
                       EgcContest(type=<EgcContestType.office: 'office'>,
                                  question='Jury Foreman',
                                  answers=['Juror 1',
                                           'Juror 8',
                                           'Juror 3',
                                           'Juror 4']),
                       EgcContest(type=<EgcContestType.office: 'office'>,
                                  question='Archon of Athens',
                                  answers=['Pericles',
                                           'Cleisthenes',
                                           'Themistocles',
                                           'Aristides the Just',
                                           'Solon'])]),
 EgcBallot(votes=[EgcVote(question='Great Khan', answer='Möngke Khan'),
                  EgcVote(question='President of the United States',
                          answer="Bill O'Brien"),
                  EgcVote(question='Jury Foreman', answer='Juror 3'),
                  EgcVote(question='Archon of Athens', answer='Cleisthenes')]))

"""

@st.composite
def votes(
        draw,
        *,
        contest=None,
    ):
    "One random (question, answer) pair drawn from a particular contest."
    if contest is None:
        contest = draw(example_contest_dicts())
    answer = draw(st.sampled_from(contest['answers']))
    return EgcVote(question=contest['question'], answer=answer)


# TODO allow_undervote
@st.composite
def ballots(
        draw,
        *,
        contests=None,
        allow_undervote=False,
    ):
    "One ballot with a random vote per contest. Contests correspond to a manifest."
    if contests is None:
        contests = draw(example_contest_dict_lists(min_size=1))
    ballot = []
    for c in contests:
        if allow_undervote and draw(st.booleans()):
            continue
        ballot.append(
            draw(votes(contest=c))
        )
    ballot = tuple(ballot)
    return EgcBallot(votes=ballot)


@st.composite
def manifest_ballot_pairs(
    draw,
    *,
    contests=example_contest_dict_lists(min_size=1),
    allow_undervote=False
):
    "A random manifest and a single ballot consistent with it."
    cs = draw(contests)
    m = manifest_from_contests(cs)
    b = draw(ballots(
        contests=cs,
        allow_undervote=allow_undervote
    ))
    return (m, b)


@st.composite
def ballot_lists(
        draw,
        *,
        # contests=example_contest_dict_lists(min_size=1),
        contests=None,
        allow_undervote=False,
        min_size=1,
        max_size=5
    ):
    "Many ballots for the same contests."
    if contests is None:
        cs = draw(contests)
    else:
        cs = contests
    bs = draw(st.lists(
        ballots(contests=cs, allow_undervote=allow_undervote),
        min_size=min_size,
        max_size=max_size,
    ))
    return bs


@st.composite
def manifest_ballot_list_pairs(
    draw,
    *,
    contests=example_contest_dict_lists(min_size=1),
    allow_undervote=False,
    min_ballots=1,
    max_ballots=5,
):
    "A random manifest and list of ballots consistent with it."
    cs = draw(contests)
    m  = manifest_from_contests(cs)
    bs = draw(ballot_lists(
        contests=cs,
        allow_undervote=allow_undervote,
        min_size=min_ballots,
        max_size=max_ballots,
    ))
    return (m, bs)
