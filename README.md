# Assessment Studio

A local Streamlit app that turns teaching materials into multiple-choice assessments. Teachers can review generated questions, export a quiz and answer key, and compare concept scores before and after instruction. The first pilot covers the NCERT Class X Electricity chapter. The app also accepts other text-based PDFs and UTF-8 text or Markdown.

## Pilot results

A fresh browser run read all 24 pages of the NCERT chapter and generated four questions that passed the built-in checks. A prior end-to-end run verified teacher approval, exports, and scoring. The regression suite covers question structure, scoring, benchmark isolation, 216 Electricity template combinations, and answer keys for the exam-tuned questions.

The Electricity pilot uses source-matched templates with computed answer keys. General-text generation uses Ollama. Both items from a separate evaporation lesson were rejected by the verification workflow. Difficulty alignment against Khan Academy remains pending.

## Pilot acceptance

- A teacher can extract and inspect learning objectives, select what to assess, and generate single-answer and multiple-answer items from the same source.
- Each approved item has a chapter reference, a checked answer key, and an explanation. Generation failures remain visible in the validation report.
- The teacher can obtain separate quiz and answer-key files and score a sample response by concept.
- Benchmark acceptance requires a blind teacher review of baseline and revised items using held-out anchors. Report alignment, answer errors, and coverage, then repeat on a different educational text.

## Run locally

Use Python 3.10 or later. Clone the repository and install the dependencies.

```sh
git clone https://github.com/Rexnite/assessment-studio.git
cd assessment-studio
python -m pip install -r requirements.txt
python -m streamlit run app.py --server.address 127.0.0.1
```

