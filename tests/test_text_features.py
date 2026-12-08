from src.text.name_normalizer import extract_planet_text_features, normalize_planet_name


def test_normalize_planet_name_preserves_and_standardizes():
    assert normalize_planet_name("Kepler-186 f") == "kepler-186 f"
    assert normalize_planet_name("HD\u2013209458\u00a0b") == "hd-209458 b"
    assert normalize_planet_name("TRAPPIST-1e [1]") == "trappist-1e"
    assert normalize_planet_name("   ") is None


def test_extract_planet_text_features():
    feats = extract_planet_text_features("Kepler-186 f [2]")
    assert feats["normalized_planet_name"] == "kepler-186 f"
    assert feats["planet_designation_letter"] == "f"
    assert feats["has_catalog_prefix"] is True
    assert feats["has_bracket_note"] is True
    assert feats["name_token_count"] == 2
