"""Persistent Brain Decision 3: the Agent Workspace chat is a first-class interaction that
never requires creating a Draft. Real HTTP, real async worker processing, real cross-agent
isolation.
"""

import pytest

from app.auth.hashing import hash_password
from app.core.dependencies import get_embedding_provider
from app.database.session import build_sessionmaker
from app.database.shared_models import User
from app.main import app
from app.storage.filesystem import FilesystemStorage
from app.workers.enums import WorkItemState
from app.workers.executor import process_one_work_item
from app.workers.models import WorkItem as WorkItemModel


class FakeEmbeddingProvider:
    def embed(self, text: str) -> list[float]:
        return [0.0, 0.0]


class FakeTextGenerationProvider:
    def __init__(self, response: str = "Hello, how can I help with your project?") -> None:
        self.response = response
        self.prompts: list[str] = []

    def generate(self, prompt: str) -> str:
        self.prompts.append(prompt)
        return self.response


class FailingTextGenerationProvider:
    """Simulates a real, persistent provider failure (e.g. quota exhaustion) - used to drive a
    Work Item to terminal `failed`, the real precondition for the reply-status/retry tests
    below (mirrors `test_document_upload_api.py`'s own `_fail_a_document` pattern).
    """

    def generate(self, prompt: str) -> str:
        raise RuntimeError("Simulated provider outage.")


@pytest.fixture(autouse=True)
def _override_embedding_provider():
    app.dependency_overrides[get_embedding_provider] = lambda: FakeEmbeddingProvider(
    )
    yield
    app.dependency_overrides.pop(get_embedding_provider, None)


def _create_workspace(client, headers, *, topic="Coastal erosion") -> dict:
    response = client.post(
        "/agents", json={"project_title": "Thesis", "project_topic": topic}, headers=headers)
    return response.json()


def _process_next_work_item(db_engine, tmp_path, *, text_provider=None, enable_multi_pass_generation=True) -> bool:
    session = build_sessionmaker(db_engine)()
    try:
        storage = FilesystemStorage(tmp_path / "object-store")
        return process_one_work_item(
            session,
            text_provider=text_provider or FakeTextGenerationProvider(),
            embedding_provider=FakeEmbeddingProvider(),
            embedding_model_version="test-embedding-model",
            storage=storage,
            # Never make a real Wikipedia/web network call from a test (2026-09-30, extended
            # 2026-10-17) - mirrors every other fake provider above.
            background_knowledge_provider=lambda topic: None,
            web_fetch_provider=lambda url: None,
            enable_multi_pass_generation=enable_multi_pass_generation,
        )
    finally:
        session.close()


# --- Pagination (2026-09-23, real-traffic audit) -------------------------------------------


def test_list_conversations_respects_limit_and_reports_has_more(client, auth_headers):
    _create_workspace(client, auth_headers)
    for i in range(5):
        client.post("/writing/conversations",
                    json={"title": f"Conversation {i}"}, headers=auth_headers)

    response = client.get("/writing/conversations",
                          params={"limit": 3}, headers=auth_headers)

    assert response.status_code == 200
    body = response.json()
    assert len(body["conversations"]) == 3
    assert body["has_more"] is True


def test_list_conversations_offset_skips_already_seen_conversations(client, auth_headers):
    _create_workspace(client, auth_headers)
    for i in range(5):
        client.post("/writing/conversations",
                    json={"title": f"Conversation {i}"}, headers=auth_headers)

    first_page = client.get("/writing/conversations",
                            params={"limit": 3}, headers=auth_headers).json()
    second_page = client.get(
        "/writing/conversations", params={"limit": 3, "offset": 3}, headers=auth_headers
    ).json()

    assert len(second_page["conversations"]) == 2
    assert second_page["has_more"] is False
    first_ids = {c["conversation_id"] for c in first_page["conversations"]}
    second_ids = {c["conversation_id"] for c in second_page["conversations"]}
    assert first_ids.isdisjoint(second_ids)


