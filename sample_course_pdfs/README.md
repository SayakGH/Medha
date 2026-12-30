# Introduction to AI: upload guide

The seed script created a draft course with three subtopics and one quiz question in each. These six original PDFs are ready for manual upload:

| Subtopic | Upload these PDFs |
| --- | --- |
| AI Foundations | `01-ai-foundations-what-is-ai.pdf`, `01-ai-foundations-everyday-examples.pdf` |
| Machine Learning Basics | `02-machine-learning-how-models-learn.pdf`, `02-machine-learning-prediction-tasks.pdf` |
| Generative AI Basics | `03-generative-ai-text-generation.pdf`, `03-generative-ai-responsible-use.pdf` |

In the admin frontend, select **Introduction to AI**, open **Subtopics & Course Documents**, select each subtopic, and upload its two PDFs one at a time. Refresh the document list to check that ingestion has completed. When every PDF is ready, check **Publishing Readiness** and publish if you want learners to access the course.

To recreate the PDFs or seed a missing course or subtopic, run `.venv/bin/python scripts/seed_intro_ai.py` from the repository root. The script reuses the existing course, subtopics, and quiz questions when present.
