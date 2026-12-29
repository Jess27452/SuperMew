from __future__ import annotations

import time
import unittest
from unittest.mock import patch

import httpx

from backend.tools.pubmed_client import PubMedError, search_pubmed_articles

_XML = b"""<?xml version="1.0"?>
<PubmedArticleSet><PubmedArticle>
<MedlineCitation><PMID>12345</PMID><Article>
  <Journal><Title>Example Journal</Title><JournalIssue><PubDate>
    <Year>2024</Year></PubDate></JournalIssue></Journal>
  <ArticleTitle>A <i>biomedical</i> example</ArticleTitle>
  <Abstract><AbstractText Label="RESULTS">Example result.</AbstractText></Abstract>
  <PublicationTypeList><PublicationType>Observational Study</PublicationType></PublicationTypeList>
</Article></MedlineCitation>
<PubmedData><ArticleIdList><ArticleId IdType="doi">10.0000/example</ArticleId></ArticleIdList></PubmedData>
</PubmedArticle></PubmedArticleSet>"""


class PubMedClientTests(unittest.TestCase):
    def setUp(self) -> None:
        # Rate limit is tested operationally; unit tests do not wait on wall time.
        limiter = patch("backend.tools.pubmed_client._rate_limit")
        limiter.start()
        self.addCleanup(limiter.stop)

    def test_search_fetch_and_citation(self) -> None:
        calls = []

        def handle(request: httpx.Request) -> httpx.Response:
            calls.append(request)
            self.assertEqual(request.url.host, "eutils.ncbi.nlm.nih.gov")
            self.assertEqual(request.url.params["db"], "pubmed")
            if request.url.path.endswith("esearch.fcgi"):
                self.assertEqual(request.url.params["term"], "Alzheimer disease")
                self.assertEqual(request.url.params["retmax"], "2")
                return httpx.Response(
                    200,
                    json={"esearchresult": {"count": "2", "idlist": ["12345", "67890"]}},
                )
            self.assertEqual(request.url.params["id"], "12345,67890")
            return httpx.Response(200, content=_XML)

        result = search_pubmed_articles(
            "Alzheimer disease", 2, transport=httpx.MockTransport(handle)
        )
        self.assertEqual(len(calls), 2)
        self.assertEqual(result["total_matches"], 2)
        self.assertEqual(result["missing_pmids"], ["67890"])
        self.assertTrue(result["partial"])
        article = result["articles"][0]
        self.assertEqual(article["title"], "A biomedical example")
        self.assertEqual(article["url"], "https://pubmed.ncbi.nlm.nih.gov/12345/")
        self.assertEqual(article["abstract"], "RESULTS: Example result.")
        self.assertEqual(article["year"], "2024")
        self.assertEqual(article["doi"], "10.0000/example")
        self.assertEqual(article["publication_types"], ["Observational Study"])

    def test_no_results_does_not_fetch(self) -> None:
        def handle(request: httpx.Request) -> httpx.Response:
            self.assertTrue(request.url.path.endswith("esearch.fcgi"))
            return httpx.Response(200, json={"esearchresult": {"count": "0", "idlist": []}})

        result = search_pubmed_articles("rare topic", transport=httpx.MockTransport(handle))
        self.assertEqual(result["articles"], [])
        self.assertFalse(result["partial"])

    def test_rate_limit_is_failure(self) -> None:
        with self.assertRaises(PubMedError) as caught:
            search_pubmed_articles(
                "topic", transport=httpx.MockTransport(lambda _: httpx.Response(429))
            )
        self.assertEqual(caught.exception.code, "PUBMED_UPSTREAM_UNAVAILABLE")
        self.assertTrue(caught.exception.retryable)

    def test_invalid_pmid_is_not_fetched(self) -> None:
        def handle(request: httpx.Request) -> httpx.Response:
            self.assertTrue(request.url.path.endswith("esearch.fcgi"))
            return httpx.Response(
                200, json={"esearchresult": {"count": "1", "idlist": ["not-a-pmid"]}}
            )

        with self.assertRaisesRegex(PubMedError, "PUBMED_INVALID_RESPONSE"):
            search_pubmed_articles("topic", transport=httpx.MockTransport(handle))

    def test_fetch_failure_is_not_empty_success(self) -> None:
        def handle(request: httpx.Request) -> httpx.Response:
            if request.url.path.endswith("esearch.fcgi"):
                return httpx.Response(
                    200, json={"esearchresult": {"count": "1", "idlist": ["12345"]}}
                )
            return httpx.Response(200, content=b"<PubmedArticleSet/>")

        with self.assertRaisesRegex(PubMedError, "PUBMED_RECORDS_UNAVAILABLE"):
            search_pubmed_articles("topic", transport=httpx.MockTransport(handle))

    def test_cancelled_or_expired_request_never_contacts_ncbi(self) -> None:
        def forbidden(_: httpx.Request) -> httpx.Response:
            self.fail("Cancelled or expired request contacted the network")

        for kwargs, code in [
            ({"cancellation_probe": lambda: True}, "PUBMED_CANCELLED"),
            ({"deadline_at": time.monotonic() - 1}, "PUBMED_TIMEOUT"),
        ]:
            with self.subTest(code=code), self.assertRaisesRegex(PubMedError, code):
                search_pubmed_articles(
                    "topic", transport=httpx.MockTransport(forbidden), **kwargs
                )

    def test_blank_query_and_invalid_limit(self) -> None:
        for query, limit in [(" ", 2), ("topic", 9)]:
            with self.subTest(query=query, limit=limit):
                with self.assertRaisesRegex(PubMedError, "PUBMED_INVALID_QUERY"):
                    search_pubmed_articles(query, limit)
