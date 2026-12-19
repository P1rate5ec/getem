# Parser fixtures (hand-written, not captures)

Every file here was **written by hand from the public format documentation**. None is a
capture of a live response: the live hosts (rdap.verisign.com, efts.sec.gov / www.sec.gov,
api.certspotter.com, whoisds.com) were not reachable from the machine they were written on.
Every name, CIK, accession number, IANA id and person in them is made up.

They are used by `tests/test_parsers_robust.py` as seeds for a deterministic mutation test
and to check that each parser reads the realistic shape correctly.

| file | shaped after |
| --- | --- |
| `rdap-rfc9083-redacted.json` | an RDAP domain object (RFC 9083) as a .com registry returns it under the ICANN RDAP response profile: notices, links, events, a registrar entity with a nested abuse contact, a registrant whose name is redacted and a `redacted` array (RFC 9537) |
| `edgar-fts-search-index.json` | an SEC EDGAR full-text search answer (`efts.sec.gov/LATEST/search-index`): Elasticsearch-style `hits.total` / `hits.hits[]._source` with `ciks`, `display_names`, `adsh`, `file_date`, `form`, `root_forms`, `biz_locations`, `inc_states`, plus `aggregations`; mixes a Form D, a Form D/A and a 10-K that must be skipped |
| `form-d-primary-doc-full.xml` | a Form D `primary_doc.xml` (EDGAR Form D XML technical specification, schema X0708): issuer with address and phone (which getem must never read), related persons, industry group, "Indefinite" offering amount |
| `certspotter-issuances-expanded.json` | a Cert Spotter `/v1/issuances?expand=dns_names&expand=issuer` answer |

To turn real responses into fixtures, run `scripts/live_smoke.py` on a machine with open
network (see its `--help`); it saves the raw answers for you to review and copy here.
