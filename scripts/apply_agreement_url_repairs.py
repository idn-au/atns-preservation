"""Apply reviewed URL repairs to a public demo copy, with separate provenance."""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

from rdflib import BNode, Graph, Literal, URIRef
from rdflib.namespace import DCTERMS, RDF, RDFS, SDO, XSD

ROOT = Path(__file__).resolve().parent.parent
REGISTER = ROOT / "specs" / "agreement-url-repairs.csv"
AGREEMENT = URIRef("https://data.idnau.org/pid/vocab/cat-obj-types/Agreement")


@dataclass(frozen=True)
class Repair:
    resource_iri: str
    original_url: str
    replacement_url: str
    kind: str
    verified_on: str


def http_iri(value: str) -> URIRef:
    parts = urlsplit(value)
    if (
        parts.scheme not in {"http", "https"}
        or not parts.hostname
        or parts.username is not None
        or any(char.isspace() or char in '<>"{}|^' for char in value)
        or chr(92) in value
    ):
        raise ValueError(f"Expected a public HTTP(S) IRI: {value!r}")
    return URIRef(value)


def prepare_repairs(entities: Graph, repairs: list[Repair]) -> tuple[Graph, int]:
    """Validate the whole batch before updating the graph in memory."""
    provenance = Graph()
    provenance.bind("schema", SDO)
    provenance.bind("dcterms", DCTERMS)
    pending = []
    seen = set()
    for row in repairs:
        record = http_iri(row.resource_iri)
        previous = http_iri(row.original_url)
        current = http_iri(row.replacement_url)
        date.fromisoformat(row.verified_on)
        if record in seen or previous == current:
            raise ValueError(f"Duplicate or unchanged repair for {record}")
        seen.add(record)
        if (
            (record, RDF.type, SDO.CreativeWork) not in entities
            or (record, SDO.additionalType, AGREEMENT) not in entities
        ):
            raise ValueError(f"Agreement missing from this demo export: {record}")

        old_literal = Literal(str(previous), datatype=XSD.anyURI)
        new_literal = Literal(str(current), datatype=XSD.anyURI)
        urls = set(entities.objects(record, SDO.url))
        if urls == {old_literal}:
            pending.append((record, old_literal, new_literal))
        elif urls != {new_literal}:
            raise ValueError(f"Unexpected or multiple schema:url values for {record}")

        old_parts, new_parts = urlsplit(previous), urlsplit(current)
        normalisation = (
            old_parts.scheme == "http"
            and new_parts.scheme == "https"
            and old_parts[1:] == new_parts[1:]
        )
        if row.kind == "replacement" and not normalisation:
            provenance.add((current, DCTERMS.replaces, previous))
        elif row.kind == "https-normalisation" and normalisation:
            statement = BNode()
            provenance.add((statement, RDF.type, RDF.Statement))
            provenance.add((statement, RDF.subject, record))
            provenance.add((statement, RDF.predicate, SDO.url))
            provenance.add((statement, RDF.object, old_literal))
            provenance.add((
                statement,
                RDFS.comment,
                Literal(
                    "Original ATNS URL before normalising the scheme to HTTPS; "
                    "the publisher and document path are unchanged.",
                    lang="en",
                ),
            ))
        else:
            raise ValueError(f"Repair kind {row.kind!r} does not match the URLs for {record}")

    for record, old_literal, new_literal in pending:
        entities.remove((record, SDO.url, old_literal))
        entities.add((record, SDO.url, new_literal))
    return provenance, len(pending)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="Already-filtered public ATNS entities Turtle")
    parser.add_argument("--output", type=Path, default=ROOT / "build/demo/atns-entities.ttl")
    parser.add_argument(
        "--provenance", type=Path,
        default=ROOT / "build/demo/provenance/atns-agreement-url-provenance.ttl",
        help="Repository-only Turtle; do not add this file to a sync manifest",
    )
    args = parser.parse_args()
    if len({path.resolve() for path in (args.input, args.output, args.provenance, REGISTER)}) != 4:
        parser.error("Input, output, provenance, and repair register must be distinct files")

    with REGISTER.open(encoding="utf-8", newline="") as stream:
        repairs = [Repair(**row) for row in csv.DictReader(stream)]
    entities = Graph().parse(args.input, format="turtle")
    provenance, changed = prepare_repairs(entities, repairs)

    for path in (args.output, args.provenance):
        path.parent.mkdir(parents=True, exist_ok=True)
    entities.serialize(args.output, format="turtle")
    dates = ", ".join(sorted({row.verified_on for row in repairs}))
    args.provenance.write_text(
        f"# Editorial link verification dates: {dates}. Not a Prez sync artifact.\n"
        + provenance.serialize(format="turtle"),
        encoding="utf-8",
    )
    print(f"Updated {changed} of {len(repairs)} reviewed agreement URLs and wrote separate provenance.")


if __name__ == "__main__":
    main()
