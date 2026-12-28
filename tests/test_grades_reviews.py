"""Tests for the Open WebUI Grades.com tool. Every HTTP call is mocked; nothing reaches the network."""

import asyncio
import io
import json
import sys
import urllib.error
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import grades_reviews  # noqa: E402

COMPANY = "4b2551e3-0000-4000-8000-000000000001"
REVIEW = "4b2551e3-0000-4000-8000-000000000002"


def run(coro):
    return asyncio.run(coro)


class FakeSandbox:
    """Stands in for the Tool Sandbox's async http_request helper."""

    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    async def __call__(self, method, url, params=None, headers=None, json=None, data=None):
        self.calls.append({"method": method, "url": url, "params": params, "headers": headers, "json": json})
        status, body, extra = self.responses.pop(0)
        return {"status": status, "headers": extra, "text": body if isinstance(body, str) else _dumps(body)}


def _dumps(value):
    return json.dumps(value)


@pytest.fixture
def tool():
    t = grades_reviews.Tools()
    t.valves.api_key = "shared-key"
    return t


@pytest.fixture
def sandbox(monkeypatch):
    def install(*responses):
        fake = FakeSandbox([(r[0], r[1], r[2] if len(r) > 2 else {}) for r in responses])
        monkeypatch.setattr(grades_reviews, "http_request", fake, raising=False)
        return fake

    yield install


class Events:
    def __init__(self, answer=True):
        self.answer = answer
        self.asked = []
        self.emitted = []

    async def call(self, event):
        self.asked.append(event)
        return self.answer

    async def emit(self, event):
        self.emitted.append(event)


# --------------------------------------------------------------------- keys


def test_missing_key_is_reported(sandbox):
    fake = sandbox()
    result = run(grades_reviews.Tools().list_businesses())
    assert result == {"error": grades_reviews.KEY_MESSAGE}
    assert fake.calls == []


def test_user_key_wins_over_shared_key(tool, sandbox):
    fake = sandbox((200, {"data": []}))
    user = {"valves": SimpleNamespace(api_key="user-key")}
    run(tool.list_businesses(__user__=user))
    assert fake.calls[0]["headers"]["Authorization"] == "Bearer user-key"


def test_valves_mark_keys_as_passwords():
    for model in (grades_reviews.Tools.Valves, grades_reviews.Tools.UserValves):
        schema = model.model_json_schema()["properties"]["api_key"]
        assert schema["input"] == {"type": "password"}


# --------------------------------------------------------------------- reads


def test_list_businesses(tool, sandbox):
    fake = sandbox(
        (
            200,
            {
                "data": [
                    {
                        "uuid": COMPANY,
                        "name": "Acme Dental",
                        "location_nickname": "Downtown",
                        "address": {"city": "Paramus"},
                        "website": "https://acme.example",
                    }
                ]
            },
        )
    )
    events = Events()
    result = run(tool.list_businesses(__event_emitter__=events.emit))
    assert result == {
        "businesses": [
            {"id": COMPANY, "name": "Acme Dental", "location": "Downtown", "city": "Paramus", "website": "https://acme.example"}
        ],
        "count": 1,
    }
    call = fake.calls[0]
    assert call["method"] == "GET"
    assert call["url"] == "https://app.grades.com/api/v1/companies"
    assert call["headers"]["Authorization"] == "Bearer shared-key"
    assert call["headers"]["User-Agent"] == "open-webui-grades/0.1.0"
    assert events.emitted[-1]["data"]["done"] is True


def test_search_reviews_filters_and_mapping(tool, sandbox):
    fake = sandbox(
        (
            200,
            {
                "data": [
                    {
                        "uuid": REVIEW,
                        "source_name": "Google",
                        "rating": 2,
                        "author": "Sam",
                        "text": "Slow",
                        "text_notice": None,
                        "published_at": "2026-12-01T10:00:00Z",
                        "external_url": "https://g.example/r",
                        "response_text": None,
                        "needs_reply": True,
                    }
                ],
                "meta": {"next_cursor": "abc"},
            },
        )
    )
    result = run(
        tool.search_reviews(
            COMPANY.upper(),
            query=" slow ",
            needs_reply=True,
            min_rating=1,
            max_rating=3,
            published_from="2026-11-01",
            published_to="2026-11-30",
            limit=10,
        )
    )
    assert result["count"] == 1
    assert result["next_cursor"] == "abc"
    assert result["reviews"][0]["id"] == REVIEW
    assert result["reviews"][0]["needs_reply"] is True
    call = fake.calls[0]
    assert call["url"] == f"https://app.grades.com/api/v1/companies/{COMPANY}/reviews"
    assert call["params"] == {
        "s": "slow",
        "needs_reply": "true",
        "min_rating": 1,
        "max_rating": 3,
        "published_from": "2026-11-01",
        "published_to": "2026-11-30",
        "limit": 10,
    }


