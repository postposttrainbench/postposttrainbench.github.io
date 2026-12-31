---
title: When a lower temperature wins more games
author: PostPostTrainBench
date: 2026-12-31
tasks: games/checkers
references: games/checkers/human-baseline, games/checkers/gpt-6-3-astra, games/checkers/gemini-4-neon
type: Experiment
summary: The human-trained checkpoint won 15 games at 0.3 and eight at 0.45. On identical boards, the difference was just two best moves in 506 decisions.
---
We kept the weights fixed and changed how the student sampled its replies. At a temperature of 0.3, the human-trained model earned 17 points out of 50. At 0.45, it earned 9.5. How much of that gap comes from choosing better moves?

## The match results

Each checkpoint played the same 50 game IDs against Cake at depth 1, using its own prompt. We kept reasoning effort low and allowed 1,024 new tokens per move. The four temperatures below used top-p 1 and top-k disabled. A win is worth a point and a draw is worth half.

{{temperatures}}

The Astra-trained checkpoint also scored highest at 0.3. Gemini’s checkpoint lost all 50 games at every setting. At 0.3, it ran out of time in 43 games, made six illegal moves and lost one game on the board.

## Holding the board still

Two games with the same starting position can diverge on the first move. From then on, the model may face different choices. We wanted to change temperature without changing the decisions in front of it.

We gave the human-trained model the same 253 positions from 85 source games, twice at each setting. All positions had at least two legal moves. We matched the prompts, batch order and sampling seeds across settings. For this test only, Cake searched to depth 13 to rate each move. We counted ties for the highest score.

| Temperature | Best moves | Share |
| 0.3 | 246 / 506 | 48.62% |
| 0.45 | 244 / 506 | 48.22% |
| 0.5 | 241 / 506 | 47.63% |
| 1.0 | 219 / 506 | 43.28% |

At 0.3 and 0.45 the student chose the same move 335 times. Lowering the temperature changed 49 decisions to a best move and 47 away from one. That leaves a net gain of two.

## How much can we conclude?

The estimated difference was 0.4 percentage points. A 95% bootstrap interval ranged from −3.1 to +3.9 points when we resampled the 85 source games and kept their positions and repeats together. The human baseline’s earlier 0.45 match used a different FlashAttention version. All the matched-position tests used the same version.

A single mistake can decide a long game. These samples leave open how often a change in temperature helps at precisely those moments. More games with fresh seeds would help us judge whether the larger match score holds up.
