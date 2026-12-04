def _create_workspace(client, headers) -> dict:
    response = client.post(
        "/agents",
        json={"project_title": "Thesis", "project_topic": "Coastal erosion"},
        headers=headers,
    )
    return response.json()


def test_list_chapters_without_authentication_returns_401(client):
    response = client.get("/chapters")

    assert response.status_code == 401


def test_starting_chapters_without_an_agent_returns_404(client, auth_headers):
    response = client.post("/chapters", json={"guide_slug": "generic_apa7"}, headers=auth_headers)

    assert response.status_code == 404
    assert response.json()["error_type"] == "AgentNotFoundForUserError"


def test_starting_chapters_creates_three_chapters_with_every_section(client, auth_headers):
    _create_workspace(client, auth_headers)

    response = client.post("/chapters", json={"guide_slug": "generic_apa7"}, headers=auth_headers)

    assert response.status_code == 201
    chapters = response.json()["chapters"]
    assert [chapter["chapter_number"] for chapter in chapters] == [1, 2, 3]
    assert chapters[0]["title"] == "Chapter 1: Introduction"
    assert chapters[0]["guide_slug"] == "generic_apa7"
    assert chapters[0]["guide_version"] == 1
    assert [section["name"] for section in chapters[0]["sections"]] == [
        "Ch1: Background of the Study",
        "Ch1: Statement of the Problem",
        "Ch1: Research Objectives and Questions",
    ]
    assert all(section["content"] is None for section in chapters[0]["sections"])


def test_listing_chapters_after_starting_shows_the_outline(client, auth_headers):
    _create_workspace(client, auth_headers)
    client.post("/chapters", json={"guide_slug": "generic_apa7"}, headers=auth_headers)

    listed = client.get("/chapters", headers=auth_headers)

    assert listed.status_code == 200
    chapters = listed.json()["chapters"]
    assert len(chapters) == 3
    assert sum(len(chapter["sections"]) for chapter in chapters) == 9


def test_listing_before_starting_returns_an_empty_outline(client, auth_headers):
    _create_workspace(client, auth_headers)

    listed = client.get("/chapters", headers=auth_headers)

    assert listed.status_code == 200
    assert listed.json()["chapters"] == []


def test_starting_twice_is_refused(client, auth_headers):
    _create_workspace(client, auth_headers)
    client.post("/chapters", json={"guide_slug": "generic_apa7"}, headers=auth_headers)

    second = client.post("/chapters", json={"guide_slug": "education_faculty"}, headers=auth_headers)

    assert second.status_code == 409
    assert second.json()["error_type"] == "ProjectChaptersAlreadyExistError"

    listed = client.get("/chapters", headers=auth_headers)
    assert {chapter["guide_slug"] for chapter in listed.json()["chapters"]} == {"generic_apa7"}


def test_starting_with_an_unknown_guide_returns_404(client, auth_headers):
    _create_workspace(client, auth_headers)

    response = client.post("/chapters", json={"guide_slug": "not-a-guide"}, headers=auth_headers)

    assert response.status_code == 404
    assert response.json()["error_type"] == "GuideNotFoundError"


def test_saving_section_content_stores_it_under_its_chapter(client, auth_headers):
    _create_workspace(client, auth_headers)
    started = client.post("/chapters", json={"guide_slug": "generic_apa7"}, headers=auth_headers)
    section = started.json()["chapters"][0]["sections"][0]

    response = client.put(
        f"/chapters/sections/{section['section_id']}",
        json={"content": "Background chapter text, grounded in three studies."},
        headers=auth_headers,
    )

    assert response.status_code == 200
    body = response.json()
    assert body["content"] == "Background chapter text, grounded in three studies."
    assert body["word_count"] == 7
    assert body["name"] == "Ch1: Background of the Study"

    listed = client.get("/chapters", headers=auth_headers)
    stored = listed.json()["chapters"][0]["sections"][0]
    assert stored["word_count"] == 7


def test_saving_blank_section_content_returns_422(client, auth_headers):
    _create_workspace(client, auth_headers)
    started = client.post("/chapters", json={"guide_slug": "generic_apa7"}, headers=auth_headers)
    section = started.json()["chapters"][0]["sections"][0]

    response = client.put(
        f"/chapters/sections/{section['section_id']}",
        json={"content": "   "},
        headers=auth_headers,
    )

    assert response.status_code == 422
    assert response.json()["error_type"] == "EmptySectionContentError"
