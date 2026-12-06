# Observed capability gaps

40 shared questions selected by strata and seed. Provider outputs are evaluation-only.

| Category | Model | Correct | Shared questions | Invalid |
|---|---|---:|---:|---:|
| arithmetic | SmolVLM base | 0 | 6 | 0 |
| comparison | SmolVLM base | 4 | 7 | 0 |
| extraction | SmolVLM base | 6 | 7 | 0 |
| multi_step | SmolVLM base | 0 | 7 | 0 |
| ratios_percentages | SmolVLM base | 0 | 7 | 0 |
| trend | SmolVLM base | 2 | 6 | 0 |
| arithmetic | SmolVLM adapted | 0 | 6 | 0 |
| comparison | SmolVLM adapted | 4 | 7 | 0 |
| extraction | SmolVLM adapted | 6 | 7 | 0 |
| multi_step | SmolVLM adapted | 0 | 7 | 0 |
| ratios_percentages | SmolVLM adapted | 0 | 7 | 0 |
| trend | SmolVLM adapted | 2 | 6 | 0 |
| arithmetic | Qwen local | 2 | 6 | 1 |
| comparison | Qwen local | 7 | 7 | 0 |
| extraction | Qwen local | 7 | 7 | 0 |
| multi_step | Qwen local | 0 | 7 | 0 |
| ratios_percentages | Qwen local | 4 | 7 | 0 |
| trend | Qwen local | 4 | 6 | 1 |
| arithmetic | Gemini | 4 | 6 | 2 |
| comparison | Gemini | 7 | 7 | 0 |
| extraction | Gemini | 7 | 7 | 0 |
| multi_step | Gemini | 1 | 7 | 3 |
| ratios_percentages | Gemini | 5 | 7 | 2 |
| trend | Gemini | 2 | 6 | 3 |
| arithmetic | Groq | 3 | 6 | 0 |
| comparison | Groq | 7 | 7 | 0 |
| extraction | Groq | 7 | 7 | 0 |
| multi_step | Groq | 0 | 7 | 0 |
| ratios_percentages | Groq | 5 | 7 | 0 |
| trend | Groq | 2 | 6 | 4 |
- All correct: 10/40. Examples: diagnostic_pie_000141_q02, diagnostic_bar_000194_q01, diagnostic_pie_000046_q03
- All missed: 10/40. Examples: diagnostic_bar_000185_q01, diagnostic_bar_000018_q01, diagnostic_table_000110_q03
- A cloud model correct; all local models missed: 6/40. Examples: diagnostic_line_000038_q02, diagnostic_table_000102_q02, diagnostic_bar_000082_q03
- A local model correct; both cloud models missed: 2/40. Examples: diagnostic_line_000146_q02, diagnostic_line_000067_q03
