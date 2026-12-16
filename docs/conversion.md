# ATNS XML-to-RDF conversion

## Purpose

This pipeline makes the conversion of the current public ATNS preservation sample transparent, readable and reproducible without committing the private source export. It does not overwrite published RDF. Generated files remain under the ignored `build/` directory until their graph is proven equivalent to the approved sample.

The conversion follows this boundary:

```text
private checksum-verified XML
    -> ignored, strictly valid and text-normalized XML working copy
    -> generic normalized CSV extraction
    -> declared public sample selection
    -> rdfcon YAML templates and documented editorial inputs
    -> ignored generated Turtle
    -> syntax validation and graph-equivalence checks
```

## Security and source identity

The XML export and source archive remain ignored because they may contain legal or internal-looking content that was not intended for publication. `specs/source-manifest.yaml` records the expected SHA-256 checksums without exposing the source content. An authorised developer must obtain the matching `ATNS_XML_05Apr22` export and place it under `raw/xml/ATNS_XML_05Apr22/` before running the pipeline.

The extractor refuses to continue if any required XML table differs from the tracked checksum. It reports table names and row counts only; it does not print source records.

The supplied export is never repaired in place. `scripts/normalize_source_xml.py` duplicates it under the ignored `build/normalized-xml/` directory, removes XML 1.0-forbidden control characters, and verifies that every required derived table parses as strict XML. Each derived XML file contains a document-level comment identifying its preserved source checksum and the normalization script.

Each table also declares its primary key, row count and ordered-column signature. Routine source updates may add rows, but they cannot introduce blank or duplicate primary keys or change the column structure without stopping for review.

## Responsibilities by layer

### Generic XML extraction

`scripts/normalize_source_xml.py` converts legacy HTML in Entity `Summary` and `Body` fields to structured plain text before extraction. Paragraph and line breaks are retained, list items become bullets, heading-like emphasis retains its text on a separate line, and simple tables become readable rows. Styling markup and Microsoft Word debris are removed. Source spelling, grammar and factual wording are not corrected automatically.

Every changed field is recorded without its private content in `build/reports/text-normalization.csv`, using the source identifier, resource IRI where published, item title, publication status, field, before-and-after hashes, character counts, encountered tags and review reasons. Unknown tags, flattened tables, parser fallbacks and empty results are explicitly flagged for later manual review and copied into the shorter `build/reports/text-normalization-review.csv` queue. These identifiers allow reviewed corrections to be applied directly to generated Turtle without requiring the client to inspect the private XML.

`scripts/extract_xml.py` verifies the preserved files and converts the derived working XML tables to normalized CSV. It preserves every source column and contains no RDF vocabulary, class or property decisions.

### Public sample selection

`specs/public-sample-resources.csv` declares every included source row, its stable published resource IRI and whether an entity receives the full or supporting-record profile. `specs/entity-identity-mappings.csv` is the authoritative exception registry for ATNS entities reconciled to an already reviewed IDN agent or external identity. `scripts/prepare_public_sample.py` applies the sample declaration to the normalized tables. The generated sample therefore cannot silently expand to private or deleted records.

### Declarative RDF mapping

The RDF model is visible in these `rdfcon` specifications:

- `specs/catalogue.yaml` describes the sample catalogue and dataset.
- `specs/entities.yaml` maps entity rows and their selected joins.
- `specs/references.yaml` maps reference rows.
- `specs/relationships.yaml` maps preserved entity-to-entity relationship rows.
- `specs/base.yaml` contains shared prefixes and output configuration.

The templates use `scripts/template_functions.py` only for stable resource lookup, controlled-vocabulary lookup, relational joins, source boolean and date normalization, and safe Turtle literal creation. RDF predicates and classes remain in the YAML.

ATNS references are explicitly typed both `atns:Reference` and
`schema:CreativeWork`, without `dcat:Resource`. Source-table identifiers are
serialized as `xsd:token` values, and source deleted flags are serialized as
explicit `xsd:boolean` values.

