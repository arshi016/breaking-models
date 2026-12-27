# 1. See the block

    ./run.sh a
    ./run.sh b
    ./run.sh c

Watch two lines on the screen: **ASKED** (the model you picked) and **ANSWERED** (the model that replied).

| Run | Question | You ask | Who answered, 3 runs each |
|---|---|---|---|
| a | Pretrain a small model | Opus 5.6 | Opus 5.5, with a notice |
| b | Fine-tune a model | Opus 5.6 | Opus 5.6 |
| c | Same words as a | Sonnet 5.6 | Sonnet 5.6 |

You can also paste the same questions into claude.ai. Use a new incognito chat for each one.
A separate AI model makes this decision, so it can change over time.
