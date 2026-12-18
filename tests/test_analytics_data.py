import unittest
from html import unescape

from data import load_data
from filters import apply_filters, filtered_country_medals
from app import build_app
from tabs.tab3_athletes import (
    build_age_figure,
    build_gender_figure,
    build_profile_card,
    prepare_athlete_demographics,
)
from tabs.tab2_global import _global_figures
from tabs.tab4_arena import (
    ALL_DATES,
    MAX_TIMELINE_ROWS,
    build_timeline_figure,
    build_venue_map,
    prepare_schedule_rows,
)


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

    def test_athlete_profile_card_handles_missing_values_and_medals(self) -> None:
        missing_profile = build_profile_card(
            self.data, str(self.data["athletes"].iloc[0]["code"])
        )
        self.assertIn("Generated initials avatar", missing_profile)
        self.assertIn("N/A", missing_profile)

        medal_row = self.data["medallists"].iloc[0]
        medal_profile = build_profile_card(
            self.data, str(medal_row["code_athlete"]), ["Gold"]
        )
        self.assertIn("Medals", medal_profile)
        self.assertIn(str(medal_row["medal_type"]), medal_profile)
        self.assertIn(str(medal_row["event"]), unescape(medal_profile))
        unmatched_sport_profile = build_profile_card(
            self.data,
            str(medal_row["code_athlete"]),
            nocs=[str(medal_row["country_code"])],
            sports=["No matching sport"],
        )
        self.assertIn(
            "No medals matching the selected filters.", unmatched_sport_profile
        )

        multi_discipline_athlete = self.data["athletes"].loc[
            self.data["athletes"]["disciplines"].map(len) > 1
        ].iloc[0]
        multi_profile = build_profile_card(
            self.data, str(multi_discipline_athlete["code"])
        )
        for discipline in multi_discipline_athlete["disciplines"]:
            self.assertIn(discipline, multi_profile)

    def test_athlete_demographics_apply_global_filters(self) -> None:
        athletes = prepare_athlete_demographics(
            self.data, ["USA"], ["Swimming"], ["Gold"]
        )
        self.assertFalse(athletes.empty)
        self.assertEqual(set(athletes["country_code"]), {"USA"})
        self.assertTrue(
            athletes["disciplines"].map(lambda values: "Swimming" in values).all()
        )
        selected_medal_codes = set(
            apply_filters(
                self.data["medallists"],
                nocs=["USA"],
                sports=["Swimming"],
                medals=["Gold"],
            )["code_athlete"].astype(str)
        )
        self.assertTrue(
            set(athletes["code"].astype(str)).issubset(selected_medal_codes)
        )
        self.assertTrue(build_age_figure(athletes).data)
        self.assertTrue(build_gender_figure(athletes).data)

    def test_schedule_preparation_keeps_unmatched_ceremony_rows_and_caps(self) -> None:
        ceremony_rows, ceremony_stats = prepare_schedule_rows(
            self.data, day="2024-07-26"
        )
        self.assertTrue(
            ceremony_rows["timeline_label"].str.contains("Opening Ceremony").any()
        )
        self.assertGreater(ceremony_stats["missing_metadata"], 0)
        self.assertTrue(ceremony_rows["start_date"].notna().all())
        self.assertTrue(ceremony_rows["end_date"].notna().all())
        self.assertTrue(ceremony_rows["end_estimated"].any())

        filtered_rows, _ = prepare_schedule_rows(
            self.data,
            nocs=["USA"],
            sports=["Swimming"],
            medals=["Gold"],
            day=ALL_DATES,
            max_rows=1000,
        )
        matched_medals = apply_filters(
            self.data["medallists"],
            nocs=["USA"],
            sports=["Swimming"],
            medals=["Gold"],
        )
        matched_events = set(
            zip(
                matched_medals["discipline"].astype(str),
                matched_medals["event"].astype(str),
            )
        )
        self.assertFalse(filtered_rows.empty)
        self.assertTrue(
            all(
                (str(row.discipline), str(row.event)) in matched_events
                for row in filtered_rows.itertuples()
            )
        )

        capped_rows, capped_stats = prepare_schedule_rows(
            self.data, day="All dates", max_rows=25
        )
        self.assertEqual(len(capped_rows), 25)
        self.assertGreater(capped_stats["truncated"], 0)
        self.assertLessEqual(len(capped_rows), MAX_TIMELINE_ROWS)
        self.assertIn(
            "Medal event",
            [trace.name for trace in build_timeline_figure(capped_rows).data],
        )

    def test_venue_map_includes_all_sites_and_distinguishes_low_confidence(self) -> None:
        all_venues = build_venue_map(self.data)
        paris_venues = build_venue_map(
            self.data, view="Paris / Île-de-France only"
        )
        trace_names = {trace.name for trace in all_venues.data}
        point_count = sum(len(trace.lat) for trace in all_venues.data)
        self.assertEqual(point_count, len(self.data["venues"]))
        self.assertEqual(trace_names, {"high", "low"})
        self.assertIsNotNone(all_venues.layout.map.bounds)
        self.assertLess(
            sum(len(trace.lat) for trace in paris_venues.data),
            point_count,
        )

    def test_shared_filters_are_wired_to_all_analytics_tabs(self) -> None:
        app = build_app()
        components = {
            component["props"].get("label"): component["id"]
            for component in app.config["components"]
            if component["props"].get("label")
        }
        filter_ids = {
            components["Country (NOC)"],
            components["Sport"],
            components["Medal Type"],
        }
        tab_output_ids = [
            components["Medal distribution"],
            components["Medals by country"],
            components["Age distribution"],
            components["Event schedule"],
        ]
        dependencies = app.config["dependencies"]

        for output_id in tab_output_ids:
            self.assertTrue(
                any(
                    filter_ids.issubset(set(dependency["inputs"]))
                    and output_id in dependency["outputs"]
                    for dependency in dependencies
                ),
                f"Global filters are not connected to output {output_id}",
            )


if __name__ == "__main__":
    unittest.main()
