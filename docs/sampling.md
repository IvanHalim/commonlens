# Public reading sample 1

Recorded before either analyzer saw the passages. Selection involved reading titles and checking bodies for continuity, privacy and rights. This is a purposive convenience sample, with no attempt to estimate prevalence. There was no pilot, outcome-based selection, balancing, translation, counterexample writing or challenge slice. All document families go into one reserved run. Once results are visible these passages must not be reused as an untouched test after tuning.

## Selection and exclusions

On 2026-12-31 UTC, use the first 60 results in ascending public timestamp order for each of four GOV.UK formats. The search window is 2025. The search timestamp can reflect an update, so independently require an English original with Content API `first_published_at` in 2024–25. Retain the supplied timestamp including its precision and offset, even if midnight. Do not infer time of day from a displayed date.

```text
https://www.gov.uk/api/search.json?filter_format=FORMAT&filter_public_timestamp=from:2025-01-01,to:2025-12-31&order=public_timestamp&count=60
```

Choose five titles per format across domestic policy and practical public information, preferring different subjects and organisations. The table records the actual zero-based shortlist at retrieval. Search order and page contents can change. The [manifest](../examples/public_manifest.json) pins the selected URLs, document IDs and ranges independently of the index.

| Format | Shortlist | Exclusion and reason |
| --- | --- | --- |
| news_story | 1, 3, 5, 9, 12 | [9, seasonal advice](https://www.gov.uk/government/news/parents-and-carers-urged-to-help-children-start-new-year-healthy) overlaps the same agency's flu coverage in 5 |
| press_release | 0, 1, 5, 10, 15 | [15, broadband](https://www.gov.uk/government/news/hundreds-of-thousands-of-brits-in-rural-villages-and-towns-to-benefit-from-uk-government-broadband-boost) overlaps Project Gigabit in news story 12. Keep the Welsh account |
| speech | 1, 8, 19, 23, 31 | [8, AI plan](https://www.gov.uk/government/speeches/pm-speech-on-ai-opportunities-action-plan-13-january-2025) includes an identifiable medical account. Exclude conservatively |
| detailed_guide | 5, 14, 21, 24, 28 | [5, shelters](https://www.gov.uk/guidance/operating-principles-for-night-shelters) first published 2022-08-02 |

Read the main body and choose two disjoint, contiguous selections of whole paragraphs per remaining document, generally 30–155 words each. Prefer an early intelligible block and a second explanation, condition or argument. Move past greetings, list introductions, names, personal accounts, quotations from others, embedded works and contact details. Keep exposition, disagreement, criticism and rules on their own terms. Do not select by anticipated scanner response. No category labels assigned.

## Reconstructing a passage

Fetch `https://www.gov.uk/api/content` plus the source path. Count HTML `p` elements from one in `details.body`, including those inside excluded blocks. The endpoints in each manifest entry are inclusive. Use paragraphs within one section, never inside lists, tables, block quotations, figures, asides or preformatted content. Decode HTML character references, retain visible link and abbreviation text, treat line breaks as spaces, collapse Unicode whitespace within each paragraph and join with two newlines. Retain spelling, grammar, numbers, punctuation and paragraph order. The original title, two newlines and that body are the entire inspection and review text. No inline omissions or ellipses added. Surrounding paragraphs, headings, link targets and attachments may materially affect an interpretation.

Group by Content API `content_id`, with one family per retained document after screening for shared stories and repeated copy. Use the first listed publishing organisation as the counting source and credit all listed organisations. One platform and shared UK government source family remain, with recurring policy language and possible common authorship or unattributed reuse. Do not treat the outlets or paired excerpts as independent observations. Prior model exposure is unknown. Topic codes denote formats and the equal-interest profile is evaluation configuration. Ratings are absent.

## Provenance and use

Contains public sector information licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). The [GOV.UK terms](https://www.gov.uk/help/terms-conditions#using-govuk-content) give the default licence and exceptions. Only the selected government prose and titles are included. No contrary rights notice was identified for these passages. Personal data, logos, images and third-party content are outside this selection. Attribution, URL and licence travel with the excerpts. No endorsement is implied.

The three declarations per item cover local copying, public redistribution and transmission under that licence. They do not approve a particular service, its retention terms or any spend. Check the proposed provider's terms, attribution and destination before authorizing a batch. The full API responses include material outside the selection. Keep those temporary files private and outside the repository. See the [verification and handoff](public_reading.md) for offline checks and optional re-acquisition.
