"""Regression tests for scoped, offline URL repairs."""

import unittest

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, RDF, SDO, XSD

from scripts.apply_agreement_url_repairs import AGREEMENT, Repair, prepare_repairs

EX = Namespace("https://example.org/")
OLD = "http://example.org/old.pdf"
NEW = "https://example.org/new.pdf"


def url(value: str) -> Literal:
    return Literal(value, datatype=XSD.anyURI)


def agreement(graph: Graph, record: URIRef, original: str) -> None:
    graph.add((record, RDF.type, SDO.CreativeWork))
    graph.add((record, SDO.additionalType, AGREEMENT))
    graph.add((record, SDO.url, url(original)))


class AgreementUrlRepairTests(unittest.TestCase):
    def setUp(self) -> None:
        self.graph = Graph()
        agreement(self.graph, EX.agreement, OLD)
        self.repair = Repair(str(EX.agreement), OLD, NEW, "replacement", "2026-12-15")

    def test_replacement_changes_only_target_url_and_is_idempotent(self) -> None:
        agreement(self.graph, EX.unrelated, OLD)
        before = set(self.graph)
        provenance, count = prepare_repairs(self.graph, [self.repair])
        self.assertEqual(count, 1)
        self.assertEqual(set(self.graph) - before, {(EX.agreement, SDO.url, url(NEW))})
        self.assertEqual(before - set(self.graph), {(EX.agreement, SDO.url, url(OLD))})
        self.assertEqual(set(provenance), {(URIRef(NEW), DCTERMS.replaces, URIRef(OLD))})
        again, count = prepare_repairs(self.graph, [self.repair])
        self.assertEqual(count, 0)
        self.assertEqual(set(again), set(provenance))

    def test_https_normalisation_records_old_assertion_not_replacement(self) -> None:
        secure = "https://example.org/old.pdf"
        row = Repair(str(EX.agreement), OLD, secure, "https-normalisation", "2026-12-15")
        provenance, count = prepare_repairs(self.graph, [row])
        self.assertEqual(count, 1)
        self.assertEqual(set(self.graph.objects(EX.agreement, SDO.url)), {url(secure)})
        statement = provenance.value(predicate=RDF.subject, object=EX.agreement)
        self.assertIn((statement, RDF.predicate, SDO.url), provenance)
        self.assertIn((statement, RDF.object, url(OLD)), provenance)
        self.assertFalse(list(provenance.triples((None, DCTERMS.replaces, None))))
        self.assertFalse(list(provenance.triples((None, SDO.url, None))))

    def test_missing_target_does_not_apply_earlier_valid_repairs(self) -> None:
        missing = Repair(str(EX.missing), OLD, NEW, "replacement", "2026-12-15")
        before = set(self.graph)
        with self.assertRaisesRegex(ValueError, "Agreement missing"):
            prepare_repairs(self.graph, [self.repair, missing])
        self.assertEqual(set(self.graph), before)

    def test_rejects_unexpected_multi_valued_and_duplicate_repairs(self) -> None:
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            prepare_repairs(self.graph, [self.repair, self.repair])
        self.graph.add((EX.agreement, SDO.url, url(str(EX.other))))
        with self.assertRaisesRegex(ValueError, "Unexpected or multiple"):
            prepare_repairs(self.graph, [self.repair])

    def test_rejects_wrong_repair_kind(self) -> None:
        row = Repair(str(EX.agreement), OLD, NEW, "https-normalisation", "2026-12-15")
        with self.assertRaisesRegex(ValueError, "does not match"):
            prepare_repairs(self.graph, [row])