def test_list_conversation_messages_respects_limit_and_reports_has_more(client, auth_headers):
    _create_workspace(client, auth_headers)
    conversation = client.post(
        "/writing/conversations", json={}, headers=auth_headers).json()
    for i in range(5):
        client.post(
            f"/writing/conversations/{conversation['conversation_id']}/messages",
            json={"content": f"message {i}"},
            headers=auth_headers,
        )

    response = client.get(
        f"/writing/conversations/{conversation['conversation_id']}/messages",
        params={"limit": 3},
        headers=auth_headers,
    )

    assert response.status_code == 200
    body = response.json()
    assert len(body["messages"]) == 3
    assert body["has_more"] is True
    # offset=0 is the tail of the conversation (most recent messages), not the start - a chat
    # UI's initial load should show recent messages, not message #1 of a long conversation.
    # Each page is still returned oldest-first internally for display.
    assert [m["content"] for m in body["messages"]] == [
        "message 2", "message 3", "message 4"]


def test_list_conversation_messages_offset_returns_the_older_page_in_order(client, auth_headers):
    _create_workspace(client, auth_headers)
    conversation = client.post(
        "/writing/conversations", json={}, headers=auth_headers).json()
    for i in range(5):
        client.post(
            f"/writing/conversations/{conversation['conversation_id']}/messages",
            json={"content": f"message {i}"},
            headers=auth_headers,
        )

    # offset advances backward through history from the tail, so offset=3 skips the 3 most
    # recent messages (2, 3, 4) and returns what's left, oldest-first.
    second_page = client.get(
        f"/writing/conversations/{conversation['conversation_id']}/messages",
        params={"limit": 3, "offset": 3},
        headers=auth_headers,
    ).json()

    assert [m["content"]
            for m in second_page["messages"]] == ["message 0", "message 1"]
    assert second_page["has_more"] is False


def test_start_conversation_returns_the_created_conversation(client, auth_headers):
    _create_workspace(client, auth_headers)

    response = client.post("/writing/conversations",
                           json={"title": "Planning chat"}, headers=auth_headers)

    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "Planning chat"
    assert body["status"] == "active"


def test_send_message_and_receive_a_reply(client, auth_headers, db_engine, tmp_path):
    _create_workspace(client, auth_headers)
    conversation = client.post(
        "/writing/conversations", json={}, headers=auth_headers).json()

    response = client.post(
        f"/writing/conversations/{conversation['conversation_id']}/messages",
        json={
            "content": "Remember that the methodology for this project is a LIDAR survey."},
        headers=auth_headers,
    )
    assert response.status_code == 202
    assert response.json()["state"] == "queued"

    assert _process_next_work_item(
        db_engine, tmp_path, text_provider=FakeTextGenerationProvider("Understood.")) is True

    messages = client.get(
        f"/writing/conversations/{conversation['conversation_id']}/messages", headers=auth_headers
    ).json()["messages"]
    assert len(messages) == 2
    assert messages[0]["direction"] == "user_request"
    assert messages[1]["direction"] == "system_response"
    assert messages[1]["content"] == "Understood."


def test_sending_a_message_with_a_segment_applies_its_instructions_to_the_real_prompt(
    client, auth_headers, db_engine, tmp_path
):
    _create_workspace(client, auth_headers)
    segment = client.post(
        "/writing/segments",
        json={"name": "Background of the Study",
              "instructions": "Always cite at least two sources."},
        headers=auth_headers,
    ).json()
    conversation = client.post(
        "/writing/conversations", json={}, headers=auth_headers).json()

    response = client.post(
        f"/writing/conversations/{conversation['conversation_id']}/messages",
        json={"content": "Write the opening paragraph.",
              "segment_id": segment["segment_id"]},
        headers=auth_headers,
    )
    assert response.status_code == 202

    provider = FakeTextGenerationProvider("Draft text.")
    assert _process_next_work_item(
        db_engine, tmp_path, text_provider=provider) is True

    real_prompt = provider.prompts[0]
    assert "## SEGMENT INSTRUCTIONS (Background of the Study)" in real_prompt
    assert "Always cite at least two sources." in real_prompt


def test_sending_a_message_with_an_unknown_segment_id_returns_404(client, auth_headers):
    _create_workspace(client, auth_headers)
    conversation = client.post(
        "/writing/conversations", json={}, headers=auth_headers).json()

    response = client.post(
        f"/writing/conversations/{conversation['conversation_id']}/messages",
        json={"content": "Write something.", "segment_id": 999999},
        headers=auth_headers,
    )

    assert response.status_code == 404
    assert response.json()["error_type"] == "WritingSegmentNotFoundError"