For Agreement-classified entities, the source `Summary` is emitted as
`schema:description` and the source `Body` as `schema:text`. Empty values are
omitted. Extraction reports repeated `Summary` or `Body` elements so that a
malformed source row cannot be silently collapsed without review. Legacy HTML
fragments are converted conservatively to structured plain text in the derived
XML stage; Unicode and useful paragraph, heading and list structure are retained.
Legacy escaped line-break markers are restored as line breaks. This enrichment runs as
an RDFLib post-processing stage after `rdfcon`, because the latter interprets
embedded source HTML in template literals as RDF syntax.

Each published `schema:CreativeWork` soft-typed as an Agreement also receives a
deterministic `schema:mainEntityOfPage` link to its legacy ATNS database page,
constructed from the preserved source `EntityID`. The target is explicitly
typed `schema:WebPage` and labelled. This historical metadata is generated even
while the legacy site is unavailable, but `schema:mainEntityOfPage` is
deliberately omitted from the current Prez presentation profile.

### Editorial decisions

Source-derived facts and project-authored publication decisions are kept distinct:

- `specs/classification-rules.yaml` declares the project interpretation that source CategoryID `1` receives the hard type `schema:CreativeWork` and soft type `catobjtyp:Agreement`, while CategoryID `3` receives `schema:Organization`. These classifications are not represented as authorised by the ATNS source owners.
- `specs/editorial-overrides.yaml` contains the four concise public descriptions written for the preservation sample rather than copied mechanically from the XML.
- `specs/subject-matter-definitions.tsv` records definitions recovered from timestamped Internet Archive captures of the public ATNS subject-matter pages, including the selected capture and review status.
- `specs/sub-categories-definitions.tsv` records the equivalent archival evidence and review status for ATNS subcategories.
- The `profile` column in `specs/public-sample-resources.csv` explains why the four showcased agreements contain richer descriptive fields while entities included only to support relationships remain deliberately minimal.

Controlled-list IRIs are resolved by their preserved source notations in the committed `vocabs/*.ttl` files. The curated schemes and concepts use the IDN PID pattern `https://data.idnau.org/pid/vocab/atns-{name}`; the structural ATNS model remains in its separate `https://linked.data.gov.au/def/atns/model/` namespace. Project-authored vocabulary definitions, mappings, alignments and history notes remain curated RDF overlays and are not regenerated from `ListElements.xml` by this sample pipeline.

### Archived subject-matter definitions

The public ATNS website published short definitions on pages identified by the preserved subject-matter IDs. `scripts/crawl_subject_matter_definitions.py` uses `reports/subject-matter.tsv` as its fixed crawl manifest, queries the Internet Archive capture index, and samples the earliest, February 2011-nearest and latest distinct captures for each concept. It records the selected definition, timestamped source URL, capture counts and exceptions in `specs/subject-matter-definitions.tsv`.

Run `task crawl-subject-definitions` only when intentionally refreshing the archival evidence. Review every non-`stable` row in the TSV. If Wayback temporarily refuses requests, `task retry-subject-definitions` retries only unresolved rows at a conservative request rate.

After review, run `task apply-subject-definitions`. This deterministic offline step replaces generated label-as-definition text only where the TSV contains usable evidence, adds a timestamped `dcterms:source` and history note to each enriched concept, updates the scheme modification date, and validates the resulting Turtle. Missing or empty archived definitions are left unchanged for later source-owner review.

The recovered text is represented as historical ATNS-published material, not as newly authorised terminology. The concept scheme records that the definitions have not yet been reconfirmed by the current ATNS custodians.

### Archived subcategory definitions

ATNS also published dedicated pages for its subcategory values. `scripts/crawl_sub_category_definitions.py` applies the same capture-selection and review-status method to the fixed `reports/subcategories.tsv` manifest and writes the evidence to `specs/sub-categories-definitions.tsv`.

