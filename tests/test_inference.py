from ml.predict import recommend


def test_recommend_returns_3_sports_and_3_twins():
    r = recommend(height_cm=185, age=25, gender="Male")
    assert len(r["top_sports"]) == 3
    assert all(0.0 <= c <= 1.0 for _, c in r["top_sports"])
    assert len(r["twins"]) == 3