def test_sending_a_message_with_another_users_segment_id_returns_404(client, db_engine, auth_headers):
    _create_workspace(client, auth_headers)
    segment = client.post(
        "/writing/segments", json={"name": "Background", "instructions": "x"}, headers=auth_headers
    ).json()

    session = build_sessionmaker(db_engine)()
    try:
        session.add(User(username="intruder2",
                    password_hash=hash_password("intruder-pass1")))
        session.commit()
    finally:
        session.close()
    intruder_login = client.post(
        "/auth/login", json={"username": "intruder2", "password": "intruder-pass1"})
    intruder_headers = {
        "Authorization": f"Bearer {intruder_login.json()['access_token']}"}
    client.post("/agents", json={"project_title": "Intruder Thesis",
                "project_topic": "Other"}, headers=intruder_headers)
    intruder_conversation = client.post(
        "/writing/conversations", json={}, headers=intruder_headers).json()

    response = client.post(
        f"/writing/conversations/{intruder_conversation['conversation_id']}/messages",
        json={"content": "Write something.",
              "segment_id": segment["segment_id"]},
        headers=intruder_headers,
    )

    assert response.status_code == 404
    assert response.json()["error_type"] == "WritingSegmentNotFoundError"


def test_sending_a_message_with_no_segment_renders_the_placeholder(client, auth_headers, db_engine, tmp_path):
    _create_workspace(client, auth_headers)
    conversation = client.post(
        "/writing/conversations", json={}, headers=auth_headers).json()
    client.post(
        f"/writing/conversations/{conversation['conversation_id']}/messages",
        json={"content": "Write something."},
        headers=auth_headers,
    )

    provider = FakeTextGenerationProvider("Draft text.")
    assert _process_next_work_item(
        db_engine, tmp_path, text_provider=provider) is True

    assert "No project segment was selected for this message." in provider.prompts[0]


def test_a_message_over_the_length_limit_is_rejected(client, auth_headers):
    _create_workspace(client, auth_headers)
    conversation = client.post(
        "/writing/conversations", json={}, headers=auth_headers).json()

    response = client.post(
        f"/writing/conversations/{conversation['conversation_id']}/messages",
        json={"content": "x" * 8001},
        headers=auth_headers,
    )

    assert response.status_code == 422


def test_a_message_at_exactly_the_length_limit_is_accepted(client, auth_headers):
    _create_workspace(client, auth_headers)
    conversation = client.post(
        "/writing/conversations", json={}, headers=auth_headers).json()

    response = client.post(
        f"/writing/conversations/{conversation['conversation_id']}/messages",
        json={"content": "x" * 8000},
        headers=auth_headers,
    )

    assert response.status_code == 202


def test_a_second_message_carries_prior_conversation_into_context(client, auth_headers, db_engine, tmp_path):
    """Verifies bounded conversation context actually reaches the assembled prompt for a real
    second message - a spying FakeTextGenerationProvider captures the real prompt text.
    """

    class SpyingProvider:
        def __init__(self):
            self.prompts = []

        def generate(self, prompt: str) -> str:
            self.prompts.append(prompt)
            return "Reply."

    _create_workspace(client, auth_headers)
    conversation = client.post(
        "/writing/conversations", json={}, headers=auth_headers).json()

    client.post(
        f"/writing/conversations/{conversation['conversation_id']}/messages",
        json={"content": "The methodology is a LIDAR survey."},
        headers=auth_headers,
    )
    spy = SpyingProvider()
    # Multi-pass generation isn't what this test exercises (conversation-history carryover is)
    # and would otherwise triple spy.prompts and shift every index below - opt out explicitly.
    _process_next_work_item(
        db_engine, tmp_path, text_provider=spy, enable_multi_pass_generation=False)

    client.post(
        f"/writing/conversations/{conversation['conversation_id']}/messages",
        json={"content": "What methodology did I just mention?"},
        headers=auth_headers,
    )
    _process_next_work_item(
        db_engine, tmp_path, text_provider=spy, enable_multi_pass_generation=False)

    assert len(spy.prompts) == 2
    # The second prompt's RELEVANT CONVERSATION CONTEXT section carries the first exchange.
    assert "The methodology is a LIDAR survey." in spy.prompts[1]
    assert "Reply." in spy.prompts[1]


