from hypothesis import strategies as st
from egc import EgcBallot
from .contest_dicts import example_contest_dicts, example_contest_dict_lists
from .manifests import manifest_from_contests


"""
Interactive usage:

>>> from pprint import pprint
>>> pprint(s.manifest_ballot_list_pairs().example())
(EgcManifest(contests=[EgcContest(type=<EgcContestType.office: 'office'>,
                                  question='President of the United States',
                                  answers=['Selina Meyer',
                                           'Jonah Ryan',
                                           "Bill O'Brien",
                                           'Tom James']),
                       EgcContest(type=<EgcContestType.office: 'office'>,
                                  question='Soviet Deputy of the Petrograd '
                                           'Council',
                                  answers=['Leon Trotsky',
                                           'Nikolai Chkheidze',
                                           'Alexander Kerensky',
                                           'Matvei Skobelev']),
                       EgcContest(type=<EgcContestType.office: 'office'>,
                                  question='President of the Twelve Colonies',
                                  answers=['Laura Roslin',
                                           'Gaius Baltar',
                                           'Tom Zarek',
                                           'Wallace Gray'])]),
 [EgcBallot(votes=[{'answer': 'Jonah Ryan',
                    'question': 'President of the United States'},
                   {'answer': 'Matvei Skobelev',
                    'question': 'Soviet Deputy of the Petrograd Council'},
                   {'answer': 'Gaius Baltar',
                    'question': 'President of the Twelve Colonies'}]),
  EgcBallot(votes=[{'answer': 'Selina Meyer',
                    'question': 'President of the United States'},
                   {'answer': 'Nikolai Chkheidze',
                    'question': 'Soviet Deputy of the Petrograd Council'},
                   {'answer': 'Wallace Gray',
                    'question': 'President of the Twelve Colonies'}]),
  EgcBallot(votes=[{'answer': 'Selina Meyer',
                    'question': 'President of the United States'},
                   {'answer': 'Matvei Skobelev',
                    'question': 'Soviet Deputy of the Petrograd Council'},
                   {'answer': 'Tom Zarek',
                    'question': 'President of the Twelve Colonies'}])])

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
    return {
        'question': contest['question'],
        'answer': answer
    }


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
