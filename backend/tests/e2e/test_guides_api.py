_VALID_GUIDE = {
    "slug": "my_department_guide",
    "name": "My Department Guide",
    "description": "A guide imported by one account.",
    "version": 1,
    "is_nigerian": True,
    "chapter_titles": [[1, "Chapter 1: Introduction"], [2, "Chapter 2: Literature Review"], [3, "Chapter 3: Methodology"]],
    "rules": [
        {
            "rule_key": "ch1.background",
            "chapter_number": 1,
            "name": "Ch1: Background",
            "instructions": "Write the background.",
            "order": 1,
        },
        {
            "rule_key": "ch2.review",
            "chapter_number": 2,
            "name": "Ch2: Review",
            "instructions": "Write the review.",
            "order": 1,
        },
        {
            "rule_key": "ch3.method",
            "chapter_number": 3,
            "name": "Ch3: Method",
            "instructions": "Write the method.",
            "order": 1,
        },
    ],
}


def test_list_guides_without_authentication_returns_401(client):
    response = client.get("/guides")

    assert response.status_code == 401


def test_list_guides_includes_the_five_nigerian_formats_and_the_felc_example(client, auth_headers):
    response = client.get("/guides", headers=auth_headers)

    assert response.status_code == 200
    guides = response.json()["guides"]
    slugs = {guide["slug"] for guide in guides}
    assert "apa7_business_social_sciences" in slugs
    assert "engineering_report" in slugs
    assert "sciences_imrad" in slugs
    assert "education_faculty" in slugs
    assert "generic_apa7" in slugs
    assert "felc-unimas-fyp1" in slugs
    nigerian = [guide for guide in guides if guide["is_nigerian"]]
    assert len(nigerian) == 5


def test_preview_shows_every_chapter_and_the_department_confirmation_note(client, auth_headers):
    response = client.get("/guides/apa7_business_social_sciences", headers=auth_headers)

    assert response.status_code == 200
    body = response.json()
    assert [chapter["chapter_number"] for chapter in body["chapters"]] == [1, 2, 3]
    assert body["chapters"][0]["title"] == "Chapter 1: Introduction"
    assert body["chapters"][0]["rules"][0]["name"] == "Ch1: Background of the Study"
    assert "not an official rule" in body["department_confirmation_note"]
    assert [item[0] for item in body["extra_chapter_titles"]] == [4, 5]
    assert body["chapters"][2]["rules"][-1]["name"] == "Ch3: Ethical Considerations"


def test_preview_of_an_unknown_guide_returns_404(client, auth_headers):
    response = client.get("/guides/not-a-guide", headers=auth_headers)

    assert response.status_code == 404
    assert response.json()["error_type"] == "GuideNotFoundError"


def test_importing_a_valid_guide_returns_201_and_the_guide_is_listed(client, auth_headers):
    response = client.post("/guides/import", json={"guide": _VALID_GUIDE}, headers=auth_headers)

    assert response.status_code == 201
    assert response.json()["slug"] == "my_department_guide"
    assert response.json()["rule_count"] == 3

    listed = client.get("/guides", headers=auth_headers)
    assert "my_department_guide" in {guide["slug"] for guide in listed.json()["guides"]}


def test_importing_the_same_guide_version_twice_returns_409(client, auth_headers):
    client.post("/guides/import", json={"guide": _VALID_GUIDE}, headers=auth_headers)

    second = client.post("/guides/import", json={"guide": _VALID_GUIDE}, headers=auth_headers)

    assert second.status_code == 409
    assert second.json()["error_type"] == "DuplicateGuideVersionError"


def test_importing_a_guide_with_a_chapter_four_rule_returns_422(client, auth_headers):
    invalid = dict(_VALID_GUIDE)
    invalid["slug"] = "invalid_guide"
    invalid["rules"] = [
        *_VALID_GUIDE["rules"],
        {
            "rule_key": "ch4.results",
            "chapter_number": 4,
            "name": "Ch4: Results",
            "instructions": "Write the results.",
            "order": 1,
        },
    ]

    response = client.post("/guides/import", json={"guide": invalid}, headers=auth_headers)

    assert response.status_code == 422
    assert response.json()["error_type"] == "InvalidGuideError"
    assert "never generated" in response.text

    listed = client.get("/guides", headers=auth_headers)
    assert "invalid_guide" not in {guide["slug"] for guide in listed.json()["guides"]}
