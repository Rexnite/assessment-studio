"""Teacher-facing pilot for the assessment workflow."""
import csv
import hashlib
import io
import json
import random
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import perf_counter
from urllib.error import URLError

import streamlit as st

from assessment import (Concept, Question, RUBRIC, Library, generate, load_benchmark,
                        load_document, local_model, map_concepts, score, structure_issues)


def run_directory():
    return Path(os.getenv("ASSESSMENT_STUDIO_DATA", Path.cwd() / "assessment-runs"))


def checkpoint(rows, run_id, fingerprint):
    directory = run_directory()
    directory.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=directory, delete=False) as file:
        json.dump({"fingerprint": fingerprint, "items": rows}, file, ensure_ascii=False, indent=2)
    Path(file.name).replace(directory / f"{fingerprint}-{run_id}.json")


def read_cohort(data):
    records = {}
    reader = csv.DictReader(io.StringIO(data.decode("utf-8-sig")))
    if not {"Learner", "Concept", "Correct", "Items"} <= set(reader.fieldnames or []):
        raise ValueError("Use CSV columns Learner, Concept, Correct, and Items.")
    for row in reader:
        key = (row["Learner"].strip(), row["Concept"].strip())
        correct, items = int(row["Correct"]), int(row["Items"])
        if not all(key) or key in records or items < 1 or not 0 <= correct <= items:
            raise ValueError("Each learner and concept pair needs one valid score.")
        records[key] = (correct, items)
    return records


def compare_cohorts(before, after):
    result = []
    for concept in sorted({name for _, name in before.keys() & after.keys()}):
        pairs = [(before[key], after[key]) for key in before.keys() & after.keys()
                 if key[1] == concept and before[key][1] == after[key][1]]
        if not pairs:
            continue
        pre = 100 * sum(left[0] / left[1] for left, _ in pairs) / len(pairs)
        post = 100 * sum(right[0] / right[1] for _, right in pairs) / len(pairs)
        result.append({"Concept": concept, "Matched learners": len(pairs), "Pre (%)": round(pre, 1),
                       "Post (%)": round(post, 1), "Change (percentage points)": round(post - pre, 1)})
    return result

st.set_page_config(page_title="Assessment Studio", page_icon="📝")
st.title("Assessment Studio")
st.caption("Create a source-grounded assessment and review each question before sharing.")

with st.expander("Compare pre- and post-instruction scores"):
    st.caption("Upload CSV files with Learner, Concept, Correct, and Items. Use pseudonymous learner IDs "
               "and comparable quizzes. Rows are matched by learner, concept, and item count.")
    pre_scores = st.file_uploader("Pre-instruction scores", type=["csv"])
    post_scores = st.file_uploader("Post-instruction scores", type=["csv"])
    if pre_scores and post_scores:
        try:
            before, after = read_cohort(pre_scores.getvalue()), read_cohort(post_scores.getvalue())
            results = compare_cohorts(before, after)
            if results:
                st.table(results)
            else:
                st.warning("No learner and concept pairs have matching item counts.")
            excluded = sum(key not in after or score[1] != after[key][1] for key, score in before.items())
            excluded += sum(key not in before for key in after)
            st.caption(f"{excluded} unmatched learner–concept pairs excluded.")
        except (ValueError, AttributeError, TypeError) as error:
            st.error(f"Could not read score files. {error}")

source = st.file_uploader("Chapter or lesson", type=["pdf", "txt", "md"])
model = st.sidebar.selectbox("Local Ollama model", ["qwen2.5:3b", "qwen2.5:7b"])
benchmark = st.sidebar.file_uploader("Labeled benchmark (optional JSON)", type=["json"])
if source is None:
    st.stop()

data = source.getvalue()
try:
    passages, empty = load_document(source.name, data)
    benchmark_data = benchmark.getvalue() if benchmark else b"[]"
    references = load_benchmark(benchmark_data)
except (ValueError, RuntimeError, TypeError) as error:
    st.error(str(error))
    st.stop()

st.caption(f"{len({p.page for p in passages})} readable pages or sections")
if empty:
    st.warning(f"No text was extracted from sections {empty}.")
st.sidebar.caption(f"{sum(r.split == 'calibration' for r in references)} calibration references · "
                   f"{sum(r.split == 'holdout' for r in references)} held-out references")
