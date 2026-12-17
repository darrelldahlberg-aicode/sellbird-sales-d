"""Read public retailer evidence locally. No network, campaigns or sending.
python scripts/retail_batch.py research.json private.sqlite > Sellbird-YYYY-MM-DD.txt
Input JSON is a list of company, state, source (official HTTPS URL), phone,
optional person, role, evidence, footprint, review, email, email_source, kind,
mail, status and pages (list of [source URL, HTML] from the retailer).
Keep all inputs and outputs outside git. Closed accounts are excluded.
"""
import asyncio, json, sys
from pathlib import Path
from urllib.parse import urlsplit
from sellbird.collectors.people import find_people, emails_on_page
from sellbird.collectors.discover import normalize_domain
from sellbird.config import load_config, live_do_not_contact
from sellbird.gate import do_not_contact_domain_match
from sellbird.models.company import Company
from sellbird.state import StateManager

FIELDS = 'company state footprint phone source phone_source person role evidence email email_source kind mail review status'.split()

async def batch(items, path):
    state = StateManager(path)
    await state.init_db()
    blocked = live_do_not_contact(load_config())
    seen, result = set(), []
    for item in items:
        domain = normalize_domain(item['source'])
        if not domain or urlsplit(item['source']).scheme != 'https':
            raise ValueError('Official HTTPS source required')
        if item.get('status') == 'Closed' or domain in seen or do_not_contact_domain_match(domain, blocked):
            continue
        seen.add(domain)
        pages = [(url,html) for url,html in item.get('pages',[]) if normalize_domain(url)==domain]
        candidates = find_people(pages,domain,item['company']) if pages else []
        found = {e.lower():url for url,html in pages for e in emails_on_page(html)}
        row = {k:str(item.get(k) or '') for k in FIELDS}
        row['status'] = row['status'] or 'Research only'
        row['runtime'] = 'Sellbird'
        row['page_count'] = len(pages)
        row['name_seen'] = any(p['full_name'].casefold() == row['person'].casefold() for p in candidates)
        row['email_seen'] = row['email'].lower() in found
        cid = await state.add_company(Company(name=row['company'],domain=domain,website='https://'+domain,
            phone=row['phone'],location=row['state'],source='retail_review',source_url=row['source'],
            notes='Research only. No outreach.'))
        if (await state.get_company(cid)).domain != domain:
            raise RuntimeError('Company round trip failed')
        result.append(row)
    if not result:
        raise ValueError('No eligible companies')
    return result

if __name__ == '__main__':
    print(json.dumps(asyncio.run(batch(json.loads(Path(sys.argv[1]).read_text()),sys.argv[2])),ensure_ascii=False))