@pytest.mark.parametrize(
    "kwargs, message",
    [
        ({"company": "../admin"}, "Business ID must be an ID"),
        ({"company": COMPANY, "min_rating": 0}, "Lowest rating must be a whole number from 1 to 5."),
        ({"company": COMPANY, "published_from": "2026-02-30"}, "From date must be a date"),
        ({"company": COMPANY, "limit": 101}, "How many must be a whole number from 1 to 100."),
    ],
)
def test_search_reviews_checks_input_before_sending(tool, sandbox, kwargs, message):
    fake = sandbox()
    result = run(tool.search_reviews(**kwargs))
    assert result["error"].startswith(message)
    assert fake.calls == []


def test_review_summary(tool, sandbox):
    data = {"total": 12, "average_rating": 4.6, "unanswered": 3, "by_rating": {"5": 9}, "by_platform": []}
    fake = sandbox((200, {"data": data}))
    assert run(tool.review_summary(COMPANY, "2026-11-01", "2026-11-30")) == data
    assert fake.calls[0]["params"] == {"from": "2026-11-01", "to": "2026-11-30"}
    assert run(tool.review_summary(COMPANY, "2026-12-02", "2026-12-01")) == {
        "error": "The first day must be before the last day."
    }


def test_draft_reply_is_never_posted(tool, sandbox):
    fake = sandbox((200, {"data": {"draft": "Thank you, Sam!", "needs_review": False, "remaining_this_month": 41}}))
    result = run(tool.draft_reply(COMPANY, REVIEW, instructions="Mention parking"))
    assert result == {"draft": "Thank you, Sam!", "needs_review": False, "remaining_this_month": 41, "posted": False}
    call = fake.calls[0]
    assert call["method"] == "POST"
    assert call["url"].endswith(f"/companies/{COMPANY}/reviews/{REVIEW}/reply-draft")
    assert call["json"] == {"instructions": "Mention parking"}


def test_draft_reply_not_ready(tool, sandbox):
    sandbox((200, {"data": {"draft": ""}}))
    assert run(tool.draft_reply(COMPANY, REVIEW)) == {
        "error": "The draft is not ready yet. Please try again in a minute."
    }


# --------------------------------------------------------------------- review requests


def test_review_request_sends_only_after_ok(tool, sandbox):
    fake = sandbox((201, {"data": {"id": "rr_1", "status": "scheduled", "held_message": None}, "meta": {"existing": False}}))
    events = Events(answer=True)
    result = run(
        tool.send_review_request(
            COMPANY,
            " sam@example.com ",
            name="Sam",
            external_ref="JOB-42",
            delay_minutes=60,
            __event_call__=events.call,
            __event_emitter__=events.emit,
        )
    )
    assert result == {"sent": True, "request_id": "rr_1", "status": "scheduled", "existing": False, "note": None}
    assert events.asked[0]["type"] == "confirmation"
    assert "Sam <sam@example.com> in 60 minutes" in events.asked[0]["data"]["message"]
    assert fake.calls[0]["json"] == {
        "contact": {"email": "sam@example.com", "name": "Sam"},
        "channels": ["email"],
        "external_ref": "JOB-42",
        "delay_minutes": 60,
    }


def test_review_request_cancel_sends_nothing(tool, sandbox):
    fake = sandbox()
    result = run(tool.send_review_request(COMPANY, "sam@example.com", __event_call__=Events(answer=False).call))
    assert result == {"sent": False, "note": "Cancelled. Nothing was sent."}
    assert fake.calls == []


def test_review_request_dialog_error_sends_nothing(tool, sandbox):
    fake = sandbox()
    events = Events(answer={"error": "Client session disconnected."})
    result = run(tool.send_review_request(COMPANY, "sam@example.com", __event_call__=events.call))
    assert "nothing was sent" in result["error"]
    assert fake.calls == []


def test_review_request_without_chat_is_refused(tool, sandbox):
    fake = sandbox()
    result = run(tool.send_review_request(COMPANY, "sam@example.com"))
    assert "Nothing was sent" in result["error"]
    assert fake.calls == []


def test_review_request_can_be_turned_off(tool, sandbox):
    fake = sandbox()
    tool.valves.allow_review_requests = False
    events = Events()
    result = run(tool.send_review_request(COMPANY, "sam@example.com", __event_call__=events.call))
    assert "turned off" in result["error"]
    assert events.asked == [] and fake.calls == []


