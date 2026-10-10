"""v5.77 — the hit check as a page: the numbers Shyam keeps asking for
(how many entries, stops and targets were really hit) rendered from the
same script, per family and per print, with the Evidence Law label."""


def test_the_hits_page_renders_the_script_and_says_it_gates_nothing(user_client):
    r = user_client.get("/hits?days=14")
    assert r.status_code == 200
    assert "Hit check" in r.text and "family" in r.text and "verdict" in r.text
    assert "it gates nothing" in r.text and "NEW versioned engine" in r.text
    assert user_client.get("/hits?days=999").status_code == 200        # clamped, never an error