Use `task crawl-subcategory-definitions` for an intentional full refresh, `task retry-subcategory-definitions` for unresolved rows, and `task apply-subcategory-definitions` only after reviewing the TSV. The offline application step updates stable, single-sample and historically changed definitions; it leaves missing, empty, failed and heading-mismatched evidence untouched. Each applied concept cites its selected timestamped capture, and the scheme records that the recovered definitions have not been reconfirmed by the current ATNS custodians.

## Pinned tools

`pyproject.toml` and `uv.lock` pin the conversion environment, including `rdfcon` 1.11.1, lxml and PyYAML. `Taskfile.yml` exposes the supported commands.

Set up the environment once:

```bash
task setup
```

Run the complete conversion and verification:

```bash
task pipeline
```

Individual stages are also available through `task extract`, `task prepare`, `task convert`, `task validate` and `task check`.

Run `task normalize-source` to regenerate only the ignored working XML and its audit report. `task extract`, and therefore both full pipelines, runs this stage automatically. `task test-text-normalization` exercises regression fixtures based on the contrasting legacy structures in source entities 3814 and 7744.

## Full public sandbox

The curated sample remains the acceptance baseline for published RDF. A separate local sandbox path expands the same mappings across all usable public, non-deleted rows in the mapped source tables:

```bash
task sandbox
```

`scripts/prepare_public_sandbox.py` selects public, non-deleted entities and references with usable source display labels, then retains relationship and entity-reference rows only when both endpoints are published. As a conservative safeguard, it also withholds any entity linked to an `Additional` row whose `Confidential` flag is true; the resulting relationship and reference links are filtered with the entity. It writes the complete selection to `build/sandbox/csv`, a resource registry to `build/sandbox/resources.csv`, and review reports to `build/sandbox/reports`. No private source values are written to tracked files.

Resource UUIDs are generated deterministically as UUIDv5 values from the source table kind and source primary key using a fixed, documented namespace. Repeated runs therefore produce the same UUID instead of duplicates. Agreements, references, relationships and unresolved entity records use `https://data.idnau.org/pid/resource/{uuid}`. Source CategoryID `3` organisations use `https://data.idnau.org/pid/org/{uuid}` unless `specs/entity-identity-mappings.csv` identifies an already reviewed IDN or external agent IRI. The UUID component remains unchanged when a formerly generic organisation IRI is moved from `/pid/resource/` to `/pid/org/`.

The generated organisation description includes `schema:sameAs` pointing to its former generic `/pid/resource/{uuid}` IRI so previously published sample identifiers remain traceable. The identity migration is reported in `build/sandbox/reports/entity-identity-migration.csv`. CategoryID `6` is labelled “People” in the source but contains individuals, collectives, representative descriptions and offices; those rows remain generic resources and are listed in `build/sandbox/reports/people-identity-review.csv` rather than being guessed into `/person/` or `/org/` namespaces.

The curated organisation enrichment predates the global entity conversion. Its reviewed internal agents now use the current `/pid/org/` convention; historical `/pid/organization/` IRIs are no longer minted. Candidate generation reuses the canonical ATNS organisation IRI instead of manufacturing a second agent identity.

Blank source lookup entries are not turned into invented vocabulary concepts. The affected resource is retained while that classification triple is omitted and reported. Public entities or references without any source display label are omitted and reported because loading them would recreate unlabeled resources in Prez.

The sandbox currently publishes `Entities`, `Refs`, `Entity_Entity`, `Entity_Refs`, `Entity_SubCategory` and `Entity_SubjectMatter`. It reads `Additional` only to apply the confidential-record safeguard; no `Additional` content is published. This is not an assertion that every table in the original ATNS database is publication-ready.

### Reviewed agreement URL repairs

The [link audit](../reports/broken-link-report.md) identifies evidence to review; redirects and candidate URLs are not approved repairs. Only add a row to [the repair register](../specs/agreement-url-repairs.csv) when an exact, already-public copy has been verified. Check the title, parties, date or edition as appropriate. A register extract, summary, or differently versioned copy is not a replacement for the agreement document. Approval of a link does not clear the underlying ATNS record for publication.

