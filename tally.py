#!/usr/bin/env python3
# test the tally code separately

import egc
import electionguard as eg
from pathlib import Path
from pprint import pprint

RECORDS_DIR = Path('tests/data/env3/testfda79/data/private/admin/egc/records')

if __name__ == '__main__':
    store = egc.RecordStore(
        records_posting_dir = RECORDS_DIR / 'posting',
        records_rejected_dir = RECORDS_DIR / 'rejected',
        records_verified_dir = RECORDS_DIR / 'verified',
        leave_existing_files = True,
    )
    print(store)
    pprint(store.list_cast_ballot_fmtargs())