ask = local_model(model)
document_id = hashlib.sha256(data + model.encode()).hexdigest()
fingerprint = hashlib.sha256(document_id.encode() + benchmark_data).hexdigest()[:24]

if st.button("Extract concept map"):
    try:
        with st.spinner("Reading chapter sections and consolidating objectives…"):
            st.session_state.maps = {document_id: map_concepts(passages, ask)}
    except (URLError, ValueError, TimeoutError) as error:
        st.error(f"Concept extraction failed. Check Ollama and try again. {error}")

concepts = st.session_state.get("maps", {}).get(document_id)
if not concepts:
    st.stop()

with st.expander("Add a missing concept"):
    with st.form(f"concept-{document_id}"):
        name = st.text_input("Concept")
        objective = st.text_input("Learning objective")
        pages = st.multiselect("Source sections", sorted({p.page for p in passages}))
        if st.form_submit_button("Add concept"):
            if not (name.strip() and objective.strip() and pages):
                st.error("Enter a concept, an objective, and at least one section.")
            else:
                concepts.append(Concept(name=name.strip(), objective=objective.strip(), pages=pages))

labels = [f"{i + 1}. {concept.name}" for i, concept in enumerate(concepts)]
st.subheader("Assessment plan")
with st.expander("Review learning objectives"):
    for title, concept in zip(labels, concepts):
        st.markdown(f"**{title}**")
        st.write(f"{concept.objective} · Sections {', '.join(map(str, concept.pages))}")
        if concept.evidence:
            st.caption(concept.evidence)

with st.form(f"plan-{document_id}"):
    selected = st.multiselect("Concepts", labels, default=labels[:2])
    difficulties = st.multiselect("Target difficulty levels", list(RUBRIC), default=["Foundational"])
    quantity = st.number_input("Items per concept, level, and format", 1, 4)
    format_choice = st.selectbox("Question format", ["Both formats", "Single answer", "Multiple answers"])
    compare = st.checkbox("Also generate a baseline for comparison")
    submitted = st.form_submit_button("Generate questions")

if submitted and not (selected and difficulties):
    st.error("Select at least one concept and difficulty.")

expected_context = (document_id, benchmark_data)
existing = st.session_state.get("result")
saved_runs = sorted(run_directory().glob(f"{fingerprint}-*.json"), key=lambda path: path.stat().st_mtime,
                    reverse=True)
if saved_runs:
    with st.expander("Restore a saved run"):
        saved = st.selectbox("Saved run", saved_runs, format_func=lambda path: path.stem.split("-", 1)[1])
        if st.button("Restore run"):
            try:
                saved_data = json.loads(saved.read_text(encoding="utf-8"))
                if saved_data["fingerprint"] != fingerprint:
                    raise ValueError("The run belongs to a different source, benchmark, or model.")
                existing = (*expected_context, [], saved_data["items"])
                st.session_state.result = existing
                st.session_state.run_id = saved.stem.split("-", 1)[1]
            except (ValueError, KeyError, OSError) as error:
                st.error(f"Could not restore the run. {error}")
retry = bool(existing and existing[:2] == expected_context and any(
    not row["question"] for row in existing[3]
) and st.button("Retry failed slots"))