Open [Assessment Studio](http://127.0.0.1:8501) and upload your own copy of the NCERT chapter or another teaching document. The NCERT templates work without an inference call. For model-generated questions and baseline comparisons, run Ollama locally and install a supported model with `ollama pull qwen2.5:3b` or `ollama pull qwen2.5:7b`.

Upload the chapter, extract its concept map, pick concepts, levels, formats, and item counts, then generate questions. Review and approve individual items before previewing or exporting the student quiz and teacher key. Both exports carry a quiz ID. Multiple-answer scoring requires the exact set of answers. Page references use PDF file page numbers. Text references use paragraph numbers.

## Workflow

The NCERT Electricity pilot maps nine source-matched topics and uses coded item recipes for supported questions. Recipes construct new scenarios, compute numeric answers with integer or rational arithmetic, and assign a provisional target level. General texts go through batched objective extraction. Retrieval prioritizes the cited phrase and section before ranking by lexical overlap. The model writer uses the retrieved passages. Structural checks reject malformed stems, placeholder options, missing figures, invalid keys and references outside the retrieved source. A separate solver sees the options without the proposed key, and a separate explanation review follows. Difficulty disagreements are recorded independently of correctness.

| File | Responsibility |
| --- | --- |
| `app.py` | Upload, planning, teacher review, exports, scoring, and run recovery |
| `assessment.py` | Text extraction, retrieval, local model calls, and question validation |
| `electricity.py` | Source-matched Electricity topics and computed question templates |
| `test_assessment.py` | Regression tests, run with `python -m unittest -v` |

Inference runs through Ollama on loopback. Failed drafts and reviews are retained for inspection. Teachers can repair and verify a draft or retry failed slots. The app checkpoints the item plan and completed results in `assessment-runs` in the launch directory. Set `ASSESSMENT_STUDIO_DATA` to change the location. Reopen the same document, model, and benchmark to restore a run. Teacher approvals and quiz response selections are session-local. The pilot operates on extractable text. Scans require OCR, and questions that depend on a diagram require a figure-aware workflow.

## Compare instruction scores

Score an approved quiz in the preview and enter a pseudonymous learner ID to download concept scores. Combine learner rows into one CSV per instructional phase. Upload the two files in **Compare pre- and post-instruction scores**. The app reports changes in mean percent correct among learners with matching concept labels and item counts, and reports how many pairs it excluded. Use comparable quizzes and interpret any changes alongside the teaching context. Matching counts alone do not establish equivalent difficulty or the cause of a score change.

## Benchmark and tuning protocol

### CBSE Class X Science past-paper comparison

The pilot used official CBSE Science papers and English marking schemes for subject 086, set 31/1/1. I used four 2024 question choices for calibration and four 2025 questions or subparts for evaluation. The [importable benchmark](examples/cbse-electricity-benchmark.json) records marks, reasoning labels, and original page references. The 2025 rows stayed out of generation. [CBSE question paper archive](https://www.cbse.gov.in/cbsenew/question-paper.html) · [CBSE marking scheme archive](https://www.cbse.gov.in/cbsenew/marking-scheme.html)

The 2024 paper prompted changes to the Electricity generator. Mixed circuits now require equivalent resistance, source current, and a voltage drop. The power questions cover the meaning of a watt and can work backward from energy and time to resistance. Resistivity questions now assess both the relationship and its SI unit.

For the comparison, I generated items from the published pre-tuning version (`0d08f2c`) and the tuned version using the same NCERT chapter, topics, target levels, and variants. I assessed the single-answer items against the marking-scheme reasoning and checked generation and structure in both answer formats. The scores below are a project-side review of four selected anchors. A match means the item and worked solution exercise the listed reasoning. The generated items use MCQ choices with explanations, while the source questions award written working.

| 2025 reference | Reasoning checked | Before | After |
| --- | --- | --- | --- |
| Q25(a) | Infer the resistance of each piece of a uniform wire before combining the pieces in parallel | Gap | Gap |
| Q25(b) | Interpret 1 W as 1 J per second | Gap | Match |
| Q32 | Combine parallel and series resistance, calculate source current, and find the voltage across a parallel group | Partial | Match on reasoning. The generated circuit has one parallel group. |
| Q33(a) | Rearrange the resistivity relationship and infer the SI unit | Partial | Match |

**Result.** Full matches on the selected reasoning increased from **0/4 to 3/4**. The wire-cutting gap remains visible. The comparison is small, uses one set from each year, and still needs independent teacher ratings and more held-out papers. It measures template tuning. Model weights were unchanged. [Before-and-after generated samples](examples/cbse-comparison.md)

### Wire-cutting follow-up and additional papers

The NCERT mapper now finds a ninth topic, **Cutting and reconnecting a wire**. The new template applies resistance proportional to length for a uniform wire, then divides the resistance of one piece by the number of equal pieces in parallel. It generates both answer formats and cites the matching NCERT exercise on PDF page 23.

I revisited 2025 set 31/1/1 Q25(a) as a regression case after using it to guide the fix. Both formats now cover the two required steps. In one original generated example, a 24 Ω wire becomes three 8 Ω pieces with an equivalent parallel resistance of 8/3 Ω. The original 3/4 result above records the earlier round. With the wire-cutting fix, all four original reasoning anchors are now covered on recheck.

I also sampled four additional subparts across three official sets. These comparisons were project-side reviews of generated answers and required reasoning. [CBSE question papers](https://www.cbse.gov.in/cbsenew/question-paper.html) · [CBSE marking schemes](https://www.cbse.gov.in/cbsenew/marking-scheme.html)

| Additional reference | Result |
| --- | --- |
| 2025 set 31/3/1 Q13 | Gap. The generator can apply given changes in wire dimensions. This item requires students to infer the area change from constant volume during stretching. |
| 2026 set 31/4/2 Q39(A)(ii) | Partial. The generator uses equivalent resistance and source current in a mixed circuit. The paper adds nested groups. |
| 2026 set 31/4/2 Q39(B)(i) | Match on the meaning of one watt and the power, voltage, and current relationship. |
| 2026 set 31/4/3 Q39(B)(ii) | Partial. The generator calculates resistance after changing length and area. The paper also asks students to explain why resistivity stays constant. |

All seven automated tests passed, including 216 template combinations. An NCERT integration check generated and scored ten comparison items across both formats. The reasoning ratings still need independent teacher review. [Generated comparison items and answer keys](examples/cbse-wire-cutting-review.md)

### Benchmark import and broader evaluation

The [Khan Academy reference page](https://www.khanacademy.org/science/in-in-class10th-physics/in-in-electricity/in-in-prepare-for-cbse-exam-electricity-class-10/a/electricity-board-exam-problems) did not expose readable question text during setup. The built-in reasoning rubric is provisional. Create an independently labeled reference set once questions are available, using metadata like this illustrative row:

```json
[{"id":"example-1","split":"calibration","concept":"Equivalent resistance","difficulty":"Multi-step","reasoning":"Reduce a resistor grouping, then use the result to compute current.","source":"Reference URL or item locator"}]
```

Use `Foundational`, `Application`, or `Multi-step` ratings. Mark reference rows `calibration` or `holdout` before running the comparison. Calibration reasoning descriptions enter the revised writer prompt by target level. The held-out reference metadata stays out of all generation and review prompts.

Enable baseline comparison to run both versions on the same plan. Both model paths have a two-attempt budget. The revised workflow adds a difficulty rubric and optional calibration descriptions, and can use deterministic recipes for source-matched topics. The report counts recipe items separately from model-rated items. Comparing recipe-supported slots measures the end-to-end change and does not isolate a prompt effect. To isolate a prompt effect, compare model-backed slots using the same model and attempt budget.

For final evaluation, give a physics teacher the shuffled review export alongside held-out reference anchors. The export includes a surviving question or the last recoverable draft per slot and hides the generation mode and rating. The full validation report tracks every planned slot, including failures without a recoverable draft. Record independent ratings, answer-key and ambiguity errors, and coverage by concept. Repeat on another topic to test how broadly the workflow applies.
