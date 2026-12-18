import datetime
import json
import re
from unidecode import unidecode
from dataclasses import dataclass, asdict
from typing import Optional, Self
import electionguard as eg
from enum import Enum, unique
import logging


"""Minimal manifest options to support use in demos. Deliberately unstructured
for now in order to flexibly try things. Will be gradually codified and
expanded to cover more use cases as needed. Each class can load example data
from a JSON config and render it to a dict. The dict should be loadable as the
corresponding ElectionGuard type.
"""


LOG = logging.getLogger(__name__)


# TODO include policy id somewhere
# TODO later, use end date to determine when subscribers should time out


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


### simplified types ###


@unique
class EgcContestType(Enum):
    office     = "office"     # question=office, candidates=candidates
    referendum = "referendum" # question=question, candidates=yes/no


def sanitize_key(unsanitized: str) -> str:
    s = unsanitized.strip()
    s = unidecode(s) # simplify unicode chars
    s = re.sub(r"\s+", "-", s)     # whitespace -> underscore
    s = re.sub(r"[^\w\_.]", "", s) # keep alnum, _, -, .
    s = s.lower()                  # lowercase
    if len(s) == 0:
        raise Exception(f'failed to sanitize_key: "{unsanitized}"')
    return s


@dataclass
class EgcContest:
    type: EgcContestType
    question: str
    answers: Optional[ list[str] ] = None # none for referendum

    # TODO from_cfg_dict?
    @classmethod
    def from_dict(cls, data: dict):
        return cls(
            type     = EgcContestType(data['type']),
            question = data['question'],
            answers  = data['answers'],
        )

    def to_dict(self):
        return {
            'type': self.type.value,
            'question': self.question,
            'answers': self.answers,
        }

    @classmethod
    def from_json(cls, data: str):
        return cls.from_dict(json.loads(data))

#     @classmethod
#     def from_eg(cls, data: eg.ContestDescription) -> Self:
# 
#         type_str = data.object_id.split('-')[0]
#         LOG.debug(f'type_str: {type_str}')
# 
#         egc_type = EgcContestType(type_str)
#         LOG.debug(f'egc_type: {egc_type}')
# 
#         question = data.name
#         LOG.debug(f'question: {question}')
# 
#         raise NotImplementedError

    def contest_id(self) -> str:
        return f'{self.type.value}-{sanitize_key(self.question)}'

    def candidates(self) -> list[dict]:
        candidates = []
        match self.type:

            case EgcContestType.referendum:
                answers = {
                    'affirmative': 'Yes',
                    'negative':    'No',
                }
                for (id_suffix, answer_text) in answers.items():
                    answer_dict = {
                        "object_id":   f'{self.contest_id()}-{id_suffix}',
                        "party_id":    None,
                        "image_uri":   None,
                        "is_write_in": None,
                        "name": { "text": [{"value": answer_text, "language": "en"}] },
                    }
                    candidates.append(answer_dict)

            case EgcContestType.office:
                for candidate_name in self.answers:
                    answer_dict = {
                        "object_id":   f'candidate-{sanitize_key(candidate_name)}',
                        "party_id":    None,
                        "image_uri":   None,
                        "is_write_in": None,
                        "name": { "text": [{"value": candidate_name, "language": "en"}] },
                    }
                    candidates.append(answer_dict)

            case _: raise NotImplementedError
        return candidates

    def ballot_selections(self):
        selections = []
        for (seq_order, candidate) in enumerate(self.candidates(), start=1):
            selection = {
                'object_id': f'{candidate['object_id']}-selection',
                'sequence_order': seq_order,
                'candidate_id': candidate['object_id'],
            }
            selections.append(selection)
        return selections

    def to_eg_dict(self, sequence_order: int) -> dict:
        contest_dict = {
            "object_id":             self.contest_id(),
            "sequence_order":        sequence_order,
            "electoral_district_id": "electionguard-cardano-test-county",
            "vote_variation":        "one_of_m",
            "number_elected":        1,
            "votes_allowed":         1,
            "name":                  self.question,
            "ballot_selections":     self.ballot_selections(),
        }
        return contest_dict