def test_conversations_and_messages_do_not_leak_across_agents(client, auth_headers, db_engine, tmp_path):
    _create_workspace(client, auth_headers)
    conversation = client.post(
        "/writing/conversations", json={}, headers=auth_headers).json()
    client.post(
        f"/writing/conversations/{conversation['conversation_id']}/messages",
        json={"content": "Secret project detail."},
        headers=auth_headers,
    )

    session = build_sessionmaker(db_engine)()
    try:
        session.add(User(username="intruder-chat",
                    password_hash=hash_password("intruder-pass1")))
        session.commit()
    finally:
        session.close()
    intruder_login = client.post(
        "/auth/login", json={"username": "intruder-chat", "password": "intruder-pass1"})
    intruder_headers = {
        "Authorization": f"Bearer {intruder_login.json()['access_token']}"}
    client.post("/agents", json={"project_title": "Other",
                "project_topic": "Other"}, headers=intruder_headers)

    # The intruder cannot read the victim's conversation's messages.
    response = client.get(
        f"/writing/conversations/{conversation['conversation_id']}/messages", headers=intruder_headers
    )
    assert response.status_code == 404

    # The intruder cannot post into the victim's conversation either.
    response = client.post(
        f"/writing/conversations/{conversation['conversation_id']}/messages",
        json={"content": "injected"},
        headers=intruder_headers,
    )
    assert response.status_code == 404

    # The intruder's own conversation listing never includes the victim's conversation.
    intruder_conversations = client.get(
        "/writing/conversations", headers=intruder_headers).json()
    assert intruder_conversations["conversations"] == []


# --- DELETE /writing/conversations/{conversation_id} ----------------------------------------


def test_deleting_a_conversation_returns_204_and_it_disappears_from_listing(client, auth_headers):
    _create_workspace(client, auth_headers)
    conversation = client.post(
        "/writing/conversations", json={}, headers=auth_headers).json()

    response = client.delete(
        f"/writing/conversations/{conversation['conversation_id']}", headers=auth_headers)

    assert response.status_code == 204
    listing = client.get("/writing/conversations",
                         headers=auth_headers).json()["conversations"]
    assert listing == []


def test_a_deleted_conversation_can_no_longer_be_read_from_or_sent_to(client, auth_headers):
    _create_workspace(client, auth_headers)
    conversation = client.post(
        "/writing/conversations", json={}, headers=auth_headers).json()
    client.delete(
        f"/writing/conversations/{conversation['conversation_id']}", headers=auth_headers)

    read_response = client.get(
        f"/writing/conversations/{conversation['conversation_id']}/messages", headers=auth_headers
    )
    assert read_response.status_code == 404

    send_response = client.post(
        f"/writing/conversations/{conversation['conversation_id']}/messages",
        json={"content": "Should be rejected."},
        headers=auth_headers,
    )
    assert send_response.status_code == 404


def test_deleting_a_conversation_cancels_its_still_queued_reply(client, auth_headers, db_engine):
    """Regression test: a reply Work Item queued right before its conversation is deleted used
    to sit there until the executor eventually claimed it, burned its retry budget discovering
    the conversation was gone, and only then reached `failed` - wasted work for something
    guaranteed to fail. Deleting the conversation should cancel it immediately instead.
    """
    _create_workspace(client, auth_headers)
    conversation = client.post(
        "/writing/conversations", json={}, headers=auth_headers).json()
    client.post(
        f"/writing/conversations/{conversation['conversation_id']}/messages",
        json={"content": "Will this reply survive?"},
        headers=auth_headers,
    )

    response = client.delete(
        f"/writing/conversations/{conversation['conversation_id']}", headers=auth_headers)
    assert response.status_code == 204

    session = build_sessionmaker(db_engine)()
    try:
        items = session.query(WorkItemModel).all()
        assert len(items) == 1
        assert items[0].state == WorkItemState.FAILED
        # cancelled outright, not discovered via a real attempt
        assert items[0].attempts == 0
    finally:
        session.close()


def test_deleting_an_already_deleted_conversation_returns_404(client, auth_headers):
    _create_workspace(client, auth_headers)
    conversation = client.post(
        "/writing/conversations", json={}, headers=auth_headers).json()
    client.delete(
        f"/writing/conversations/{conversation['conversation_id']}", headers=auth_headers)

    response = client.delete(
        f"/writing/conversations/{conversation['conversation_id']}", headers=auth_headers)

    assert response.status_code == 404


