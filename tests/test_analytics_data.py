import unittest

from data import load_data
from filters import apply_filters, filtered_country_medals
from tabs.tab2_global import _global_figures


class AnalyticsDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.data = load_data()

    def test_data_is_cached_and_mappings_cover_dashboard_sources(self) -> None:
        self.assertIs(load_data(), self.data)
        participant_nocs = set(
            self.data["athletes"]["country_code"].dropna().astype(str)
        )
        mapped_nocs = set(self.data["nocs"]["code"].astype(str))
        self.assertEqual(len(participant_nocs), 206)
        self.assertTrue(participant_nocs.issubset(mapped_nocs))
        self.assertFalse(self.data["nocs"]["continent"].isna().any())
        self.assertFalse(
            self.data["venues"][["latitude", "longitude"]].isna().any().any()
        )

        medal_nocs = set(self.data["medals_total"]["country_code"].astype(str))
        iso_codes = self.data["nocs"].set_index("code")["iso_alpha"]
        self.assertEqual(
            medal_nocs
            - set(iso_codes[iso_codes.notna()].index.astype(str)),
            {"AIN", "EOR"},
        )

    def test_cleaning_parses_lists_age_and_zero_measurements(self) -> None:
        athletes = self.data["athletes"]
        self.assertIsInstance(athletes.iloc[0]["disciplines"], list)
        self.assertEqual(
            athletes.iloc[0]["age"],
            32,
        )
        self.assertGreater(athletes["height"].isna().sum(), 6000)
        self.assertGreater(athletes["weight"].isna().sum(), 10000)

    def test_shared_filters_cover_noc_sport_and_medal_type(self) -> None:
        filtered = apply_filters(
            self.data["medals"],
            nocs=["USA"],
            sports=["Swimming"],
            medals=["Gold"],
        )
        self.assertFalse(filtered.empty)
        self.assertEqual(set(filtered["country_code"]), {"USA"})
        self.assertEqual(set(filtered["discipline"]), {"Swimming"})
        self.assertEqual(set(filtered["medal_type"]), {"Gold"})

        gold_only = apply_filters(
            self.data["medals_total"], nocs=["USA"], medals=["Gold"]
        )
        self.assertEqual(gold_only.iloc[0]["Gold Medal"], 40)
        self.assertEqual(gold_only.iloc[0]["Total"], 40)
        self.assertEqual(gold_only.iloc[0]["Silver Medal"], 0)

    def test_country_totals_use_official_totals_or_sport_medal_records(self) -> None:
        all_sports = filtered_country_medals(
            self.data["medals_total"], self.data["medals"]
        )
        archery = filtered_country_medals(
            self.data["medals_total"], self.data["medals"], sports=["Archery"]
        )
        no_medals = filtered_country_medals(
            self.data["medals_total"], self.data["medals"], medals=[]
        )
        self.assertEqual(int(all_sports["Total"].sum()), 1043)
        self.assertEqual(
            int(archery["Total"].sum()),
            int(self.data["medals"].query("discipline == 'Archery'").shape[0]),
        )
        self.assertEqual(int(no_medals["Total"].sum()), 0)

    def test_global_charts_render_for_subset_and_empty_medals(self) -> None:
        subset_figures = _global_figures(
            self.data, ["USA"], ["Swimming"], ["Gold"]
        )
        empty_figures = _global_figures(self.data, None, None, [])
        self.assertEqual(len(subset_figures), 3)
        self.assertTrue(
            all(figure.data or figure.layout.annotations for figure in empty_figures)
        )


if __name__ == "__main__":
    unittest.main()