@dataclass(unsafe_hash=True)
class EgcManifest:
    contests: list[EgcContest]

    @classmethod
    def from_dict(cls, data: dict, _conv=None) -> Self:
        # TODO name the one with conv something less confusing
        return cls(
            contests = [
                EgcContest.from_dict(c)
                for c in data['contests']
            ]
        )

    @classmethod
    def from_json(cls, data: str) -> Self:
        return cls.from_dict(json.loads(data))

    @classmethod
    def from_eg(cls, data: eg.Manifest) -> Self:

        qs_by_id = _question_strs_by_id(data)
        LOG.debug(f'qs_by_id: {qs_by_id}')

        as_by_id = _answer_strs_by_id(data)
        LOG.debug(f'as_by_id: {as_by_id}')

        ids_by_id = _answer_ids_by_question_id(data)
        LOG.debug(f'ids_by_id: {ids_by_id}')

        contests = []

        for (q_id, a_ids) in ids_by_id.items():
            LOG.debug(f'q_id: {q_id}')
            LOG.debug(f'a_ids: {a_ids}')

            type_str = q_id.split('-')[0]
            LOG.debug(f'type_str: {type_str}')

            egc_type = EgcContestType(type_str)
            LOG.debug(f'egc_type: {egc_type}')

            q_str = qs_by_id[q_id]
            LOG.debug(f'q_str: {q_str}')

            a_strs = None if type_str == 'referendum' else [as_by_id[i] for i in a_ids]
            LOG.debug(f'a_strs: {a_strs}')

            c = EgcContest(
                type = egc_type,
                question = q_str,
                answers = a_strs,
            )
            LOG.debug(f'c: {c}')
            contests.append(c)

        return cls(contests)

    def to_dict(self, _conv=None):
        # TODO name the one with conv something less confusing
        return {
            'contests': [c.to_dict() for c in self.contests]
        }

    def to_eg(self) -> eg.Manifest:
        eg_json_str = json.dumps( self.to_eg_dict() )
        eg_manifest = eg.serialize.from_raw(eg.Manifest, eg_json_str)
        assert eg_manifest.is_valid()
        return eg_manifest

    def to_eg_dict(self) -> dict:

        now = datetime.datetime.now(datetime.UTC)

        county_id = "electionguard-cardano-test-county"

        candidates = []
        for contest in self.contests:
            candidates += [
                c for c in contest.candidates()
                if not c in candidates
            ]

        contests = [
            contest.to_eg_dict(sequence_order=n)
            for (n, contest) in enumerate(self.contests, start=1)
        ]

        # TODO can parties be empty?
        manifest_dict = {
            'election_scope_id': 'electionguard-cardano-test-manifest',
            'spec_version': '1.0', # TODO is this right?
            'type': 'other',
            'start_date': str(now),
            'end_date': str(now + datetime.timedelta(days=2, hours=12)),
            'geopolitical_units': [{
                "object_id": county_id,
                "name": "ElectionGuard + Cardano Test County",
                "type": "municipality",
                "contact_information": None,
            }],
            "parties": [{
                "object_id": "N/A",
                "name": {
                    "text": []
                },
                "abbreviation": None,
                "color": None,
                "logo_uri": None
            }],
            "candidates": candidates,
            "contests": contests,
            "ballot_styles": [{
                "object_id": "ballot-style-01",
                "geopolitical_unit_ids": [county_id],
                "party_ids": None,
                "image_uri": None
            }],
            "ballot_title": None,
            "ballot_subtitle": None,
            "name": {
                "text": [
                    {
                        "value": "ElectionGuard + Cardano Test Election",
                        "language": "en"
                    },
                ]
            },
            "contact_information": None
        }
        return manifest_dict