def test_deleting_a_nonexistent_conversation_returns_404(client, auth_headers):
    _create_workspace(client, auth_headers)

    response = client.delete(
        "/writing/conversations/999999", headers=auth_headers)

    assert response.status_code == 404


def test_deleting_another_users_conversation_is_rejected_as_not_found(client, db_engine, auth_headers):
    _create_workspace(client, auth_headers)
    conversation = client.post(
        "/writing/conversations", json={}, headers=auth_headers).json()

    session = build_sessionmaker(db_engine)()
    try:
        session.add(User(username="intruder-delete-chat",
                    password_hash=hash_password("intruder-pass1")))
        session.commit()
    finally:
        session.close()
    intruder_login = client.post(
        "/auth/login", json={"username": "intruder-delete-chat", "password": "intruder-pass1"})
    intruder_headers = {
        "Authorization": f"Bearer {intruder_login.json()['access_token']}"}
    client.post("/agents", json={"project_title": "Other",
                "project_topic": "Other"}, headers=intruder_headers)

    response = client.delete(
        f"/writing/conversations/{conversation['conversation_id']}", headers=intruder_headers)

    assert response.status_code == 404
    listing = client.get("/writing/conversations",
                         headers=auth_headers).json()["conversations"]
    assert len(listing) == 1  # untouched


# --- GET/POST /writing/conversations/{conversation_id}/reply-status/{work_item_id} ----------
# The real gap this closes: before this, a genuinely failed chat reply was indistinguishable
# from one that was just slow - the frontend's only signal was a fixed client-side poll window
# expiring with no explanation and no way to recover short of sending the message again.


def _send_and_get_work_item_id(client, auth_headers, conversation_id: int, content: str = "Hello") -> int:
    response = client.post(
        f"/writing/conversations/{conversation_id}/messages",
        json={"content": content},
        headers=auth_headers,
    )
    assert response.status_code == 202
    return response.json()["work_item_id"]


def test_reply_status_is_queued_before_the_worker_runs(client, auth_headers):
    _create_workspace(client, auth_headers)
    conversation = client.post(
        "/writing/conversations", json={}, headers=auth_headers).json()
    work_item_id = _send_and_get_work_item_id(
        client, auth_headers, conversation["conversation_id"])

    response = client.get(
        f"/writing/conversations/{conversation['conversation_id']}/reply-status/{work_item_id}",
        headers=auth_headers,
    )

    assert response.status_code == 200
    body = response.json()
    assert body["state"] == "queued"
    assert body["last_error"] is None


