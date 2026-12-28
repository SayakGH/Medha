from __future__ import annotations
 
from typing import TypedDict
 
 
class QuizQuestionSeed(TypedDict):
    question: str
    option_a: str
    option_b: str
    option_c: str
    option_d: str
    correct_option: str
    explanation: str
    difficulty: str
 
 
class SubtopicSeed(TypedDict):
    title: str
    description: str
    questions: list[QuizQuestionSeed]
 
 
class CourseSeed(TypedDict):
    title: str
    description: str
    subtopics: list[SubtopicSeed]
 
 
COURSES: list[CourseSeed] = [
    {
        "title": "Responsible AI",
        "description": (
            "Comprehensive course covering the principles, ethics, explainability, "
            "privacy, safety, governance, and evaluation of Responsible AI systems, "
            "including Generative AI, RAG, and AI Agents."
        ),
        "subtopics": [
            {
                "title": "Introduction to Responsible AI",
                "description": "Overview of Responsible AI, why it matters, and real-world risks of unmitigated AI systems.",
                "questions": [
                    {
                        "question": "What is the primary goal of Responsible AI?",
                        "option_a": "Maximizing model parameter count regardless of cost",
                        "option_b": "Designing, developing, and deploying AI systems that are ethical, safe, fair, and accountable",
                        "option_c": "Eliminating all human oversight from automated decisions",
                        "option_d": "Replacing traditional software engineering with deep learning",
                        "correct_option": "B",
                        "explanation": "Responsible AI focuses on ensuring AI systems are safe, fair, transparent, privacy-preserving, and accountable throughout their lifecycle.",
                        "difficulty": "easy",
                    },
                    {
                        "question": "At which stage of the AI lifecycle should Responsible AI practices be applied?",
                        "option_a": "Only after the model is deployed to production",
                        "option_b": "Only during data collection",
                        "option_c": "Across the entire lifecycle from problem framing and data collection to deployment and monitoring",
                        "option_d": "Only when a regulatory audit is scheduled",
                        "correct_option": "C",
                        "explanation": "Risks can enter at problem framing, data sourcing, training, deployment, or drift in production, so Responsible AI is an end-to-end practice.",
                        "difficulty": "medium",
                    },
                ],
            },
            {
                "title": "Core Principles of Responsible AI",
                "description": "Foundational pillars: fairness, reliability and safety, privacy and security, inclusiveness, transparency, and accountability.",
                "questions": [
                    {
                        "question": "Which of the following is NOT typically considered a core principle of Responsible AI?",
                        "option_a": "Fairness and non-discrimination",
                        "option_b": "Transparency and explainability",
                        "option_c": "Proprietary obfuscation of all model failures",
                        "option_d": "Accountability and human oversight",
                        "correct_option": "C",
                        "explanation": "Hiding model failures contradicts transparency and accountability; Responsible AI promotes clear documentation and oversight.",
                        "difficulty": "easy",
                    },
                    {
                        "question": "What does the principle of 'Inclusiveness' in Responsible AI emphasize?",
                        "option_a": "Training models exclusively on English-language datasets",
                        "option_b": "Ensuring AI systems empower and work reliably for people across diverse abilities, demographics, and contexts",
                        "option_c": "Granting admin access to all users",
                        "option_d": "Using only open-source licenses",
                        "correct_option": "B",
                        "explanation": "Inclusiveness ensures AI systems are accessible and equitable for diverse user populations, including people with disabilities and underrepresented groups.",
                        "difficulty": "medium",
                    },
                ],
            },
            {
                "title": "AI Ethics and Bias",
                "description": "Sources of dataset and algorithmic bias, fairness metrics, and bias mitigation strategies.",
                "questions": [
                    {
                        "question": "What is 'historical bias' in an AI training dataset?",
                        "option_a": "Bias introduced by using outdated Python libraries",
                        "option_b": "Existing societal inequalities and prejudices reflected in historical data even when sampled accurately",
                        "option_c": "Random noise added during differential privacy",
                        "option_d": "Overfitting caused by training for too many epochs",
                        "correct_option": "B",
                        "explanation": "Historical bias occurs when past real-world inequities are embedded in historical records used to train a model.",
                        "difficulty": "easy",
                    },
                    {
                        "question": "Which fairness criterion requires that the probability of a positive prediction is equal across protected demographic groups?",
                        "option_a": "Demographic parity (statistical parity)",
                        "option_b": "Gradient clipping",
                        "option_c": "Tokenization consistency",
                        "option_d": "Model quantization",
                        "correct_option": "A",
                        "explanation": "Demographic parity (statistical parity) requires positive outcome rates to be equal across protected groups.",
                        "difficulty": "medium",
                    },
                ],
            },
            {
                "title": "Explainable AI (XAI)",
                "description": "Interpretable models vs. post-hoc explanation techniques such as SHAP, LIME, and feature attributions.",
                "questions": [
                    {
                        "question": "What is the difference between an intrinsically interpretable model and a post-hoc explanation method?",
                        "option_a": "Intrinsically interpretable models are always deep neural networks",
                        "option_b": "Intrinsically interpretable models (like shallow decision trees) are understandable by structure, while post-hoc methods explain black-box predictions after training",
                        "option_c": "Post-hoc methods cannot be used on tabular data",
                        "option_d": "There is no difference; both terms mean the same thing",
                        "correct_option": "B",
                        "explanation": "Simple linear models or shallow trees are transparent by design, whereas methods like SHAP or LIME approximate feature contributions after training.",
                        "difficulty": "easy",
                    },
                    {
                        "question": "Which XAI technique is grounded in cooperative game theory to assign each feature a fair contribution to a prediction?",
                        "option_a": "SHAP (SHapley Additive exPlanations)",
                        "option_b": "Dropout regularization",
                        "option_c": "Batch normalization",
                        "option_d": "K-means clustering",
                        "correct_option": "A",
                        "explanation": "SHAP uses Shapley values from cooperative game theory to attribute prediction differences to individual input features.",
                        "difficulty": "medium",
                    },
                ],
            },
            {
                "title": "AI Privacy and Data Protection",
                "description": "PII handling, data minimization, differential privacy, federated learning, and membership inference risks.",
                "questions": [
                    {
                        "question": "What does the principle of 'data minimization' require when building AI systems?",
                        "option_a": "Deleting all model weights after training",
                        "option_b": "Collecting and retaining only the personal data strictly necessary for the stated purpose",
                        "option_c": "Compressing images to the lowest possible resolution",
                        "option_d": "Training only on synthetic data in all cases",
                        "correct_option": "B",
                        "explanation": "Data minimization limits data collection and retention to what is directly needed, reducing privacy exposure.",
                        "difficulty": "easy",
                    },
                    {
                        "question": "How does Differential Privacy protect individuals in a dataset?",
                        "option_a": "By encrypting the database password with SHA-256",
                        "option_b": "By adding calibrated mathematical noise so outputs reveal little about whether any single individual's record was included",
                        "option_c": "By storing data only in local browser cookies",
                        "option_d": "By removing column headers from CSV files",
                        "correct_option": "B",
                        "explanation": "Differential privacy provides a formal guarantee by injecting calibrated noise so individual participation cannot be reliably inferred.",
                        "difficulty": "medium",
                    },
                ],
            },
            {
                "title": "AI Transparency and Accountability",
                "description": "Model cards, datasheets for datasets, audit trails, and clear ownership of AI outcomes.",
                "questions": [
                    {
                        "question": "What is the purpose of a 'Model Card'?",
                        "option_a": "To store GPU billing receipts",
                        "option_b": "To provide standardized documentation of a model's intended use, performance across groups, limitations, and ethical considerations",
                        "option_c": "To replace unit tests in CI/CD pipelines",
                        "option_d": "To serve as a user login token",
                        "correct_option": "B",
                        "explanation": "Model cards document intended use cases, evaluation metrics, caveats, and limitations to support transparency.",
                        "difficulty": "easy",
                    },
                    {
                        "question": "Why are immutable audit logs important for AI accountability?",
                        "option_a": "They speed up matrix multiplication on GPUs",
                        "option_b": "They enable tracing who trained, approved, modified, or queried a model when investigating incidents",
                        "option_c": "They automatically fix biased training data",
                        "option_d": "They eliminate the need for privacy policies",
                        "correct_option": "B",
                        "explanation": "Audit logs establish traceability and clear responsibility when an AI system produces an unexpected or harmful outcome.",
                        "difficulty": "medium",
                    },
                ],
            },
            {
                "title": "AI Safety and Security",
                "description": "Adversarial examples, data poisoning, model inversion, robustness, and fail-safe mechanisms.",
                "questions": [
                    {
                        "question": "What is a 'data poisoning' attack against a machine learning model?",
                        "option_a": "Overloading an API server with too many HTTP requests",
                        "option_b": "Intentionally manipulating training data to corrupt the model's learned behavior or insert backdoors",
                        "option_c": "Running inference on a CPU instead of a GPU",
                        "option_d": "Forgetting to normalize input features",
                        "correct_option": "B",
                        "explanation": "Data poisoning tampers with training examples to degrade accuracy or trigger targeted misbehavior at inference time.",
                        "difficulty": "easy",
                    },
                    {
                        "question": "What is an 'adversarial example' in AI security?",
                        "option_a": "A unit test that checks API status codes",
                        "option_b": "An input crafted with subtle perturbations designed to cause a model to make a confident but wrong prediction",
                        "option_c": "A competitor's open-source model",
                        "option_d": "A dataset with missing values",
                        "correct_option": "B",
                        "explanation": "Adversarial examples exploit model sensitivity to small, often imperceptible input perturbations to force misclassifications.",
                        "difficulty": "medium",
                    },
                ],
            },
            {
                "title": "Responsible Generative AI",
                "description": "Hallucinations, prompt injection, toxicity filtering, watermarking, and copyright considerations in GenAI.",
                "questions": [
                    {
                        "question": "What does 'hallucination' refer to in Large Language Models (LLMs)?",
                        "option_a": "Slow response latency under heavy load",
                        "option_b": "Generating plausible-sounding but factually incorrect or fabricated information",
                        "option_c": "Refusing to answer harmful requests",
                        "option_d": "Exceeding the maximum context window",
                        "correct_option": "B",
                        "explanation": "LLMs can produce fluent, confident text that is ungrounded or factually false, known as hallucination.",
                        "difficulty": "easy",
                    },
                    {
                        "question": "Which defense helps mitigate prompt injection attacks in Generative AI applications?",
                        "option_a": "Increasing the temperature parameter to 2.0",
                        "option_b": "Separating untrusted user/external data from system instructions, applying input/output guardrails, and enforcing least-privilege tool access",
                        "option_c": "Disabling HTTPS on the API endpoint",
                        "option_d": "Removing all system prompts",
                        "correct_option": "B",
                        "explanation": "Prompt injection is mitigated through instruction/data separation, strict tool permissions, and layered input/output validation.",
                        "difficulty": "medium",
                    },
                ],
            },
            {
                "title": "Responsible AI in RAG and AI Agents",
                "description": "Grounding, citation verification, indirect prompt injection in retrieved documents, and human-in-the-loop agent guardrails.",
                "questions": [
                    {
                        "question": "Why is Retrieval-Augmented Generation (RAG) helpful for Responsible AI?",
                        "option_a": "It guarantees zero latency",
                        "option_b": "It grounds responses in verified external documents and enables source citations, reducing hallucinations",
                        "option_c": "It removes the need for access control on documents",
                        "option_d": "It eliminates all bias from the underlying LLM",
                        "correct_option": "B",
                        "explanation": "RAG anchors model outputs to retrieved reference material, improving factual accuracy and auditability via citations.",
                        "difficulty": "easy",
                    },
                    {
                        "question": "What is a key Responsible AI risk specific to autonomous AI Agents with tool-calling capabilities?",
                        "option_a": "Syntax errors in HTML templates",
                        "option_b": "Unintended or irreversible real-world actions triggered by indirect prompt injection or misinterpretation without human approval",
                        "option_c": "Inability to use JSON responses",
                        "option_d": "Static file caching",
                        "correct_option": "B",
                        "explanation": "Agents that invoke external APIs or modify state require least-privilege permissions, sandboxing, and human-in-the-loop confirmation for high-impact actions.",
                        "difficulty": "medium",
                    },
                ],
            },
            {
                "title": "AI Governance and Regulations",
                "description": "Risk-based AI regulation (EU AI Act), NIST AI RMF, ISO/IEC 42001, and organizational AI governance boards.",
                "questions": [
                    {
                        "question": "How does the EU AI Act primarily classify AI systems?",
                        "option_a": "By programming language used",
                        "option_b": "By risk level (Unacceptable, High, Limited, and Minimal risk)",
                        "option_c": "By company revenue only",
                        "option_d": "By number of training GPUs",
                        "correct_option": "B",
                        "explanation": "The EU AI Act uses a risk-based framework where obligations scale with the potential harm of the AI use case.",
                        "difficulty": "easy",
                    },
                    {
                        "question": "What are the four core functions of the NIST AI Risk Management Framework (AI RMF)?",
                        "option_a": "Build, Train, Deploy, Monetize",
                        "option_b": "Govern, Map, Measure, Manage",
                        "option_c": "Collect, Clean, Label, Predict",
                        "option_d": "Encrypt, Hash, Sign, Verify",
                        "correct_option": "B",
                        "explanation": "The NIST AI RMF organizes risk management around four functions: Govern, Map, Measure, and Manage.",
                        "difficulty": "medium",
                    },
                ],
            },
            {
                "title": "Responsible AI Testing and Evaluation",
                "description": "Red-teaming, fairness/safety benchmarks, continuous monitoring, and drift detection in production.",
                "questions": [
                    {
                        "question": "What is 'AI red-teaming'?",
                        "option_a": "Color-coding UI buttons in red",
                        "option_b": "Structured adversarial testing to proactively uncover safety, security, bias, and policy failures before or after deployment",
                        "option_c": "Deleting failed training runs",
                        "option_d": "Benchmarking CPU clock speed",
                        "correct_option": "B",
                        "explanation": "Red-teaming simulates adversarial or edge-case interactions to expose vulnerabilities and harmful behaviors in AI systems.",
                        "difficulty": "easy",
                    },
                    {
                        "question": "Why is continuous post-deployment monitoring required for Responsible AI?",
                        "option_a": "Because model weights never need updates",
                        "option_b": "Because data distribution shifts, emerging misuse patterns, and concept drift can degrade fairness and safety over time",
                        "option_c": "Because unit tests only run in production",
                        "option_d": "To increase cloud storage usage",
                        "correct_option": "B",
                        "explanation": "Real-world inputs evolve over time; continuous monitoring detects drift, bias regressions, and safety incidents early.",
                        "difficulty": "medium",
                    },
                ],
            },
        ],
    },
    {
        "title": "Python Foundations",
        "description": (
            "Foundational Python programming course covering syntax, operators, "
            "control flow, data structures, functions, OOP, exception handling, "
            "file I/O, and modular development with libraries."
        ),
        "subtopics": [
            {
                "title": "Python Basics",
                "description": "Variables, primitive data types, type conversion, input/output, and basic syntax rules.",
                "questions": [
                    {
                        "question": "Which of the following is a valid variable name in Python?",
                        "option_a": "2nd_value",
                        "option_b": "user_age",
                        "option_c": "user-age",
                        "option_d": "class",
                        "correct_option": "B",
                        "explanation": "Variable names must start with a letter or underscore, cannot contain hyphens, and cannot be reserved keywords like 'class'.",
                        "difficulty": "easy",
                    },
                    {
                        "question": "What is the output of `type(10 / 2)` in Python 3?",
                        "option_a": "<class 'int'>",
                        "option_b": "<class 'float'>",
                        "option_c": "<class 'str'>",
                        "option_d": "<class 'bool'>",
                        "correct_option": "B",
                        "explanation": "In Python 3, the true division operator `/` always returns a `float`, even when dividing two integers evenly.",
                        "difficulty": "medium",
                    },
                ],
            },
            {
                "title": "Operators and Expressions",
                "description": "Arithmetic, comparison, logical, assignment, identity, membership operators, and operator precedence.",
                "questions": [
                    {
                        "question": "Which operator performs floor (integer) division in Python?",
                        "option_a": "/",
                        "option_b": "//",
                        "option_c": "%",
                        "option_d": "**",
                        "correct_option": "B",
                        "explanation": "`//` returns the floored quotient, whereas `/` returns a float and `%` returns the remainder.",
                        "difficulty": "easy",
                    },
                    {
                        "question": "What does `3 ** 2 * 2` evaluate to in Python?",
                        "option_a": "36",
                        "option_b": "18",
                        "option_c": "12",
                        "option_d": "81",
                        "correct_option": "B",
                        "explanation": "Exponentiation (`**`) has higher precedence than multiplication (`*`), so `3 ** 2` is 9, and `9 * 2` is 18.",
                        "difficulty": "medium",
                    },
                ],
            },
            {
                "title": "Conditional Statements",
                "description": "if, elif, else branches, truthiness, nested conditions, and conditional expressions.",
                "questions": [
                    {
                        "question": "Which keyword is used in Python to check an additional condition if the previous `if` condition was False?",
                        "option_a": "elseif",
                        "option_b": "elif",
                        "option_c": "else if",
                        "option_d": "when",
                        "correct_option": "B",
                        "explanation": "Python uses `elif` for chained conditional branches.",
                        "difficulty": "easy",
                    },
                    {
                        "question": "Which of the following values evaluates to `False` in a Python boolean context?",
                        "option_a": "[0]",
                        "option_b": "\"False\"",
                        "option_c": "[]",
                        "option_d": "-1",
                        "correct_option": "C",
                        "explanation": "Empty collections like `[]` are falsy, whereas non-empty lists `[0]`, non-empty strings `\"False\"`, and non-zero numbers `-1` are truthy.",
                        "difficulty": "medium",
                    },
                ],
            },
            {
                "title": "Loops and Iterations",
                "description": "for loops, while loops, range(), enumerate(), break, continue, and loop else clauses.",
                "questions": [
                    {
                        "question": "What does `list(range(1, 5))` produce?",
                        "option_a": "[1, 2, 3, 4, 5]",
                        "option_b": "[1, 2, 3, 4]",
                        "option_c": "[0, 1, 2, 3, 4]",
                        "option_d": "[2, 3, 4, 5]",
                        "correct_option": "B",
                        "explanation": "`range(start, stop)` includes `start` and excludes `stop`, producing `1, 2, 3, 4`.",
                        "difficulty": "easy",
                    },
                    {
                        "question": "What is the effect of the `continue` statement inside a loop?",
                        "option_a": "It terminates the entire loop immediately",
                        "option_b": "It skips the rest of the current iteration and moves to the next iteration",
                        "option_c": "It restarts the program from line 1",
                        "option_d": "It exits the enclosing function",
                        "correct_option": "B",
                        "explanation": "`continue` jumps to the next iteration of the loop, whereas `break` exits the loop completely.",
                        "difficulty": "easy",
                    },
                ],
            },
            {
                "title": "Python Data Structures",
                "description": "Lists, tuples, sets, dictionaries, comprehensions, and mutability.",
                "questions": [
                    {
                        "question": "Which built-in Python data structure is immutable and ordered?",
                        "option_a": "list",
                        "option_b": "tuple",
                        "option_c": "set",
                        "option_d": "dict",
                        "correct_option": "B",
                        "explanation": "Tuples are ordered and immutable; lists, sets, and dictionaries are mutable.",
                        "difficulty": "easy",
                    },
                    {
                        "question": "What happens if you try to access a missing key `k` in a dictionary `d` using `d.get(k, 0)`?",
                        "option_a": "It raises a KeyError",
                        "option_b": "It returns 0 without raising an exception",
                        "option_c": "It deletes the dictionary",
                        "option_d": "It returns True",
                        "correct_option": "B",
                        "explanation": "`dict.get(key, default)` safely returns the default value (`0`) when the key is not present.",
                        "difficulty": "medium",
                    },
                ],
            },
            {
                "title": "Functions in Python",
                "description": "Defining functions, parameters, default arguments, *args/**kwargs, return values, scope, and lambda functions.",
                "questions": [
                    {
                        "question": "What does a Python function return if it has no `return` statement?",
                        "option_a": "0",
                        "option_b": "None",
                        "option_c": "False",
                        "option_d": "It raises a SyntaxError",
                        "correct_option": "B",
                        "explanation": "Functions without an explicit `return` value implicitly return `None`.",
                        "difficulty": "easy",
                    },
                    {
                        "question": "What do `*args` and `**kwargs` allow a function to accept?",
                        "option_a": "Only integer arguments",
                        "option_b": "A variable number of positional arguments (`*args`) and keyword arguments (`**kwargs`)",
                        "option_c": "Only two arguments maximum",
                        "option_d": "Pointers to C memory addresses",
                        "correct_option": "B",
                        "explanation": "`*args` collects extra positional arguments into a tuple, and `**kwargs` collects extra keyword arguments into a dictionary.",
                        "difficulty": "medium",
                    },
                ],
            },
            {
                "title": "Object-Oriented Programming (OOP)",
                "description": "Classes, objects, __init__, instance vs. class attributes, inheritance, encapsulation, and polymorphism.",
                "questions": [
                    {
                        "question": "What is the purpose of the `__init__` method in a Python class?",
                        "option_a": "To delete an object from memory",
                        "option_b": "To initialize a newly created instance's attributes",
                        "option_c": "To import external modules",
                        "option_d": "To convert a class into a dictionary",
                        "correct_option": "B",
                        "explanation": "`__init__` is the initializer method automatically called when a new instance of a class is created.",
                        "difficulty": "easy",
                    },
                    {
                        "question": "What does `super().__init__(...)` do inside a subclass?",
                        "option_a": "It skips parent class initialization",
                        "option_b": "It calls the parent (superclass) `__init__` method so inherited initialization logic runs",
                        "option_c": "It makes all attributes private",
                        "option_d": "It creates a static method",
                        "correct_option": "B",
                        "explanation": "`super()` delegates method calls to the parent class in the method resolution order (MRO).",
                        "difficulty": "medium",
                    },
                ],
            },
            {
                "title": "Exception Handling",
                "description": "try, except, else, finally blocks, raising exceptions, and custom exception classes.",
                "questions": [
                    {
                        "question": "When does the `finally` block execute in a `try ... except ... finally` statement?",
                        "option_a": "Only when an exception is raised",
                        "option_b": "Always, whether an exception occurred or not",
                        "option_c": "Only when no exception is raised",
                        "option_d": "Only if `break` is used",
                        "correct_option": "B",
                        "explanation": "The `finally` block is guaranteed to run for cleanup regardless of whether an exception was raised or caught.",
                        "difficulty": "easy",
                    },
                    {
                        "question": "Which keyword is used to manually trigger an exception in Python?",
                        "option_a": "throw",
                        "option_b": "raise",
                        "option_c": "catch",
                        "option_d": "abort",
                        "correct_option": "B",
                        "explanation": "Python uses `raise` (e.g., `raise ValueError('invalid')`) to trigger an exception.",
                        "difficulty": "easy",
                    },
                ],
            },
            {
                "title": "File Handling",
                "description": "Opening, reading, writing, and appending files using context managers (`with open(...)`), text vs. binary modes, and JSON/CSV.",
                "questions": [
                    {
                        "question": "Why is `with open('data.txt', 'r') as f:` preferred over `f = open('data.txt', 'r')`?",
                        "option_a": "It automatically closes the file when the block exits, even if an error occurs",
                        "option_b": "It encrypts the file contents automatically",
                        "option_c": "It doubles the read speed on SSDs",
                        "option_d": "It creates a backup copy of the file",
                        "correct_option": "A",
                        "explanation": "The `with` statement uses a context manager to ensure the file handle is reliably closed.",
                        "difficulty": "easy",
                    },
                    {
                        "question": "What happens when you open an existing file with mode `'w'`?",
                        "option_a": "New content is appended to the end of the file",
                        "option_b": "The existing file content is truncated (overwritten)",
                        "option_c": "Python raises a FileExistsError",
                        "option_d": "The file is opened in read-only mode",
                        "correct_option": "B",
                        "explanation": "Mode `'w'` truncates an existing file before writing; mode `'a'` appends to the end.",
                        "difficulty": "medium",
                    },
                ],
            },
            {
                "title": "Modules, Packages, and Libraries",
                "description": "Importing modules, `__name__ == '__main__'`, standard library, virtual environments, and pip packages.",
                "questions": [
                    {
                        "question": "What is the purpose of `if __name__ == '__main__':` in a Python script?",
                        "option_a": "To declare global constants",
                        "option_b": "To run a block of code only when the file is executed directly, not when imported as a module",
                        "option_c": "To install missing pip packages automatically",
                        "option_d": "To enable multi-threading",
                        "correct_option": "B",
                        "explanation": "When a file is run directly, `__name__` is `'__main__'`; when imported, `__name__` is the module's name.",
                        "difficulty": "easy",
                    },
                    {
                        "question": "Which standard tool is commonly used to install third-party Python packages from PyPI?",
                        "option_a": "pip",
                        "option_b": "gcc",
                        "option_c": "make",
                        "option_d": "sqlite3",
                        "correct_option": "A",
                        "explanation": "`pip` is Python's standard package installer for installing libraries from the Python Package Index (PyPI).",
                        "difficulty": "easy",
                    },
                ],
            },
        ],
    },
]