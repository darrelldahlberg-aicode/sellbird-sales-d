"""From Sellbird root run python -m scripts.texas_weekly input.json private.sqlite evidence.sqlite
with the Data Factory repo on PYTHONPATH. Input has candidates and history arrays.
Only use private paths outside both checkouts. Stdout is a JSON array.
"""
import asyncio
import json
import sqlite3
import sys
from pathlib import Path

from data_factory.texas import candidates, record
from scripts.retail_batch import batch
from sellbird.config import load_config, live_do_not_contact
from sellbird.collectors.discover import normalize_domain
from sellbird.gate import do_not_contact_domain_match


async def run(payload, state, evidence):
    blocked = live_do_not_contact(load_config())
    eligible = [r for r in payload['candidates']
                if not do_not_contact_domain_match(normalize_domain(r['source']), blocked)]
    ranked = list(candidates(eligible, payload['history']))[:25]
    if not ranked:
        return []
    details = {r['source']: r for r in ranked}
    results = await batch(ranked, state)
    db = sqlite3.connect(evidence)
    try:
        for rank, row in enumerate(results, 1):
            original = details[row['source']]
            for field in ('parent', 'score', 'breakdown', 'offer', 'signals', 'findings',
                          'ownership_url', 'stores_url', 'stores', 'category', 'registry', 'form5500'):
                if field in original:
                    row[field] = original[field]
            row['rank'] = rank
            row['factory'] = record(db, row)
    finally:
        db.close()
    return results


if __name__ == '__main__':
    print(json.dumps(asyncio.run(run(json.loads(Path(sys.argv[1]).read_text()), *sys.argv[2:]))))
