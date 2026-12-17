from hypothesis import strategies as st
from egc import EgcBallot
from .contest_dicts import example_contest_dicts
from .manifests import manifest_from_contests


"""
Interactive usage:

>>> from pprint import pprint
>>> pprint(s.manifest_ballot_list_pairs().example())
(EgcManifest(contests=[EgcContest(type=<EgcContestType.office: 'office'>,
                                  question='Kgotla Chief',
                                  answers=['Khama III',
                                           'Sechele I',
                                           'Bathoen I',
                                           'Seretse Khama']),
                       EgcContest(type=<EgcContestType.office: 'office'>,
                                  question='President of the Continental '
                                           'Congress',
                                  answers=['John Hancock',
                                           'Peyton Randolph',
                                           'Henry Laurens',
                                           'John Jay'])]),
 [EgcBallot(votes=[{'answer': 'Seretse Khama', 'question': 'Kgotla Chief'},
                   {'answer': 'John Hancock',
                    'question': 'President of the Continental Congress'}]),
  EgcBallot(votes=[{'answer': 'Khama III', 'question': 'Kgotla Chief'},
                   {'answer': 'Peyton Randolph',
                    'question': 'President of the Continental Congress'}]),
  EgcBallot(votes=[{'answer': 'Sechele I', 'question': 'Kgotla Chief'},
                   {'answer': 'Henry Laurens',
                    'question': 'President of the Continental Congress'}]),
  EgcBallot(votes=[{'answer': 'Seretse Khama', 'question': 'Kgotla Chief'},
                   {'answer': 'Peyton Randolph',
                    'question': 'President of the Continental Congress'}])])

"""

# TODO should this be named votes?
# TODO remove if unused
@st.composite
def votes(draw, contests: list[dict]):
    "One random (question, answer) pair from a given non-empty list of contests."
    contest = draw(st.sampled_from(contests))
    answer = draw(st.sampled_from(contst['answers']))
    return {
        'question': contest['question'],
        'answer': answer
    }


# TODO allow_undervote
@st.composite
def ballots(draw, contests: list[dict], *, allow_undervote=False):
    "One ballot with a random vote per contest. Contests correspond to a manifest."
    ballot = []
    for c in contests:
        if allow_undervote and draw(st.booleans()):
            continue
        ballot.append({
            'question': c['question'],
            'answer': draw(st.sampled_from(c['answers'])),
        })
    return EgcBallot(votes=ballot)


def ballot_lists(contests, *, allow_undervote=False, min_size=1, max_size=5):
    "Many ballots for the same contests."
    return st.lists(
        ballots(contests, allow_undervote=allow_undervote),
        min_size=min_size, max_size=max_size,
    )


@st.composite
def manifest_ballot_pairs(
    draw,
    contests=example_contest_dicts(min_size=1),
    *,
    allow_undervote=False
):
    "A random manifest and a single ballot consistent with it."
    cs = draw(contests)
    m = manifest_from_contests(cs)
    b = draw(ballots(cs, allow_undervote=allow_undervote))
    return (m, b)


@st.composite
def manifest_ballot_list_pairs(
    draw,
    contests=example_contest_dicts(min_size=1),
    *,
    allow_undervote=False,
    min_ballots=1,
    max_ballots=5,
):
    "A random manifest and list of ballots consistent with it."
    cs = draw(contests)
    m  = manifest_from_contests(cs)
    bs = draw(ballot_lists(
        cs, allow_undervote=allow_undervote,
        min_size=min_ballots, max_size=max_ballots,
    ))
    return (m, bs)
