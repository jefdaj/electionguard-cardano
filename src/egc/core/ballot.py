from dataclasses import dataclass, asdict
import electionguard as eg
from .utils import make_log_call, reverse_lookup
from .manifest import EgcManifest
import json
import uuid
from typing import Self
import logging


"""Basic ballot handling to support demo elections.
"""


LOG = logging.getLogger(__name__)
LOG_CALL = make_log_call(log_fn=LOG.debug)


### util functions ###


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


### simplified ballot types with to_eg conversion methods ###


@dataclass(frozen=True, slots=True)
class EgcVote:
    "Single vote (one contest) in human readable + serializable form."

    question: str
    answer: str

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> Self:
        assert isinstance(data, dict)
        return cls(
            question = data['question'],
            answer = data['answer'],
        )

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2) # TODO fancy it up?

    @classmethod
    def from_json(cls, data: str) -> Self:
        assert isinstance(data, str)
        return cls.from_dict(
            json.loads(data)
        )

    def to_eg(self, manifest: eg.Manifest) -> eg.PlaintextBallotContest:
        LOG_CALL()

        if isinstance(manifest, EgcManifest):
            manifest = manifest.to_eg()

        q_strs = _question_strs_by_id(manifest)       ; LOG.debug(f'q_strs: {q_strs}')
        a_strs = _answer_strs_by_id(manifest)         ; LOG.debug(f'a_strs: {a_strs}')
        q_to_a = _answer_ids_by_question_id(manifest) ; LOG.debug(f'q_to_a: {q_to_a}')

        candidate_id = reverse_lookup(a_strs, self.answer)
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
        LOG.debug(f'selections: {selections}')

        contest_id = reverse_lookup(q_strs, self.question)
        LOG.debug(f'contest_id: {contest_id}')

        contest = eg.PlaintextBallotContest(
            object_id=contest_id,
            ballot_selections=selections
        )
        LOG.debug(f'contest: {contest}')

        return contest


# TODO rename EgcVotes?
@dataclass(frozen=True, slots=True)
class EgcBallot:
    "Simple ballot (multiple contests) in human readable + serializable form."
    # TODO should it have a built-in UUID?

    votes: tuple[EgcVote, ...]

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> Self:
        assert isinstance(data, dict)
        assert isinstance(data['votes'], tuple) or isinstance(data['votes'], list)
        votes = []
        for v in data['votes']:
            votes.append(EgcVote.from_dict(v))
        return cls(
            votes = tuple(votes)
        )

    def to_json(self) -> str:
        return json.dumps(self.to_dict()) # TODO fancy it up

    @classmethod
    def from_json(cls, data: str) -> Self:
        assert isinstance(data, str)
        return cls.from_dict(cls, json.loads(data)) # TODO fancy it up

    def to_eg(self, manifest: eg.Manifest) -> eg.PlaintextBallot:
        LOG_CALL()

        if isinstance(manifest, EgcManifest):
            manifest = manifest.to_eg()

        contests = []
        for v in self.votes:
            LOG.debug(f'vote: {v}')
            c = v.to_eg(manifest)
            LOG.debug(f'contest: {c}')
            contests.append(c)

        LOG.debug(f'contests: {contests}')

        ballot_id = f"ballot-{uuid.uuid1()}" # TODO how should this work? unique each time?
        LOG.debug(f'ballot_id: {ballot_id}')

        style_id  = 'ballot-style-01'
        LOG.debug(f'style_id: {style_id}')

        ballot = eg.PlaintextBallot(ballot_id, style_id, contests)
        LOG.debug(f'ballot: {ballot}')

        # TODO validate ballot here?
        return ballot
