from __future__ import annotations

import json
import unittest

from app.main import ParseRequest, parse_recipe


def _page(recipe: dict, body: str = "") -> str:
    recipe = {"@context": "https://schema.org", "@type": "Recipe", **recipe}

    return (
        '<html><head><script type="application/ld+json">'
        f"{json.dumps(recipe)}"
        f"</script></head><body><h1>Kartoffelsalat</h1>{body}</body></html>"
    )


def _parse(recipe: dict) -> dict:
    response = parse_recipe(
        ParseRequest(url="https://www.lecker.de/kartoffelsalat-12345.html", html=_page(recipe))
    )

    assert response.ok, response
    return response.recipe


URL = "https://example.test/recipes/herbed-beans"
RECIPE = {"name": "Herbed beans", "recipeIngredient": ["200 g beans", "1 tsp parsley"]}
NUMBERED_METHOD_PANEL = """
  <div display="none">
    <div>
      <div><p>Step 1</p><div><p>Drain the <em>beans</em>.</p><p>Keep a little liquid.</p></div></div>
      <div><p>Step 2</p><div><p>Stir in the parsley.</p></div></div>
    </div>
  </div>"""
NUMBERED_PANELS = f"""
<div>
  <div><p>Ingredients</p><p>Method</p></div>
  <div><p>200 g beans</p><p>1 tsp parsley</p></div>{NUMBERED_METHOD_PANEL}
</div>
"""
LINKED_PANELS = """
<section>
  <div role="tablist">
    <button role="tab" aria-controls="ingredients" aria-selected="true">Ingredients</button>
    <button role="tab" aria-controls="directions" aria-selected="false">Directions</button>
  </div>
  <div id="ingredients" role="tabpanel"><ol><li>200 g beans</li></ol></div>
  <div id="directions" role="tabpanel" hidden>
    <ol><li>Drain the beans.</li><li>Stir in the parsley.</li></ol>
  </div>
</section>
"""


