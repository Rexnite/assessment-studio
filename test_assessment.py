"""Regression checks for the failures found in the NCERT pilot."""
import unittest

from assessment import (
    Concept, ExplanationReview, Library, Passage, Question, Reference, Review,
    generate, recover_option_lines, score, structure_issues,
)
from electricity import TOPICS


class AssessmentTests(unittest.TestCase):
    def test_recipe_keys_and_source_references(self):
        for identifier, topic in TOPICS.items():
            concept = Concept(name=topic.name, objective=topic.objective, pages=[1], recipe=identifier)
            library = Library([Passage(1, topic.anchor)])
            for level in ("Foundational", "Application", "Multi-step"):
                for multi in (False, True):
                    for variant in range(4):
                        with self.subTest(topic=identifier, level=level, multi=multi, variant=variant):
                            question, _, _ = generate(
                                library, concept, level, multi, self.unexpected_model, variant=variant
                            )
                            self.assertFalse(structure_issues(question, {1}, multi))
                            self.assertEqual(score([(concept.name, question)], [question.correct]), {concept.name: (1, 1)})
                            self.assertEqual(score([(concept.name, question)], [question.correct[:-1]]), {concept.name: (0, 1)})

    def test_parallel_reciprocal_and_mixed_circuit(self):
        concept = Concept(name="Parallel", objective="Calculate resistance", pages=[1], recipe="parallel")
        library = Library([Passage(1, TOPICS["parallel"].anchor)])
        question, _, _ = generate(library, concept, "Foundational", False, self.unexpected_model)
        self.assertEqual(question.options[question.correct[0]], "12/5 Ω")
        question, _, _ = generate(library, concept, "Multi-step", True, self.unexpected_model)
        self.assertEqual({question.options[i] for i in question.correct}, {
            "The voltage across the parallel pair is 12 V.", "The current drawn from the source is 2 A.",
        })

    def test_past_paper_reasoning_answer_keys(self):
        cases = [
            ("power", "Foundational", "It transfers 1 J of electrical energy each second."),
            ("power", "Multi-step", "96 Ω"),
            ("resistivity", "Application", "RA/L in Ω·m"),
        ]
        for identifier, level, expected in cases:
            with self.subTest(topic=identifier, level=level):
                topic = TOPICS[identifier]
                concept = Concept(name=topic.name, objective=topic.objective, pages=[1], recipe=identifier)
                library = Library([Passage(1, topic.anchor)])
                question, _, _ = generate(library, concept, level, False, self.unexpected_model)
                self.assertEqual([question.options[i] for i in question.correct], [expected])

    def test_cut_wire_resistance_for_both_formats(self):
        topic = TOPICS["wire"]
        library = Library([Passage(23, topic.anchor)])
        concept = Concept(name=topic.name, objective=topic.objective, pages=[23], recipe="wire")
        # Variant 1 cuts a 24-ohm wire into three 8-ohm pieces.
        for multiple, expected in (
            (False, {"8/3 Ω"}),
            (True, {"Each piece has a resistance of 8 Ω.",
                    "The parallel combination has a resistance of 8/3 Ω."}),
        ):
            question, _, _ = generate(library, concept, "Multi-step", multiple, self.unexpected_model, variant=1)
            self.assertEqual({question.options[i] for i in question.correct}, expected)
            self.assertEqual(question.pages, [23])

    def test_reported_malformed_draft_is_rejected(self):
        q = Question(stem="Use Fig. 11.3.\nA) Yes\nB) No", options=["A", "B", "C", "D"],
                     correct=[-1], explanation="Unsupported.", pages=[99])
        self.assertEqual(len(structure_issues(q, {1}, False)), 5)

    def test_unambiguous_embedded_options_are_recovered(self):
        q = Question(stem="Which phase is liquid?\nA) Steam\nB) Ice\nC) Water\nD) Air",
                     options=["A", "B", "C", "D"], correct=[2], explanation="Water is liquid.", pages=[1])
        fixed = recover_option_lines(q)
        self.assertEqual(fixed.stem, "Which phase is liquid?")
        self.assertEqual(fixed.options, ["Steam", "Ice", "Water", "Air"])
        self.assertFalse(structure_issues(fixed, {1}, False))

    def test_difficulty_disagreement_and_holdout_isolation(self):
        text = "Heat speeds up evaporation."
        library = Library([Passage(1, text)])
        concept = Concept(name="Evaporation", objective="Identify an effect of heating.", pages=[1])
        held_out = Reference(id="1", split="holdout", concept="Evaporation",
                             difficulty="Foundational", reasoning="HELD OUT", source="fixture")

        def ask(schema, role, data):
            self.assertNotIn("HELD OUT", str(data))
            if schema is Question:
                return Question(stem="Which action speeds up evaporation?", options=[
                    "Heating", "Cooling", "Freezing", "Adding ice",
                ], correct=[0], explanation=text, pages=[1])
            if schema is Review:
                self.assertNotIn("correct", data)
                return Review(correct=[0], grounded=True, unambiguous=True, difficulty="Application", reason=text)
            return ExplanationReview(correct=[0], grounded=True, reason=text)

        question, review, feedback = generate(library, concept, "Foundational", False, ask, [held_out])
        self.assertIsNotNone(question)
        self.assertEqual(review.difficulty, "Application")
        self.assertTrue(feedback[0].startswith("Difficulty mismatch."))

    @staticmethod
    def unexpected_model(*args):
        raise AssertionError("Recipe path called the model")


if __name__ == "__main__":
    unittest.main()
