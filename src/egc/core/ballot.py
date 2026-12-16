import electionguard as eg
from .utils import make_log_call
import logging


"""Basic ballot handling to support demo elections.
"""


LOG = logging.getLogger(__name__)
LOG_CALL = make_log_call(log_fn=LOG.debug)


def _reverse_lookup(dct: dict, val: str):
    for (k, v) in dct.items():
        if v == val:
            return k
    raise KeyError(f'no key found with val "{str}"') # TODO ValueError? Something else?


def _question_strs_by_id(manifest: eg.Manifest) -> dict[str, str]:
    """Map contest object ids : string names (questions).
    For example:
      {'office-juryforeman': 'Jury Foreman'}
    """
    questions = {}
    for c in manifest.contests:
        questions[c.object_id] = c.name
    return questions


def _answer_strs_by_id(manifest: eg.Manifest) -> dict[str, str]:
    """Map candidate object id: string name across all contests.
    For example:
        {'candidate-juror1': 'Juror 1', 'candidate-juror8': 'Juror 8'}
    """
    answers = {}
    for c in manifest.candidates:
        names = [
            t.value for t in c.name.text
            if t.language == "en"
        ]
        assert len(names) == 1, f'failed to find english name for "{c}"'
        answers[c.object_id] = names[0]
    return answers


def _answer_ids_by_question_id(manifest: eg.Manifest) -> dict[str, list[str]]:
    """Map questions : lists of valid answers.
    These are all object IDs, not strs.
    For example:
        {'office-juryforeman': ['candidate-juror1', 'candidate-juror8']}
    """
    answers = {}
    for c in manifest.contests:
        name = c.name
        # LOG.debug(f'contest name: {name}')
        answers[c.object_id] = [
            b.object_id.replace('-selection', '')
            for b in c.ballot_selections
        ]
    return answers


def _answer_strs_by_question_str(manifest: eg.Manifest) -> dict[str, list[str]]:
    """Map questions : lists of valid answers, all as strs.
    For example:
        {'Jury Foreman': ['Juror 1', 'Juror 8']}
    """
    q_strs = _question_strs_by_id(manifest)
    a_strs = _answer_strs_by_id(manifest)
    q_to_a = _answer_ids_by_question_id(manifest)
    return {
        q_strs[q] : [a_strs[a] for a in _as]
        for (q, _as) in q_to_a.items()
    }


# def _find_contest_id(manifest: eg.Manifest, question_str: str) -> Optional[str]:
#     LOG_CALL()
#     LOG.debug(f'question_str: "{question_str}"')
#     # TODO handle multiple contests
#     assert len(manifest.contests) == 1, "invalid manifest (wrong number of contests)"
#     contest = manifest.contests[0]
#     LOG.debug(f'contest: {contest}')
#     if contest.name == question_str:
#         return contest.object_id
#     else:
#         raise Exception(f'No such question in manifest: "{answer}"')
# 

# def _find_answer_id(manifest: eg.Manifest, answer_str: str) -> Optional[str]:
#     LOG_CALL()
#     LOG.debug(f'answer_str: "{answer_str}"')
#     candidate_name_en = eg.Language(language='en', value=answer_str)
#     for candidate in manifest.candidates:
#         LOG.debug(f'candidate: {candidate}')
#         for name_variant in candidate.name.text:
#             if name_variant == candidate_name_en:
#                 return candidate.object_id
#     raise Exception(f'No such answer: "{answer}"')


def build_ballot(
        manifest: eg.Manifest,
        # question_str: str,
        # answer_str: str,
        answer_strs_by_question_str: dict[str, str],
    ) -> eg.PlaintextBallot:

    LOG_CALL()

    q_strs = _question_strs_by_id(manifest)       ; LOG.debug(f'q_strs: {q_strs}')
    a_strs = _answer_strs_by_id(manifest)         ; LOG.debug(f'a_strs: {a_strs}')
    q_to_a = _answer_ids_by_question_id(manifest) ; LOG.debug(f'q_to_a: {q_to_a}')

    contests = []
    for (question_str, answer_str) in answer_strs_by_question_str.items():
        LOG.debug(f'question_str: {question_str}')
        LOG.debug(f'answer_str: {answer_str}')

        # candidate_id = _find_answer_id(manifest, answer_str)
        candidate_id = _reverse_lookup(a_strs, answer_str)
        LOG.debug(f'candidate_id: {candidate_id}')

        selection_id = f'{candidate_id}-selection'
        LOG.debug(f'selection_id: {selection_id}')

        # TODO any reason to include the non-chosen selections too here?
        #      the example data sometimes does
        selections = [
            eg.PlaintextBallotSelection(
                vote=1,
                is_placeholder_selection=False,
                object_id=selection_id
            )
        ]
        LOG.debug(f'selections: {selections}') # TODO don't print in production

        # contest_id = _find_contest_id(manifest, question_str)
        contest_id = _reverse_lookup(q_strs, question_str)
        LOG.debug(f'contest_id: {contest_id}')

        contest = eg.PlaintextBallotContest(
            object_id=contest_id,
            ballot_selections=selections
        )
        LOG.debug(f'contest: {contest}')

        contests.append(contest)

    LOG.debug(f'contests: {contests}') # TODO don't print in production

    ballot_id = f"ballot-{uuid.uuid1()}"
    LOG.debug(f'ballot_id: {ballot_id}')

    style_id  = 'ballot-style-01'
    LOG.debug(f'style_id: {style_id}')

    ballot = eg.PlaintextBallot(ballot_id, style_id, contests)
    LOG.debug(f'ballot: {ballot}') # TODO don't print in production

    return ballot