def test_reply_status_is_succeeded_after_the_worker_runs(client, auth_headers, db_engine, tmp_path):
    _create_workspace(client, auth_headers)
    conversation = client.post(
        "/writing/conversations", json={}, headers=auth_headers).json()
    work_item_id = _send_and_get_work_item_id(
        client, auth_headers, conversation["conversation_id"])
    _process_next_work_item(db_engine, tmp_path)

    response = client.get(
        f"/writing/conversations/{conversation['conversation_id']}/reply-status/{work_item_id}",
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert response.json()["state"] == "succeeded"


def _fail_a_reply(client, auth_headers, db_engine, tmp_path, conversation_id: int) -> int:
    work_item_id = _send_and_get_work_item_id(
        client, auth_headers, conversation_id)
    for _ in range(3):  # DEFAULT_MAX_ATTEMPTS - exhaust retries so it reaches `failed`
        _process_next_work_item(db_engine, tmp_path,
                                text_provider=FailingTextGenerationProvider())
    return work_item_id


def test_reply_status_includes_the_real_failure_reason_once_failed(client, auth_headers, db_engine, tmp_path):
    _create_workspace(client, auth_headers)
    conversation = client.post(
        "/writing/conversations", json={}, headers=auth_headers).json()
    work_item_id = _fail_a_reply(
        client, auth_headers, db_engine, tmp_path, conversation["conversation_id"])

    response = client.get(
        f"/writing/conversations/{conversation['conversation_id']}/reply-status/{work_item_id}",
        headers=auth_headers,
    )

    assert response.status_code == 200
    body = response.json()
    assert body["state"] == "failed"
    assert "Simulated provider outage" in body["last_error"]


def test_retrying_a_failed_reply_succeeds_and_produces_a_message(client, auth_headers, db_engine, tmp_path):
    _create_workspace(client, auth_headers)
    conversation = client.post(
        "/writing/conversations", json={}, headers=auth_headers).json()
    conversation_id = conversation["conversation_id"]
    work_item_id = _fail_a_reply(
        client, auth_headers, db_engine, tmp_path, conversation_id)

    response = client.post(
        f"/writing/conversations/{conversation_id}/reply-status/{work_item_id}/retry",
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert response.json()["state"] == "queued"

    assert _process_next_work_item(
        db_engine, tmp_path, text_provider=FakeTextGenerationProvider("Recovered.")) is True
    messages = client.get(
        f"/writing/conversations/{conversation_id}/messages", headers=auth_headers).json()["messages"]
    assert len(messages) == 2
    assert messages[1]["content"] == "Recovered."


def test_retrying_a_queued_reply_returns_409(client, auth_headers):
    _create_workspace(client, auth_headers)
    conversation = client.post(
        "/writing/conversations", json={}, headers=auth_headers).json()
    work_item_id = _send_and_get_work_item_id(
        client, auth_headers, conversation["conversation_id"])

    response = client.post(
        f"/writing/conversations/{conversation['conversation_id']}/reply-status/{work_item_id}/retry",
        headers=auth_headers,
    )

    assert response.status_code == 409
    assert response.json()["error_type"] == "ChatReplyCannotBeRetriedError"


def test_retrying_a_succeeded_reply_returns_409(client, auth_headers, db_engine, tmp_path):
    _create_workspace(client, auth_headers)
    conversation = client.post(
        "/writing/conversations", json={}, headers=auth_headers).json()
    work_item_id = _send_and_get_work_item_id(
        client, auth_headers, conversation["conversation_id"])
    _process_next_work_item(db_engine, tmp_path)

    response = client.post(
        f"/writing/conversations/{conversation['conversation_id']}/reply-status/{work_item_id}/retry",
        headers=auth_headers,
    )

    assert response.status_code == 409


def test_reply_status_for_a_nonexistent_work_item_returns_404(client, auth_headers):
    _create_workspace(client, auth_headers)
    conversation = client.post(
        "/writing/conversations", json={}, headers=auth_headers).json()

    response = client.get(
        f"/writing/conversations/{conversation['conversation_id']}/reply-status/999999",
        headers=auth_headers,
    )

    assert response.status_code == 404
    assert response.json()["error_type"] == "ChatReplyWorkItemNotFoundError"


def test_reply_status_for_a_work_item_from_another_conversation_returns_404(client, auth_headers):
    """A real cross-conversation probing risk this closes: without checking that the
    work_item_id's own payload_reference actually names this conversation, any conversation the
    caller owns would have been enough to poll any other conversation's (even another user's)
    generation status - see GetChatReplyStatusUseCase's own docstring.
    """
    _create_workspace(client, auth_headers)
    conversation_a = client.post(
        "/writing/conversations", json={}, headers=auth_headers).json()
    conversation_b = client.post(
        "/writing/conversations", json={}, headers=auth_headers).json()
    work_item_id = _send_and_get_work_item_id(
        client, auth_headers, conversation_a["conversation_id"])

    response = client.get(
        f"/writing/conversations/{conversation_b['conversation_id']}/reply-status/{work_item_id}",
        headers=auth_headers,
    )

    assert response.status_code == 404
    assert response.json()["error_type"] == "ChatReplyWorkItemNotFoundError"


def test_reply_status_for_another_users_conversation_returns_404(client, db_engine, auth_headers):
    _create_workspace(client, auth_headers)
    conversation = client.post(
        "/writing/conversations", json={}, headers=auth_headers).json()
    work_item_id = _send_and_get_work_item_id(
        client, auth_headers, conversation["conversation_id"])

    session = build_sessionmaker(db_engine)()
    try:
        session.add(User(username="intruder-reply-status",
                    password_hash=hash_password("intruder-pass1")))
        session.commit()
    finally:
        session.close()
    intruder_login = client.post(
        "/auth/login", json={"username": "intruder-reply-status", "password": "intruder-pass1"})
    intruder_headers = {
        "Authorization": f"Bearer {intruder_login.json()['access_token']}"}
    client.post("/agents", json={"project_title": "Other",
                "project_topic": "Other"}, headers=intruder_headers)

    response = client.get(
        f"/writing/conversations/{conversation['conversation_id']}/reply-status/{work_item_id}",
        headers=intruder_headers,
    )

    assert response.status_code == 404
