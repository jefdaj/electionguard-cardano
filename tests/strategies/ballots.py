from hypothesis import strategies as st
from .contest_dicts import example_contest_dicts
from .manifests import manifest_from_contests


"""
Interactive usage:
    manifests_with_ballots().example()
"""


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
# TODO start from manifest rather than contests?
@st.composite
def ballots(draw, contests: list[dict], *, allow_undervote=False):
    "One random vote per contest. Contests correspond to a manifest here."
    ballot = []
    for c in contests:
        if allow_undervote and draw(st.booleans()):
            continue
        ballot.append({
            'question': c['question'],
            'answer': draw(st.sampled_from(c['answers'])),
        })
    return ballot


@st.composite
def manifests_with_ballots(
    draw,
    contests=example_contest_dicts(min_size=1),
    *,
    allow_undervote=False
):
    "A random manifest and random list of ballots consistent with it."
    cs = draw(contests)
    m  = manifest_from_contests(cs),
    bs = draw(ballots(cs, allow_undervote=allow_undervote))
    return (m, bs)