if (submitted and selected and difficulties) or retry:
    library = Library(passages)
    formats = {"Both formats": (False, True), "Single answer": (False,), "Multiple answers": (True,)}
    if retry:
        report = existing[3].copy()
        tasks = [(index, row) for index, row in enumerate(report) if not row["question"]]
        run_id = st.session_state.run_id
    else:
        tasks = []
        run_id = f"{random.getrandbits(96):024x}"
        for title in selected:
            for difficulty in difficulties:
                for multiple in formats[format_choice]:
                    for variant in range(int(quantity)):
                        for tuned in ([False, True] if compare else [True]):
                            tasks.append((len(tasks), {
                                "concept": concepts[labels.index(title)].name,
                                "objective": concepts[labels.index(title)].model_dump(),
                                "item_id": f"item-{random.getrandbits(64):016x}",
                                "format": "multiple" if multiple else "single",
                                "mode": "revised" if tuned else "baseline",
                                "target": difficulty,
                                "variant": variant + (int(quantity) if multiple else 0),
                            }))
        report = [{**plan, "status": "pending", "rating": None, "method": "pending",
                   "seconds": 0, "feedback": [], "attempts": [], "question": None, "review": None}
                  for _, plan in tasks]
    progress = st.progress(0)
    status = st.empty()
    for completed, (index, plan) in enumerate(tasks, 1):
        concept = Concept.model_validate(plan["objective"])
        trace = []
        started = perf_counter()
        def monitored_ask(schema, role, data):
            status.caption(f"{concept.name} · {schema.__name__} · item {completed} of {len(tasks)}")
            return ask(schema, role, data)

        try:
            question, review, feedback = generate(
                library, concept, plan["target"], plan["format"] == "multiple",
                monitored_ask, references, plan["mode"] == "revised",
                trace=trace, variant=plan["variant"],
            )
        except (URLError, ValueError, TimeoutError) as error:
            question, review, feedback = None, None, [str(error)]
        row = {**plan, "rating": review.difficulty if review else None,
               "status": "passed automated checks" if question else "needs review",
               "method": "recipe" if trace and trace[-1]["stage"] == "recipe" else "model",
               "seconds": round(perf_counter() - started, 2),
               "feedback": feedback, "attempts": plan.get("attempts", []) + trace,
               "question": question.model_dump() if question else None,
               "review": review.model_dump() if review else None}
        report[index] = row
        try:
            checkpoint(report, run_id, fingerprint)
        except OSError as error:
            st.warning(f"Could not save the local checkpoint. Download the validation report to keep a copy. {error}")
        st.session_state.result = (*expected_context, [], report)
        st.session_state.run_id = run_id
        progress.progress(completed / len(tasks), text=f"Checked {completed} of {len(tasks)} planned items")
    status.empty()

result = st.session_state.get("result")
if not result or result[:2] != (document_id, benchmark_data):
    st.stop()

_, _, _, report = result
st.subheader("Validation")
st.caption("Difficulty ratings use an automated provisional rubric. Teacher review is required before classroom use.")
summary = []
for mode in sorted({row["mode"] for row in report}):
    planned = [row for row in report if row["mode"] == mode]
    summary.append({
        "Mode": mode,
        "Planned": len(planned),
        "Passed checks": sum(row["status"] == "passed automated checks" for row in planned),
        "Teacher repaired": sum(row["status"] == "teacher-verified repair" for row in planned),
        "Recipe items": sum(row["method"] == "recipe" for row in planned),
        "Model rated on target": sum(row["method"] == "model" and row["rating"] == row["target"] for row in planned),
        "Seconds": round(sum(row["seconds"] for row in planned), 1),
    })
st.table(summary)
st.dataframe([{k: v for k, v in row.items() if k not in {"objective", "question", "review", "attempts"}} for row in report])
st.download_button("Download validation report", json.dumps(report, indent=2, ensure_ascii=False),
                   "validation.json", "application/json")
if len(summary) > 1:
    blinded = [
        {"item_id": row["item_id"], "concept": row["concept"], **draft}
        for row in report
        if (draft := row["question"] or next((attempt["draft"] for attempt in reversed(row["attempts"])
                                              if "draft" in attempt), None))
    ]
    blinded.sort(key=lambda row: row["item_id"])
    if blinded:
        st.download_button("Download questions for blind review",
                           json.dumps(blinded, indent=2, ensure_ascii=False),
                           "blind-review.json", "application/json")
for row in report:
    if row["question"] or row["mode"] == "baseline":
        continue
    candidate = next((attempt["draft"] for attempt in reversed(row["attempts"]) if "draft" in attempt), None)
    if candidate is None:
        continue
    with st.expander(f"Repair draft · {row['concept']} · {row['format']}"):
        with st.form(row["item_id"]):
            st.caption("Review against the source. Saving marks the item as teacher-verified.")
            stem = st.text_area("Question", candidate["stem"])
            options = [st.text_input(f"Choice {chr(65+i)}", value) for i, value in enumerate(candidate["options"])]
            correct = st.multiselect("Correct choices", list(range(4)),
                                     default=[i for i in sorted(set(candidate["correct"])) if 0 <= i < 4],
                                     format_func=lambda i: chr(65+i))
            explanation = st.text_area("Explanation", candidate["explanation"])
            pages = st.multiselect("Supporting sections", sorted({p.page for p in passages}),
                                   default=[p for p in sorted(set(candidate["pages"])) if p in {s.page for s in passages}])
            confirmed = st.checkbox("I verified the answers, explanation, and source references.")
            if st.form_submit_button("Save teacher-verified repair"):
                try:
                    if not confirmed:
                        raise ValueError("Confirm your review before saving.")
                    fixed = Question(stem=stem, options=options, correct=correct, explanation=explanation, pages=pages)
                    issues = structure_issues(fixed, {p.page for p in passages}, row["format"] == "multiple")
                    if issues:
                        raise ValueError(" ".join(issues))
                    row.update(question=fixed.model_dump(), status="teacher-verified repair")
                    checkpoint(report, st.session_state.run_id, fingerprint)
                    st.rerun()
                except (ValueError, OSError) as error:
                    st.error(str(error))

