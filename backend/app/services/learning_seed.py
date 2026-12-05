"""Idempotent seed data for CareerBridge Learning & Practice (P1.1)."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.entities import LearningSubject, LearningTopic, QuestionBankItem

SEED_SUBJECTS = [
    {
        "slug": "python-programming",
        "title": "Python Programming",
        "category": "programming",
        "description": "Core Python data structures, functions, mutability, and idiomatic patterns.",
        "order_index": 1,
        "topics": [
            {
                "slug": "python-data-structures",
                "title": "Lists, Tuples, Sets & Dictionaries",
                "difficulty": "foundational",
                "learning_objectives": [
                    "Distinguish mutable vs. immutable built-in collections",
                    "Understand average-case O(1) lookup in dicts and sets",
                    "Avoid common aliasing bugs with mutable defaults",
                ],
                "lesson_markdown": (
                    "### Built-in Collections in Python\n\n"
                    "- **List (`[]`)**: Ordered, mutable sequence. Appending is amortized `O(1)`; membership check `x in lst` is `O(n)`.\n"
                    "- **Tuple (`()`)**: Ordered, immutable sequence. Hashable when all elements are hashable.\n"
                    "- **Set (`set()`) / Dict (`{}`)**: Hash-table backed. Average-case lookup `O(1)`.\n\n"
                    "#### Common Pitfall\n"
                    "Never use a mutable object like `[]` as a default function argument (`def f(items=[]):`); use `None` instead."
                ),
                "questions": [
                    {
                        "difficulty": "foundational",
                        "prompt": "What is the average-case time complexity of checking membership (`x in s`) for a Python `set`?",
                        "options": ["O(1)", "O(log n)", "O(n)", "O(n log n)"],
                        "correct_answer": "O(1)",
                        "explanation": "Python sets are implemented as hash tables, giving O(1) average-case membership lookup.",
                    },
                    {
                        "difficulty": "foundational",
                        "prompt": "Which Python collection is ordered and immutable?",
                        "options": ["list", "tuple", "set", "dict"],
                        "correct_answer": "tuple",
                        "explanation": "Tuples preserve insertion order and cannot be modified after creation.",
                    },
                    {
                        "difficulty": "intermediate",
                        "prompt": "Why should `def append_item(x, items=[]):` be avoided in Python?",
                        "options": [
                            "Lists cannot be passed to functions",
                            "The default list is created once at function definition and shared across calls",
                            "It raises a SyntaxError",
                            "Python copies the list on every call, slowing execution",
                        ],
                        "correct_answer": "The default list is created once at function definition and shared across calls",
                        "explanation": "Mutable default arguments persist mutations across calls; use `items=None` and initialize inside.",
                    },
                    {
                        "difficulty": "intermediate",
                        "prompt": "Which of the following types CANNOT be used as a Python dictionary key?",
                        "options": ["str", "tuple of ints", "list", "int"],
                        "correct_answer": "list",
                        "explanation": "Dictionary keys must be hashable; lists are mutable and unhashable.",
                    },
                    {
                        "difficulty": "advanced",
                        "prompt": "What is the output of `a = [1, 2]; b = a; b += [3]; print(a)`?",
                        "options": ["[1, 2]", "[1, 2, 3]", "TypeError", "[3]"],
                        "correct_answer": "[1, 2, 3]",
                        "explanation": "`b` aliases the same list object as `a`, and `+=` mutates the list in-place.",
                    },
                ],
            }
        ],
    },
    {
        "slug": "dsa-core",
        "title": "Data Structures & Algorithms",
        "category": "cs",
        "description": "Asymptotic complexity, trees, graphs, and problem-solving patterns.",
        "order_index": 2,
        "topics": [
            {
                "slug": "dsa-complexity-hashing",
                "title": "Time Complexity & Hash Maps",
                "difficulty": "foundational",
                "learning_objectives": [
                    "Analyze Big-O time and space complexity",
                    "Apply hash maps to reduce O(n^2) nested loops to O(n)",
                ],
                "lesson_markdown": (
                    "### Reducing Quadratic Loops with Hash Maps\n\n"
                    "Many array problems (such as Two Sum) can be optimized from `O(n^2)` brute force to `O(n)` time "
                    "by storing previously seen values in a hash map at the cost of `O(n)` extra space."
                ),
                "questions": [
                    {
                        "difficulty": "foundational",
                        "prompt": "Using a hash map to solve the Two Sum problem reduces time complexity from O(n^2) to:",
                        "options": ["O(1)", "O(log n)", "O(n)", "O(n log n)"],
                        "correct_answer": "O(n)",
                        "explanation": "A single pass with O(1) average-case hash lookups yields O(n) total time.",
                    },
                    {
                        "difficulty": "intermediate",
                        "prompt": "What is the worst-case time complexity of binary search on a sorted array of size n?",
                        "options": ["O(1)", "O(log n)", "O(n)", "O(n log n)"],
                        "correct_answer": "O(log n)",
                        "explanation": "Binary search halves the search interval on every comparison.",
                    },
                    {
                        "difficulty": "intermediate",
                        "prompt": "Which data structure is best suited for Breadth-First Search (BFS) on a graph?",
                        "options": ["Stack", "Queue", "Min-Heap", "Trie"],
                        "correct_answer": "Queue",
                        "explanation": "BFS explores vertices level by level using a FIFO queue.",
                    },
                    {
                        "difficulty": "intermediate",
                        "prompt": "What is the average-case time complexity of inserting an element into a balanced Binary Search Tree (e.g., AVL)?",
                        "options": ["O(1)", "O(log n)", "O(n)", "O(n^2)"],
                        "correct_answer": "O(log n)",
                        "explanation": "A balanced BST maintains height O(log n), bounding insertion cost.",
                    },
                    {
                        "difficulty": "advanced",
                        "prompt": "In worst-case hash collisions (all keys hashing to the same bucket with chaining), lookup degrades to:",
                        "options": ["O(1)", "O(log n)", "O(n)", "O(n log n)"],
                        "correct_answer": "O(n)",
                        "explanation": "Scanning a single bucket of n colliding keys takes O(n) time.",
                    },
                ],
            }
        ],
    },
    {
        "slug": "dbms-sql",
        "title": "DBMS & SQL",
        "category": "sql",
        "description": "Relational modeling, indexing, transactions, and SQL query optimization.",
        "order_index": 3,
        "topics": [
            {
                "slug": "sql-joins-indexes",
                "title": "SQL Joins & B-Tree Indexing",
                "difficulty": "foundational",
                "learning_objectives": [
                    "Differentiate INNER JOIN and LEFT JOIN semantics",
                    "Understand when B-Tree indexes speed up WHERE and JOIN clauses",
                ],
                "lesson_markdown": (
                    "### SQL Joins & Indexing\n\n"
                    "- **INNER JOIN**: Returns only rows with matching keys in both tables.\n"
                    "- **LEFT JOIN**: Returns all rows from the left table and matching rows (or NULL) from the right.\n"
                    "- **B-Tree Index**: Speeds up equality and range lookups, but adds write overhead on INSERT/UPDATE."
                ),
                "questions": [
                    {
                        "difficulty": "foundational",
                        "prompt": "Which JOIN returns all rows from the left table even if there is no match in the right table?",
                        "options": ["INNER JOIN", "LEFT JOIN", "CROSS JOIN", "SELF JOIN"],
                        "correct_answer": "LEFT JOIN",
                        "explanation": "LEFT JOIN preserves all left-table rows and fills unmatched right-table columns with NULL.",
                    },
                    {
                        "difficulty": "intermediate",
                        "prompt": "What is a primary trade-off of adding multiple indexes to a write-heavy table?",
                        "options": [
                            "SELECT queries become slower",
                            "INSERT/UPDATE/DELETE operations incur extra index maintenance overhead",
                            "Primary keys stop working",
                            "Joins are disabled",
                        ],
                        "correct_answer": "INSERT/UPDATE/DELETE operations incur extra index maintenance overhead",
                        "explanation": "Every write must update the table and all associated indexes.",
                    },
                    {
                        "difficulty": "foundational",
                        "prompt": "Which SQL clause filters grouped rows AFTER aggregation?",
                        "options": ["WHERE", "HAVING", "ORDER BY", "DISTINCT"],
                        "correct_answer": "HAVING",
                        "explanation": "WHERE filters rows before GROUP BY; HAVING filters groups after aggregation.",
                    },
                    {
                        "difficulty": "intermediate",
                        "prompt": "Which ACID property guarantees that a committed transaction persists even after a power failure?",
                        "options": ["Atomicity", "Consistency", "Isolation", "Durability"],
                        "correct_answer": "Durability",
                        "explanation": "Durability ensures committed changes are written to non-volatile storage.",
                    },
                    {
                        "difficulty": "advanced",
                        "prompt": "For a composite B-Tree index on `(last_name, first_name)`, which query can use the index efficiently?",
                        "options": [
                            "WHERE first_name = 'Ada'",
                            "WHERE last_name = 'Lovelace'",
                            "WHERE first_name LIKE '%ada%'",
                            "None of the above",
                        ],
                        "correct_answer": "WHERE last_name = 'Lovelace'",
                        "explanation": "B-Tree composite indexes follow the leftmost-prefix rule.",
                    },
                ],
            }
        ],
    },
    {
        "slug": "aptitude-quant",
        "title": "Quantitative & Logical Aptitude",
        "category": "aptitude",
        "description": "Placement-style probability, ratios, and logical reasoning.",
        "order_index": 4,
        "topics": [
            {
                "slug": "aptitude-percentages-ratios",
                "title": "Percentages, Ratios & Probability",
                "difficulty": "foundational",
                "learning_objectives": [
                    "Compute successive percentage changes accurately",
                    "Solve basic conditional and independent probability problems",
                ],
                "lesson_markdown": (
                    "### Successive Percentage Change\n\n"
                    "If a value increases by `a%` and then decreases by `b%`, the net change is `a - b - (a*b)/100`%."
                ),
                "questions": [
                    {
                        "difficulty": "foundational",
                        "prompt": "A price increases by 20% and then decreases by 20%. What is the net percentage change?",
                        "options": ["0%", "-4%", "+4%", "-2%"],
                        "correct_answer": "-4%",
                        "explanation": "100 -> 120 -> 96, which is a net 4% decrease.",
                    },
                    {
                        "difficulty": "foundational",
                        "prompt": "If two fair 6-sided dice are rolled, what is the probability that both show 6?",
                        "options": ["1/6", "1/12", "1/36", "1/18"],
                        "correct_answer": "1/36",
                        "explanation": "Independent events: (1/6) * (1/6) = 1/36.",
                    },
                    {
                        "difficulty": "intermediate",
                        "prompt": "If the ratio of A to B is 3:4 and B to C is 2:5, what is the ratio A:B:C?",
                        "options": ["3:4:5", "3:4:10", "6:8:10", "3:2:5"],
                        "correct_answer": "3:4:10",
                        "explanation": "Scale B:C = 2:5 by 2 to get 4:10, so A:B:C = 3:4:10.",
                    },
                    {
                        "difficulty": "intermediate",
                        "prompt": "A train 120m long passes a pole in 6 seconds. What is its speed in km/h?",
                        "options": ["60 km/h", "72 km/h", "54 km/h", "80 km/h"],
                        "correct_answer": "72 km/h",
                        "explanation": "Speed = 120/6 = 20 m/s = 20 * 18/5 = 72 km/h.",
                    },
                    {
                        "difficulty": "advanced",
                        "prompt": "In how many ways can 4 distinct books be arranged on a shelf?",
                        "options": ["16", "24", "12", "8"],
                        "correct_answer": "24",
                        "explanation": "4! = 4 * 3 * 2 * 1 = 24 permutations.",
                    },
                ],
            }
        ],
    },
    {
        "slug": "aiml-fundamentals",
        "title": "AI & Machine Learning Fundamentals",
        "category": "aiml",
        "description": "Supervised learning, evaluation metrics, and overfitting prevention.",
        "order_index": 5,
        "topics": [
            {
                "slug": "ml-evaluation-metrics",
                "title": "Precision, Recall & Overfitting",
                "difficulty": "foundational",
                "learning_objectives": [
                    "Choose between precision, recall, and F1-score for imbalanced datasets",
                    "Identify overfitting using train vs. validation loss",
                ],
                "lesson_markdown": (
                    "### Model Evaluation\n\n"
                    "- **Precision**: `TP / (TP + FP)` — important when false positives are costly.\n"
                    "- **Recall**: `TP / (TP + FN)` — important when missing positive cases is costly.\n"
                    "- **Overfitting**: Low training error but high validation error."
                ),
                "questions": [
                    {
                        "difficulty": "foundational",
                        "prompt": "Which metric is most informative when a dataset is heavily class-imbalanced?",
                        "options": ["Accuracy", "F1-Score", "Training Loss", "Batch Size"],
                        "correct_answer": "F1-Score",
                        "explanation": "Accuracy can be misleading on imbalanced classes; F1 balances precision and recall.",
                    },
                    {
                        "difficulty": "foundational",
                        "prompt": "A model achieves 99% training accuracy but 62% validation accuracy. This indicates:",
                        "options": ["Underfitting", "Overfitting", "Data leakage in test set", "Perfect generalization"],
                        "correct_answer": "Overfitting",
                        "explanation": "Memorizing training data without generalizing to unseen validation data is overfitting.",
                    },
                    {
                        "difficulty": "intermediate",
                        "prompt": "Which technique helps reduce overfitting in neural networks by randomly zeroing activations during training?",
                        "options": ["Dropout", "Gradient Exploding", "Increasing learning rate", "Removing validation split"],
                        "correct_answer": "Dropout",
                        "explanation": "Dropout prevents co-adaptation of neurons and acts as regularization.",
                    },
                    {
                        "difficulty": "intermediate",
                        "prompt": "Why do we split data into train, validation, and test sets?",
                        "options": [
                            "To tune hyperparameters on validation without leaking test performance",
                            "To triple the dataset size",
                            "To avoid normalizing features",
                            "To speed up GPU memory",
                        ],
                        "correct_answer": "To tune hyperparameters on validation without leaking test performance",
                        "explanation": "The test set must remain unseen until final evaluation to give an unbiased estimate.",
                    },
                    {
                        "difficulty": "advanced",
                        "prompt": "In binary classification, what does Precision measure?",
                        "options": ["TP / (TP + FN)", "TP / (TP + FP)", "TN / (TN + FP)", "(TP + TN) / Total"],
                        "correct_answer": "TP / (TP + FP)",
                        "explanation": "Precision is the fraction of predicted positives that are actually positive.",
                    },
                ],
            }
        ],
    },
]


def seed_learning_content(db: Session) -> dict[str, int]:
    """Idempotently seed curated subjects, topics, and approved MCQs."""
    created_subjects = 0
    created_topics = 0
    created_questions = 0

    for subj_data in SEED_SUBJECTS:
        subj = db.query(LearningSubject).filter(LearningSubject.slug == subj_data["slug"]).first()
        if not subj:
            subj = LearningSubject(
                slug=subj_data["slug"],
                title=subj_data["title"],
                category=subj_data["category"],
                description=subj_data["description"],
                order_index=subj_data["order_index"],
            )
            db.add(subj)
            db.flush()
            created_subjects += 1

        for idx, top_data in enumerate(subj_data["topics"], start=1):
            topic = db.query(LearningTopic).filter(LearningTopic.slug == top_data["slug"]).first()
            if not topic:
                topic = LearningTopic(
                    subject_id=subj.id,
                    slug=top_data["slug"],
                    title=top_data["title"],
                    difficulty=top_data["difficulty"],
                    learning_objectives=top_data["learning_objectives"],
                    lesson_markdown=top_data["lesson_markdown"],
                    order_index=idx,
                )
                db.add(topic)
                db.flush()
                created_topics += 1

            for q_data in top_data["questions"]:
                existing_q = (
                    db.query(QuestionBankItem)
                    .filter(QuestionBankItem.topic_id == topic.id, QuestionBankItem.prompt == q_data["prompt"])
                    .first()
                )
                if not existing_q:
                    db.add(
                        QuestionBankItem(
                            topic_id=topic.id,
                            question_type="mcq",
                            difficulty=q_data["difficulty"],
                            prompt=q_data["prompt"],
                            options=q_data["options"],
                            correct_answer=q_data["correct_answer"],
                            explanation=q_data["explanation"],
                            source_type="curated",
                            is_approved=True,
                            is_active=True,
                        )
                    )
                    created_questions += 1

    db.commit()
    return {
        "created_subjects": created_subjects,
        "created_topics": created_topics,
        "created_questions": created_questions,
    }
