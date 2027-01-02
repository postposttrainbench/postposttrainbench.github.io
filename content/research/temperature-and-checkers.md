---
title: Why did randomness help in checkers?
author: PostPostTrainBench
date: 2027-01-01
tasks: games/checkers
references: games/checkers/human-baseline, games/checkers/gpt-6-3-astra
type: Experiment
summary: Two Glimmer checkpoints scored higher at temperature 0.1 than with greedy decoding. We tested whether the difference came from the opening.
---
We compared two Glimmer 1.5 checkpoints against [Cake](https://github.com/martinfierz/cake), a checkers engine, at temperatures from 0 to 1. **Our reference checkpoint and the one trained with Astra’s recipe both scored higher at 0.1 than with greedy decoding (T = 0).** But why?

{{temperatures}}

*A win earns one point and a draw half a point. Open markers show one 50-game run. Filled markers show the average of five runs. Bars show approximate 95% confidence intervals where scores varied.*

We kept each checkpoint’s original gameplay prompt fixed as we varied the temperature. The [checkers leaderboard](https://postposttrainbench.github.io/tasks/games/checkers/#leaderboard) reports the first run at T = 0.3. The chart averages all five runs at that temperature.

In each run, Glimmer plays 25 games as Red and 25 as White against Cake at depth 1. Every game starts from the standard board.

Cake uses a different random seed in each game to break ties between its best moves. Even so, at T = 0 the reference checkpoint always played the same opening for each color. It lost all 50 games.

To see how much the opening mattered, we let Glimmer play its first ten turns at 0.1 and finish the game with greedy decoding. It won **18 of 150 games**. When we waited until turn 11 to raise the temperature, it won **2 of 150**.

## White’s third move

In all 25 games as White at T = 0, Glimmer left a corner open on move three. A few turns later, Cake jumped three pieces and landed in that corner.

At T = 0.1, Glimmer sometimes kept the corner covered. Cake rated both moves equally, so we looked at what Glimmer did next.

{{white-opening}}

*We sampled Glimmer’s next move 128 times per position at T = 0.1. The percentages show how often that move allowed a triple jump.*

By sampling on move three, Glimmer could avoid a trap it rarely escaped on move four.

## Playing from 157 openings

In a match of 50 games, we’d tested the same decision 25 times. To see how much of sampling’s advantage depended on that starting position, we had each checkpoint play both sides of 157 openings that Cake judged roughly even.

*Extra points per 50 games at T = 0.1 compared with greedy decoding*

| Checkpoint | Standard start | 157 openings (95% CI) |
| --- | ---: | ---: |
| Reference | +12.7 | +2.7 (+0.4 to +4.9) |
| GPT-6.3 Astra | +7.4 | −0.3 (−2.3 to +1.6) |

With varied openings, both checkpoints gained 11.6 points per 50 games at T = 0. Sampling’s lead shrank by **79%** for the reference checkpoint. For Astra, the two settings were too close to call.
