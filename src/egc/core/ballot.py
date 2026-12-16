import electionguard as eg
from .utils import make_log_call
import logging


"""Basic ballot handling to support demo elections.
"""


LOG = logging.getLogger(__name__)
LOG_CALL = make_log_call(log_fn=LOG.debug)


def _find_contest_id(manifest: eg.Manifest, question_str: str) -> Optional[str]:
    LOG_CALL()
    LOG.debug(f'question_str: "{question_str}"')
    # TODO handle multiple contests
    assert len(manifest.contests) == 1, "invalid manifest (wrong number of contests)"
    contest = manifest.contests[0]
    LOG.debug(f'contest: {contest}')
    if contest.name == question_str:
        return contest.object_id
    else:
        raise Exception(f'No such question in manifest: "{answer}"')


def _find_answer_id(manifest: eg.Manifest, answer_str: str) -> Optional[str]:
    LOG_CALL()
    LOG.debug(f'answer_str: "{answer_str}"')
    candidate_name_en = eg.Language(language='en', value=answer_str)
    for candidate in manifest.candidates:
        LOG.debug(f'candidate: {candidate}')
        for name_variant in candidate.name.text:
            if name_variant == candidate_name_en:
                return candidate.object_id
    raise Exception(f'No such answer: "{answer}"')


def build_ballot(
        manifest: eg.Manifest,
        question_str: str,
        answer_str: str,
    ) -> eg.PlaintextBallot:

    LOG_CALL()

    candidate_id = _find_answer_id(manifest, answer_str)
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

    # TODO handle multiple contests
    contest_id = _find_contest_id(manifest, question_str)
    LOG.debug(f'contest_id: {contest_id}')

    contests = [
        eg.PlaintextBallotContest(
            object_id=contest_id,
            ballot_selections=selections
        )
    ]
    LOG.debug(f'contests: {contests}') # TODO don't print in production

    ballot_id = f"ballot-{uuid.uuid1()}"
    LOG.debug(f'ballot_id: {ballot_id}')

    style_id  = 'ballot-style-01'

    ballot = eg.PlaintextBallot(ballot_id, style_id, contests)
    LOG.debug(f'ballot: {ballot}') # TODO don't print in production

    return ballot
