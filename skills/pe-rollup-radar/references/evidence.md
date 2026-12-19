# Evidence: Roll-Up Radar: spot private-equity roll-ups from new trade domain names

**Verdict:** Useful with caveats. The data sources are free and the signal is real, but it is thin: most days flag very few names and most of them are ordinary shops.

**What the original video teaches:** Private-equity "roll-up" buyers (firms that buy many small local trade businesses) register brand domains before they announce anything. Pull every newly registered domain each day, flag names that pair a trade with "group" or "partners" (like "Texas roofing group"), look up the registration and whether a fund with that name or its initials recently filed a Form D with the SEC, score each name 1-10, and keep a running sheet of which trades show up week over week. The on-screen prompt ends with "Never contact anyone yourself." The reel then suggests going further: have an AI email a batch of shops in that trade asking how many people have recently tried to buy them.

**What the research found:** Checked with free sources on Dec 18, 2026, no login. The WhoisDS free daily list for Dec 17 held 70,000 new domains (14,977 .com); a simple trade + suffix filter left two candidates (fremontelectriciangroup.com and unitedcapital-window.com), so volume is low. RDAP at rdap.verisign.com returns the registration date and the registrar, not the registrant, which is redacted. SEC EDGAR full-text search found "GGG I LLC", a Form D filed 2024-03-06, which fits the reel's Guild Garage Group example (launched 2024, about 30 acquisitions, Oak Hill agreed to buy it for $800M+ in 2026, as reported in the reel). The SEC answered 403 "undeclared automated tool" when the User-Agent held the words "contact" or "github"; a plain one worked. The Cert Spotter certificate-transparency API answered 200. Domain registrations have revealed deals before: the reel shows a DomainInvesting.com article on Amazon registering NLX names ahead of an announcement.

**Critical analysis:** The pipeline is sound and cheap. The weak points: a name is not a deal, most trade + "group" names are single shops or marketers, serious buyers can register through a lawyer or a brand-protection registrar or skip the obvious name, and initials collide in SEC searches. The "email a bunch of shops asking how many people tried to buy you" step is cold outreach under a pretext and is left out. Treat the score as a reading list for manual checks, not as a prediction.

**What getem's filter does with the test day:** the bundled 198-line sample of the Dec 17 list flags fremontelectriciangroup.com (trade word followed by "group"). unitedcapital-window.com is listed as a near miss: it has a trade word but none of the five suffix words ("capital" is a finance word, not a suffix; add it to 'suffixes' to flag names like it).

**Not verified:** the live feed, RDAP, EDGAR and Cert Spotter were checked by hand on Dec 18, 2026, not from the build machine. getem's parsers for them are tested against hand-written fixtures. The reel's deal figures are quoted from the reel and were not checked independently.

## Sources

- [WhoisDS newly registered domains (free daily lists)](https://www.whoisds.com/newly-registered-domains) (whoisds.com)
- [SEC EDGAR full-text search](https://www.sec.gov/edgar/search/) (sec.gov)
- [SEC: accessing EDGAR data (fair access, User-Agent)](https://www.sec.gov/os/accessing-edgar-data) (sec.gov)
- [ICANN: Registration Data Access Protocol (RDAP)](https://www.icann.org/rdap) (icann.org)
- [Cert Spotter certificate transparency API](https://sslmate.com/help/reference/ct_search_api_v1) (sslmate.com)
- Original video: https://www.instagram.com/reel/DhDdkdWy6JH/ (Dec 17, 2026, Instagram)

Readability of the original video: 3/5. The prompt shown on screen is partly hidden by the "Comment RECON" sticker.