items = [(row["item_id"], row["concept"], Question.model_validate(row["question"])) for row in report
         if row["question"] and row["mode"] == "revised"]
if not items:
    st.warning("No revised items are ready for approval. Retry failed slots or repair a draft.")
    st.stop()

review_tab, quiz_tab = st.tabs(["Teacher review", "Quiz preview"])
approved = []
with review_tab:
    for number, (item_id, concept, question) in enumerate(items, 1):
        with st.expander(f"{number}. {question.stem}"):
            for index, option in enumerate(question.options):
                marker = " (correct)" if index in question.correct else ""
                st.write(f"{chr(65 + index)}. {option}{marker}")
            st.write(question.explanation)
            st.caption(f"{concept} · Sections {', '.join(map(str, question.pages))}")
            if st.checkbox("Approve item", key=f"approve-{item_id}"):
                approved.append((item_id, concept, question))

with quiz_tab:
    if not approved:
        st.info("Approve questions in Teacher review to preview the quiz.")
    else:
        with st.form(f"quiz-{st.session_state.run_id}"):
            selections = []
            for number, (item_id, _, question) in enumerate(approved, 1):
                st.markdown(f"**{number}. {question.stem}**")
                options = list(range(4))
                key = f"answer-{item_id}"
                display = dict(enumerate(question.options)).__getitem__
                if len(question.correct) > 1:
                    selected = st.multiselect("Select all that apply", options, format_func=display, key=key)
                else:
                    choice = st.radio("Select one", options, index=None, format_func=display, key=key)
                    selected = [] if choice is None else [choice]
                selections.append(selected)
            learner = st.text_input("Learner ID for score export (optional)")
            if st.form_submit_button("Score responses"):
                rows = [{"Concept": concept, "Correct": correct, "Items": count}
                        for concept, (correct, count) in score(
                            [(name, question) for _, name, question in approved], selections).items()]
                st.session_state.scored = (tuple(item_id for item_id, _, _ in approved), learner.strip(), rows)
        scored = st.session_state.get("scored")
        if scored and scored[0] == tuple(item_id for item_id, _, _ in approved):
            st.table(scored[2])
            if scored[1]:
                buffer = io.StringIO()
                writer = csv.DictWriter(buffer, fieldnames=["Learner", "Concept", "Correct", "Items"])
                writer.writeheader()
                writer.writerows({"Learner": scored[1], **row} for row in scored[2])
                st.download_button("Download concept scores", buffer.getvalue(), "concept-scores.csv", "text/csv")
        quiz_id = hashlib.sha256("|".join(item_id for item_id, _, _ in approved).encode()).hexdigest()[:12]
        student_lines = ["# Student quiz", "", f"Quiz ID {quiz_id}"]
        teacher_lines = ["# Teacher answer key", "", f"Quiz ID {quiz_id}"]
        for number, (_, concept, question) in enumerate(approved, 1):
            instruction = "Select all that apply." if len(question.correct) > 1 else "Select one."
            student_lines += ["", f"## {number}. {question.stem}", "", instruction, ""]
            student_lines += [f"- {chr(65 + index)}. {option}" for index, option in enumerate(question.options)]
            answers = ", ".join(chr(65 + i) for i in sorted(question.correct))
            pages = ", ".join(map(str, question.pages))
            teacher_lines += ["", f"## {number}. {concept}", "", f"**Answer** {answers}", "",
                              question.explanation, "", f"Source sections {pages}."]
        st.download_button("Download student quiz", "\n".join(student_lines), "quiz.md", "text/markdown")
        st.download_button("Download teacher key", "\n".join(teacher_lines), "answer-key.md", "text/markdown")
