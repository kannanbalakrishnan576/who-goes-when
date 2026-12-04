# How the LLM plans were made

Each plan in `data/trials/` came from a separate Claude instance, run on 3 December 2026.
Each instance was allowed exactly one tool call, to read its prompt file, and then
had to answer by reasoning alone: no code, no shell, no solver, no other files.
Each made that one call and no others. The answers are saved exactly as they came back.

| File | Model | Prompt | Result (check.py) |
|---|---|---|---|
| `llm_base_1.csv` | Claude Sonnet | `schedule_prompt.md` | 36 jobs, 0 rule breaks |
| `llm_base_2.csv` | Claude Sonnet | `schedule_prompt.md` | 39 jobs, 0 rule breaks |
| `llm_base_3.csv` | Claude Sonnet | `schedule_prompt.md` | 36 jobs, 0 rule breaks |
| `llm_base_4.csv` | Claude Sonnet | `schedule_prompt.md` | 38 jobs, 0 rule breaks |
| `llm_base_haiku.csv` | Claude Haiku | `schedule_prompt.md` | 40 jobs, 0 rule breaks |
| `llm_sick_1.csv` | Claude Sonnet | `schedule_prompt_sick.md` | 34 jobs, 0 rule breaks |
| `llm_sick_2.csv` | Claude Sonnet | `schedule_prompt_sick.md` | 33 jobs, 0 rule breaks |

The first attempt (`llm_base_1.csv`) was given the prompt inline rather than as a file.
Its wording was identical.

These are seven attempts on one small problem. They are not a benchmark. Paste
the prompt into any chatbot, save its answer as a CSV, and run
`python3 check.py your_plan.csv` to check it the same way.