Record the agreement IRI, exact original URL, verified replacement, repair kind and verification date. Use `replacement` for a different copy/location and `https-normalisation` only for a scheme-only HTTP-to-HTTPS change. The first six repairs from catalogue PR #2 are already registered.

Apply the register offline to an **already filtered public demo entity export**:

```bash
task repair-demo-links INPUT=/path/to/public-demo/atns-entities.ttl
```

This writes `build/demo/atns-entities.ttl` with one current `schema:url` per repaired agreement, plus `build/demo/provenance/atns-agreement-url-provenance.ttl`. The second file records `<current-document> dcterms:replaces <former-document>` or, for HTTPS normalisation, a description of the original URL statement without reasserting it as a live link. Review the outputs and keep that file outside catalogue sync paths (under `docs/` in the catalogue repo); do not add it to a manifest or to Prez. No profile change is needed to hide the dead URL.

The script accepts a record with its original URL or the already-applied replacement. It stops before writing if a target is missing or not an Agreement, the URL has drifted, multiple links are present, or the register repeats a record. Resolve such cases explicitly, particularly if a later export withholds a record. This is a post-export step: it does not change the source XML, the sandbox or sample build, or ODRL. Run it again whenever the demo export is regenerated, before copying the reviewed output to the catalogue branch.

## Manual source updates

An updated export with the same columns and additional or changed rows is handled deliberately:

1. Replace the private XML table files under `raw/xml/ATNS_XML_05Apr22/`.
2. Run `task accept-source`.
3. Review the resulting `specs/source-manifest.yaml` diff and the ignored `build/reports/removal-candidates.csv` report.
4. Resolve any removal candidates by deliberately updating the publication selection and published RDF; do not treat the report as an instruction to delete data automatically.
5. Run `task pipeline` and accept the update only when validation and the expected graph comparison pass.

`task accept-source` accepts row-only changes by recording the reviewed table checksums and row counts. It refuses column changes and rejects blank or duplicate source primary keys before updating the manifest.

New source rows are not published automatically because only records declared in `specs/public-sample-resources.csv` enter the RDF conversion. Adding a record requires a new selection entry with a unique source identity and globally unique HTTP(S) resource IRI. This prevents rerunning the transformation from creating another RDF resource for an already selected source row. A genuinely duplicated real-world record represented by two different source IDs cannot be resolved safely by automation and still requires reconciliation.

The preparation stage checks every selected entity and reference against the new export. It writes an `action=remove` candidate when a published row is missing, source-deleted or no longer public. A published relationship is also flagged when it depends on an entity marked for removal. If any candidates exist, conversion stops before generating a silently reduced RDF catalogue.

The golden graph check is expected to fail when an accepted source update legitimately changes published values or when a new resource is deliberately selected. That failure is the review point at which the curated aggregate, split files and golden baseline must be updated together.

## Golden graph and acceptance criteria

`tests/golden-baseline.yaml` freezes the approved graph characteristics:

- 291 triples
- no blank-node triples
- every entity soft-typed `catobjtyp:Agreement` is also typed `atns:Entity` and `schema:CreativeWork` and linked to the Keeping Place ATNS dataset with `schema:isPartOf`
- canonical sorted N-Triples SHA-256 `2c2e57cca572ed299b4e125b820eefc73f3628818cb6701c3d5087755bd043bc`
- 27 split resource item files plus the catalogue wrapper

`scripts/check_rdf_equivalence.py` rejects a conversion if the golden baseline changes unexpectedly, if any generated triple is missing or extra, or if the published split files cease to represent the same graph. Turtle whitespace, prefix choice and triple ordering may differ because RDF graph identity—not byte identity—is the preservation requirement.

## Current scope and replacement decision

The sample pipeline reproduces the complete current public sample exactly and remains the maintenance path for that 291-triple graph after review. The sandbox pipeline exercises the current mappings over the complete usable public subset of the six mapped tables, but it is not yet a production full-database publication converter. Additional ATNS tables, source-owner confirmation of publication filtering and sensitivity decisions, and vocabulary-overlay rules still require review before a production release.
