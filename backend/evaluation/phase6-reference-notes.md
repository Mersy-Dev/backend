# Phase 6 Reference Verification Notes

These informal observations are not accuracy results.

The constructed 24-entry probe contains six corrected real records, three
controlled corruptions, three fabricated-looking examples, and twelve more
live citations. The current run matched all eighteen real citations, kept the
wrong-year and wrong-author corruptions partial, and left the replaced-DOI and
fabricated-looking entries not located. The run also prints the DOI returned
for each record it located.

The earlier three apparent false partials came from the original probe
builder using the first DOI-bearing search result as gold. It paired a real
title with an unrelated year/DOI or author; the classification reflected those
incorrect citation fields. The saved gold set now records the source-checked
citation strings instead of dynamically deriving citation fields from a
potentially unrelated top search hit.

This curated set does not estimate performance on real student references.
Real submissions may have inconsistent or AI-generated formatting; books and
reports may not be indexed in Crossref; non-English titles, transliteration
and name ordering complicate matching; and grey literature may be absent from
both Crossref and OpenAlex. DRAFT thresholds and matching rules need broader
Phase 8 evaluation.