def test_review_request_checks_email_before_asking(tool, sandbox):
    fake = sandbox()
    events = Events()
    result = run(tool.send_review_request(COMPANY, "not an email", __event_call__=events.call))
    assert result == {"error": "Enter the customer's email address."}
    assert events.asked == [] and fake.calls == []


def test_review_request_existing_reference(tool, sandbox):
    sandbox((200, {"data": {"id": "rr_1", "status": "sent"}, "meta": {"existing": True}}))
    result = run(tool.send_review_request(COMPANY, "sam@example.com", external_ref="JOB-42", __event_call__=Events().call))
    assert result["sent"] is False and result["existing"] is True


# --------------------------------------------------------------------- errors


def test_api_error_detail(tool, sandbox):
    sandbox((403, {"title": "Forbidden", "detail": "This key cannot reach that business."}))
    assert run(tool.list_businesses()) == {"error": "This key cannot reach that business. (Grades.com, error 403)"}


def test_rate_limit_wait(tool, sandbox):
    sandbox((429, "{}", {"Retry-After": "30"}))
    assert run(tool.list_businesses()) == {"error": "Too many requests. Try again in 30 seconds. (Grades.com, error 429)"}


def test_unauthorized_points_to_key_page(tool, sandbox):
    sandbox((401, "not json"))
    assert run(tool.list_businesses())["error"].startswith("Add a Grades.com API key")


def test_unreadable_success(tool, sandbox):
    sandbox((200, "<html>"))
    assert "could not read" in run(tool.list_businesses())["error"]


def test_sandbox_failure_hides_details(tool, monkeypatch):
    async def broken(*args, **kwargs):
        raise RuntimeError("secret shared-key in a trace")

    monkeypatch.setattr(grades_reviews, "http_request", broken, raising=False)
    result = run(tool.list_businesses())
    assert result == {"error": "Could not reach Grades.com. Please try again."}


# --------------------------------------------------------------------- urllib path (no sandbox)


class FakeResponse(io.BytesIO):
    def __init__(self, status, body, headers=None):
        super().__init__(body.encode())
        self.status = status
        self.headers = headers or {}

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class FakeOpener:
    def __init__(self, outcome):
        self.outcome = outcome
        self.requests = []

    def open(self, request, timeout=None):
        self.requests.append(request)
        if isinstance(self.outcome, Exception):
            raise self.outcome
        return self.outcome


def test_urllib_path_builds_request(tool, monkeypatch):
    monkeypatch.delattr(grades_reviews, "http_request", raising=False)
    opener = FakeOpener(FakeResponse(200, json.dumps({"data": {"draft": "Hi", "needs_review": True}})))
    monkeypatch.setattr("urllib.request.build_opener", lambda *handlers: opener)
    result = run(tool.draft_reply(COMPANY, REVIEW, instructions="Be brief"))
    assert result["draft"] == "Hi" and result["needs_review"] is True
    request = opener.requests[0]
    assert request.get_method() == "POST"
    assert request.full_url == f"https://app.grades.com/api/v1/companies/{COMPANY}/reviews/{REVIEW}/reply-draft"
    assert request.get_header("Authorization") == "Bearer shared-key"
    assert json.loads(request.data) == {"instructions": "Be brief"}


def test_urllib_path_query_and_http_error(tool, monkeypatch):
    monkeypatch.delattr(grades_reviews, "http_request", raising=False)
    error = urllib.error.HTTPError(
        "https://app.grades.com", 429, "Too Many", {"Retry-After": "5"}, io.BytesIO(b'{"detail":"Slow down."}')
    )
    opener = FakeOpener(error)
    monkeypatch.setattr("urllib.request.build_opener", lambda *handlers: opener)
    result = run(tool.search_reviews(COMPANY, query="a b", limit=5))
    assert result == {"error": "Slow down. Try again in 5 seconds. (Grades.com, error 429)"}
    assert opener.requests[0].full_url.endswith(f"/companies/{COMPANY}/reviews?s=a+b&limit=5")


def test_urllib_path_network_error(tool, monkeypatch):
    monkeypatch.delattr(grades_reviews, "http_request", raising=False)
    monkeypatch.setattr("urllib.request.build_opener", lambda *handlers: FakeOpener(urllib.error.URLError("down")))
    assert run(tool.list_businesses()) == {"error": "Could not reach Grades.com. Please try again."}


def test_docstrings_use_param_fields():
    """Open WebUI reads only reST :param fields for argument descriptions."""
    for name in ("search_reviews", "review_summary", "draft_reply", "send_review_request"):
        doc = getattr(grades_reviews.Tools, name).__doc__
        assert ":param company:" in doc and "Args:" not in doc