class ParserInstructionsTests(unittest.TestCase):
    def test_reads_schema_steps_a_site_scraper_missed(self) -> None:
        # The Lecker scraper reads steps from markup this page does not have.
        recipe = _parse(
            {
                "name": "Kartoffelsalat",
                "recipeIngredient": ["1 kg Kartoffeln", "1 Zwiebel"],
                "recipeInstructions": [
                    {"@type": "HowToStep", "text": "Kartoffeln kochen."},
                    {"@type": "HowToStep", "text": "Zwiebel würfeln."},
                ],
            }
        )

        self.assertEqual(recipe["instructions_list"], ["Kartoffeln kochen.", "Zwiebel würfeln."])

    def test_a_recipe_without_steps_still_parses(self) -> None:
        recipe = _parse({"name": "Kartoffelsalat", "recipeIngredient": ["1 kg Kartoffeln"]})

        self.assertEqual(recipe["title"], "Kartoffelsalat")
        self.assertFalse(recipe.get("instructions_list"))


    def test_hands_over_steps_in_sections_as_they_are(self) -> None:
        # recipe-scrapers would make "Für den Salat" a step of its own.
        steps = [
            {
                "@type": "HowToSection",
                "name": "Für den Salat",
                "itemListElement": [{"@type": "HowToStep", "text": "Kartoffeln kochen."}],
            },
            {
                "@type": "HowToSection",
                "name": "Für das Dressing",
                "itemListElement": [{"@type": "HowToStep", "text": "Zwiebel würfeln."}],
            },
        ]
        recipe = _parse(
            {
                "name": "Kartoffelsalat",
                "recipeIngredient": ["1 kg Kartoffeln"],
                "recipeInstructions": steps,
            }
        )

        self.assertEqual(recipe["recipeInstructions"], steps)

    def test_steps_without_sections_stay_the_scrapers(self) -> None:
        recipe = _parse(
            {
                "name": "Kartoffelsalat",
                "recipeIngredient": ["1 kg Kartoffeln"],
                "recipeInstructions": [{"@type": "HowToStep", "text": "Kartoffeln kochen."}],
            }
        )

        self.assertIsNone(recipe.get("recipeInstructions"))

    def test_reads_numbered_steps_from_the_hidden_method_panel(self) -> None:
        response = parse_recipe(ParseRequest(url=URL, html=_page(RECIPE, NUMBERED_PANELS)))

        assert response.ok, response
        self.assertTrue(response.preserveRepeatedSteps)
        self.assertEqual(str(response.canonicalUrl), URL)
        self.assertEqual(response.recipe["ingredients"], RECIPE["recipeIngredient"])
        self.assertEqual(
            response.recipe["instructions_list"],
            ["Drain the beans. Keep a little liquid.", "Stir in the parsley."],
        )

    def test_hidden_method_can_precede_ingredients_and_repeat_ingredient_lines(self) -> None:
        method = NUMBERED_METHOD_PANEL.replace(
            "Drain the <em>beans</em>.", "Drain the 200 g beans before mixing."
        ).replace("Stir in the parsley.", "Stir in 1 tsp parsley and serve.")
        body = f"""
        <div>
          <div><p>Ingredients</p><p>Method</p></div>
          <div></div>{method}
          <div display="block"><p>200 g beans</p><p>1 tsp parsley</p></div>
        </div>
        """
        response = parse_recipe(ParseRequest(url=URL, html=_page(RECIPE, body)))

        assert response.ok, response
        self.assertEqual(str(response.canonicalUrl), URL)
        self.assertEqual(response.recipe["ingredients"], RECIPE["recipeIngredient"])
        self.assertEqual(
            response.recipe["instructions_list"],
            [
                "Drain the 200 g beans before mixing. Keep a little liquid.",
                "Stir in 1 tsp parsley and serve.",
            ],
        )

    def test_uses_the_ordered_list_linked_to_the_directions_tab(self) -> None:
        response = parse_recipe(ParseRequest(url=URL, html=_page(RECIPE, LINKED_PANELS)))

        assert response.ok, response
        self.assertEqual(
            response.recipe["instructions_list"], ["Drain the beans.", "Stir in the parsley."]
        )

    def test_linked_steps_keep_block_boundaries_and_allow_tips(self) -> None:
        body = LINKED_PANELS.replace(
            "<li>Drain the beans.</li>",
            "<li><h3>Drain the beans.</h3>Keep a little liquid.</li>",
        ).replace(
            "<li>Stir in the parsley.</li></ol>",
            "<li>Stir in the parsley.</li></ol><p><strong>Tip:</strong> serve warm.</p>",
        )
        response = parse_recipe(ParseRequest(url=URL, html=_page(RECIPE, body)))

        assert response.ok, response
        self.assertEqual(
            response.recipe["instructions_list"],
            ["Drain the beans. Keep a little liquid.", "Stir in the parsley."],
        )

    def test_keeps_nested_list_content_with_its_parent_step(self) -> None:
        body = LINKED_PANELS.replace(
            "<ol><li>Drain the beans.</li><li>Stir in the parsley.</li></ol>",
            "<ol><li>Drain the beans.<ol><li>Keep a little liquid.</li></ol></li>"
            "<li>Stir in the parsley.</li></ol>",
        )
        response = parse_recipe(ParseRequest(url=URL, html=_page(RECIPE, body)))

        assert response.ok, response
        self.assertEqual(
            response.recipe["instructions_list"],
            ["Drain the beans. Keep a little liquid.", "Stir in the parsley."],
        )

    def test_removes_separate_inline_step_labels_without_changing_the_text(self) -> None:
        for second_label in ("", "<span>Step 2</span>"):
            with self.subTest(second_label=bool(second_label)):
                body = LINKED_PANELS.replace(
                    "<ol><li>Drain the beans.</li><li>Stir in the parsley.</li></ol>",
                    "<ol><li><span>Step 1</span><span>Drain the beans.</span></li>"
                    f"<li>{second_label}<span>Stir in the parsley.</span></li></ol>",
                )
                response = parse_recipe(ParseRequest(url=URL, html=_page(RECIPE, body)))

                assert response.ok, response
                self.assertEqual(
                    response.recipe["instructions_list"],
                    ["Drain the beans.", "Stir in the parsley."],
                )

    def test_prefers_numbered_steps_to_an_equipment_list_in_directions(self) -> None:
        body = LINKED_PANELS.replace(
            "<ol><li>Drain the beans.</li><li>Stir in the parsley.</li></ol>",
            "<ol><li>Strainer</li><li>Serving bowl</li></ol>"
            "<div><p>Step 1</p><p>Drain the beans.</p></div>"
            "<div><p>Step 2</p><p>Stir in the parsley.</p></div>",
        )
        response = parse_recipe(ParseRequest(url=URL, html=_page(RECIPE, body)))

        assert response.ok, response
        self.assertEqual(
            response.recipe["instructions_list"], ["Drain the beans.", "Stir in the parsley."]
        )

    def test_does_not_extend_a_numbered_label_across_other_list_items(self) -> None:
        body = LINKED_PANELS.replace(
            "<ol><li>Drain the beans.</li><li>Stir in the parsley.</li></ol>",
            "<ol><li><span>Step 1</span></li><li>Drain the beans.</li><li>Stir in the parsley.</li></ol>",
        )
        response = parse_recipe(ParseRequest(url=URL, html=_page(RECIPE, body)))

        assert response.ok, response
        self.assertFalse(response.recipe.get("instructions_list"))

    def test_does_not_use_a_list_identified_as_equipment(self) -> None:
        body = LINKED_PANELS.replace(
            "<ol><li>Drain the beans.</li><li>Stir in the parsley.</li></ol>",
            "<h3>Equipment</h3><ol><li>Strainer</li><li>Serving bowl</li></ol>",
        )
        response = parse_recipe(ParseRequest(url=URL, html=_page(RECIPE, body)))

        assert response.ok, response
        self.assertFalse(response.recipe.get("instructions_list"))

    def test_rejects_missing_or_shared_tab_targets(self) -> None:
        for target in ("missing", "directions"):
            with self.subTest(target=target):
                body = LINKED_PANELS.replace('aria-controls="ingredients"', f'aria-controls="{target}"')
                response = parse_recipe(ParseRequest(url=URL, html=_page(RECIPE, body)))

                assert response.ok, response
                self.assertFalse(response.recipe.get("instructions_list"))

    def test_keeps_existing_schema_steps_even_when_a_method_panel_matches(self) -> None:
        recipe = {**RECIPE, "recipeInstructions": ["Bake the beans."]}
        response = parse_recipe(ParseRequest(url=URL, html=_page(recipe, NUMBERED_PANELS)))

        assert response.ok, response
        self.assertFalse(response.preserveRepeatedSteps)
        self.assertEqual(response.recipe["instructions_list"], ["Bake the beans."])

    def test_preserves_a_site_scraper_step_that_matches_a_schema_heading(self) -> None:
        section = {"@type": "HowToSection", "name": "Serve warm.", "itemListElement": []}
        recipe = {**RECIPE, "recipeInstructions": [section]}
        site_step = '<div class="bx-instruction-group__instruction-step"></div><div><p>Serve warm.</p></div>'
        response = parse_recipe(
            ParseRequest(
                url="https://www.lecker.de/herbed-beans-12345.html",
                html=_page(recipe, site_step + NUMBERED_PANELS),
            )
        )

        assert response.ok, response
        self.assertFalse(response.preserveRepeatedSteps)
        self.assertEqual(response.recipe["instructions_list"], ["Serve warm."])

    def test_preserves_site_instructions_when_the_scraper_found_empty_schema(self) -> None:
        section = {"@type": ["HowToSection"], "name": "Serve warm.", "itemListElement": []}
        recipe = {**RECIPE, "recipeInstructions": [section]}
        response = parse_recipe(
            ParseRequest(
                url="https://www.thepioneerwoman.com/food-cooking/recipes/herbed-beans/",
                html=_page(recipe, '<div class="directions">Serve warm.</div>' + NUMBERED_PANELS),
            )
        )

        assert response.ok, response
        self.assertFalse(response.preserveRepeatedSteps)
        self.assertEqual(response.recipe["instructions_list"], ["Serve warm."])

    def test_preserves_site_instructions_when_the_scraper_uses_schema_as_a_lookup(self) -> None:
        for second_type, entries in (
            (["HowToSection"], ["Serve warm.", "Cover and chill."]),
            ("HowToSection", ["Serve warm.", "Cover and chill.", "Serve warm."]),
        ):
            with self.subTest(entries=entries):
                recipe = {
                    **RECIPE,
                    "recipeInstructions": [
                        {"@type": "HowToSection", "name": entries[0], "itemListElement": []},
                        {"@type": second_type, "name": entries[1], "itemListElement": []},
                    ],
                }
                payload = [{"instructions": {str(i): step for i, step in enumerate(entries)}}]
                flight = json.dumps([1, "a:" + json.dumps(payload)])
                script = f"<script>self.__next_f.push({flight})</script>"
                response = parse_recipe(
                    ParseRequest(
                        url="https://dagelijksekost.vrt.be/gerechten/herbed-beans",
                        html=_page(recipe, script + NUMBERED_PANELS),
                    )
                )

                assert response.ok, response
                self.assertFalse(response.preserveRepeatedSteps)
                self.assertEqual(response.recipe["instructions_list"], entries)

    def test_recovers_steps_when_a_supported_scraper_reads_schema_instructions(self) -> None:
        section = {"@type": "HowToSection", "name": "For the beans", "itemListElement": []}
        recipe = {**RECIPE, "recipeInstructions": [section]}
        for url in (
            "https://www.allrecipes.com/recipe/herbed-beans/",
            "https://app.samsungfood.com/recipes/herbed-beans",
            "https://allnutritious.com/herbed-beans/",
        ):
            with self.subTest(url=url):
                response = parse_recipe(
                    ParseRequest(url=url, html=_page(recipe, NUMBERED_PANELS))
                )

                assert response.ok, response
                self.assertEqual(response.parser.mode, "supported")
                self.assertTrue(response.preserveRepeatedSteps)
                self.assertEqual(
                    response.recipe["instructions_list"],
                    ["Drain the beans. Keep a little liquid.", "Stir in the parsley."],
                )

    def test_recovers_panel_steps_when_schema_has_only_empty_sections(self) -> None:
        for section in (
            {"@type": "HowToSection"},
            {"@type": "HowToSection", "name": "For the beans"},
            {"@type": "HowToSection", "name": "For&nbsp; <em>the beans</em>"},
            {"@type": ["HowToSection"], "name": "For the beans"},
            {
                "@type": "HowToSection",
                "name": "For the beans",
                "itemListElement": {"@type": "HowToStep", "text": " "},
            },
            {
                "@type": "HowToSection",
                "itemListElement": [
                    {"@type": "HowToStep", "text": " "},
                    {"@type": ["HowToStep"], "text": "&nbsp;"},
                    {"@type": "HowToStep", "text": "<p></p>"},
                ],
            },
        ):
            with self.subTest(section=section):
                recipe = {
                    **RECIPE,
                    "recipeInstructions": [{"itemListElement": [], **section}],
                }
                response = parse_recipe(ParseRequest(url=URL, html=_page(recipe, NUMBERED_PANELS)))

                assert response.ok, response
                self.assertIsNone(response.recipe.get("recipeInstructions"))
                self.assertEqual(
                    response.recipe["instructions_list"],
                    ["Drain the beans. Keep a little liquid.", "Stir in the parsley."],
                )

    def test_leaves_steps_empty_when_the_numbered_panel_has_no_recipe_tabs(self) -> None:
        body = NUMBERED_PANELS.replace("<p>Ingredients</p><p>Method</p>", "<p>Guide</p><p>Help</p>")
        response = parse_recipe(ParseRequest(url=URL, html=_page(RECIPE, body)))

        assert response.ok, response
        self.assertFalse(response.recipe.get("instructions_list"))

    def test_leaves_steps_empty_when_two_panels_match_but_disagree(self) -> None:
        body = NUMBERED_PANELS + NUMBERED_PANELS.replace("parsley.</p>", "chives.</p>")
        response = parse_recipe(ParseRequest(url=URL, html=_page(RECIPE, body)))

        assert response.ok, response
        self.assertFalse(response.recipe.get("instructions_list"))

    def test_does_not_merge_numbered_rows_nested_inside_each_other(self) -> None:
        body = NUMBERED_PANELS.replace(
            "<p>Keep a little liquid.</p></div></div>\n"
            "      <div><p>Step 2</p><div><p>Stir in the parsley.</p></div></div>",
            "<p>Keep a little liquid.</p>"
            "<div><p>Step 2</p><p>Stir in the parsley.</p></div></div></div>",
        )
        response = parse_recipe(ParseRequest(url=URL, html=_page(RECIPE, body)))

        assert response.ok, response
        self.assertFalse(response.recipe.get("instructions_list"))

    def test_does_not_import_a_numbered_guide_from_the_ingredients_panel(self) -> None:
        body = """
        <div>
          <div><p>Ingredients</p><p>Method</p></div>
          <div>
            <p>200 g beans</p><p>1 tsp parsley</p>
            <div><p>Step 1</p><p>Buy beans in bulk.</p></div>
            <div><p>Step 2</p><p>Store your beans in a jar.</p></div>
          </div>
          <div hidden><p>Method is loading.</p></div>
        </div>
        """
        for recap in ("", "<p>200 g beans</p><p>1 tsp parsley</p>"):
            with self.subTest(recap=bool(recap)):
                panels = body.replace("Method is loading.</p>", f"Method is loading.</p>{recap}")
                response = parse_recipe(ParseRequest(url=URL, html=_page(RECIPE, panels)))

                assert response.ok, response
                self.assertFalse(response.recipe.get("instructions_list"))

    def test_does_not_skip_an_empty_method_panel_to_use_a_later_sibling(self) -> None:
        body = NUMBERED_PANELS.replace(
            '<div display="none">', '<div hidden></div><div display="none">'
        )
        response = parse_recipe(ParseRequest(url=URL, html=_page(RECIPE, body)))

        assert response.ok, response
        self.assertFalse(response.recipe.get("instructions_list"))

    def test_does_not_treat_a_visible_guide_after_hidden_ingredients_as_method(self) -> None:
        body = NUMBERED_PANELS.replace(
            "<div><p>200 g beans</p><p>1 tsp parsley</p></div>",
            "<div></div><div hidden><p>200 g beans</p><p>1 tsp parsley</p></div>",
        ).replace('<div display="none">', "<div>")
        response = parse_recipe(ParseRequest(url=URL, html=_page(RECIPE, body)))

        assert response.ok, response
        self.assertFalse(response.recipe.get("instructions_list"))

    def test_does_not_treat_a_later_hidden_guide_as_method_after_an_empty_sibling(self) -> None:
        for prefix in (
            "<div></div><div>",
            '<div role="tabpanel"></div><div style="display:block">',
        ):
            with self.subTest(prefix=prefix):
                body = NUMBERED_PANELS.replace(
                    "<div><p>200 g beans</p><p>1 tsp parsley</p></div>",
                    f"{prefix}<p>200 g beans</p><p>1 tsp parsley</p></div>",
                )
                response = parse_recipe(ParseRequest(url=URL, html=_page(RECIPE, body)))

                assert response.ok, response
                self.assertFalse(response.recipe.get("instructions_list"))


if __name__ == "__main__":
    unittest.main()
