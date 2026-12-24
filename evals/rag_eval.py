"""Does search find the right passage, and does the model refuse when it should?

Uses the real models. All text is invented.
Usage (from the project root): python -m evals.rag_eval
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.ai import embeddings  # noqa: E402
from app.documents import answering  # noqa: E402

PASSAGES = [
    "Employees receive 24 days of paid leave each calendar year.",
    "Unused leave of up to 6 days can be carried into the next year.",
    "The probation period for new joiners lasts three months.",
    "Laptops must be locked whenever they are left unattended.",
    "Travel expenses are repaid within 15 working days of submitting receipts.",
    "Staff may work from home two days per week with manager approval.",
    "The office canteen serves lunch between noon and two.",
    "Health insurance covers the employee, spouse and up to two children.",
    "The notice period after confirmation is sixty days.",
    "Passwords must be at least fourteen characters long.",
]
ANSWERABLE = [("How much holiday do I get?", 0), ("Can I move unused leave to next year?", 1),
              ("How long is probation?", 2), ("When will my travel costs be paid back?", 4),
              ("Is remote work allowed?", 5), ("Who is covered by medical insurance?", 7),
              ("How much notice must I give?", 8), ("What is the password length rule?", 9)]
UNANSWERABLE = ["What is the salary for a senior engineer?", "Which city is the head office in?",
                "What is the capital of France?"]


def cosine(a, b):
    return sum(x * y for x, y in zip(a, b)) / ((sum(x * x for x in a) * sum(y * y for y in b)) ** 0.5)


def retrieve(question, vectors):
    query = embeddings.embed_query(question)
    near = sorted(range(len(PASSAGES)), key=lambda i: cosine(query, vectors[i]), reverse=True)[:8]
    scores = embeddings.rerank(question, [PASSAGES[i] for i in near])
    return sorted(zip(near, scores), key=lambda pair: pair[1], reverse=True)[:4]


def main() -> int:
    vectors = embeddings.embed_passages(PASSAGES)
    found = correct = 0
    for question, expected in [*ANSWERABLE, *[(q, None) for q in UNANSWERABLE]]:
        top = retrieve(question, vectors)
        reply, cited = answering.answer(question, [{"text": PASSAGES[i], "score": s, "id": i} for i, s in top])
        ids = [p["id"] for p in cited]
        hit = expected in [i for i, _ in top]
        ok = expected in ids if expected is not None else not cited
        found += hit
        correct += ok
        print(f"{'ok  ' if ok else 'FAIL'} best score {top[0][1]:6.2f}  {question} -> {reply}")
    total = len(ANSWERABLE) + len(UNANSWERABLE)
    print(f"\nRight passage in top 4: {found}/{len(ANSWERABLE)} (target 85%)")
    print(f"Correct citation or correct refusal: {correct}/{total}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
