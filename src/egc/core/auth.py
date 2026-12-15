# import datetime
# import json
# import re
# from unidecode import unidecode
# from dataclasses import dataclass, asdict
# from typing import Optional
# import electionguard as eg
# from enum import Enum, unique

"""Minimal auth tokens to support use in demos.

See here for the rest of the design so far:
github.com/jefdaj/electionguard-cardano/tree/trunk/catalyst/milestone3/tokens-and-stations

The check-in station with ok-to-vote tokens, etc. will be implemented after fund13;
for now the minimal version is just vote-in-progress tokens local to each device.
"""

