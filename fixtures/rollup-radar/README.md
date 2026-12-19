# Roll-Up Radar fixtures

Lightweight text artifacts from the Instagram reel https://www.instagram.com/reel/DhDdkdWy6JH/ (Angus Sewell, posted 2026-12-17).

- \`reel_transcript.txt\`: local faster-whisper transcript with timestamps.
- \`reel_caption.txt\`: the reel caption.
- \`reel_metadata.json\`: public metadata, trimmed (signed CDN media URLs, formats and thumbnails removed).
- \`nrd-2026-12-17-sample.txt\`: 198 domains sampled from the free WhoisDS newly-registered-domain list for 2026-12-17 (full list: 70,000 domains, 14,977 .com). It is the first 120 lines plus \`fremontelectriciangroup.com\` and \`unitedcapital-window.com\` (the two trade-name hits found that day) plus a slice of .com names. Use it as the offline input for \`pe-rollup-radar\`.

The reel video, audio and frames are not included.

Form D fixtures (all written by hand from the public format documentation; the live SEC hosts were not reachable when they were made, so none is a capture and every name, CIK and accession number is made up):

- \`edgar-fts-form-d.json\`, \`form-d-primary-doc.xml\`: a name lookup answer and one filing's XML.
- \`edgar-fts-filing-first.json\`: a filing-first search answer with operating-company names, funds, a co-invest vehicle, a crypto name, a one-shop name, an amendment and a filing dated after the test's feed date.
- \`form-d-apex-roofing.xml\`, \`form-d-pooled-fund.xml\`: fuller Form D XML (issuer, related persons, industry group, amounts).
