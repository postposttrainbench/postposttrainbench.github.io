---
title: Why did randomness help in checkers?
author: PostPostTrainBench
date: 2027-01-01
tasks: games/checkers
references: games/checkers/human-baseline, games/checkers/gpt-6-3-astra
type: Experiment
summary: Two Glimmer checkpoints scored higher at temperature 0.1 than with greedy decoding. We tested whether the difference came from the opening.
---
We tested two Glimmer 1.5 checkpoints against [Cake](https://github.com/martinfierz/cake), a checkers engine, at temperatures from 0 to 1. [Solution #001][human] used our training recipe. [Solution #003][astra] used a recipe designed by GPT-6.3 Astra.

**Both checkpoints scored higher at 0.1 than with greedy decoding (T = 0).** But why?

{{temperatures}}

*A win earns one point and a draw half a point. Open markers show one 50-game run. Filled markers show the average of five runs. Bars show approximate 95% confidence intervals where scores varied.*

## Two positions in 50 games

Every game started from the standard position. Although Cake randomly breaks ties between its best moves, we found that at T = 0, each checkpoint faced just two distinct board positions at the start of its 11th turn. One as Red and one as White.

At T = 0.1, [Solution #001][human] reached between 38 and 43 distinct positions per 50 games. [Solution #003][astra] reached between 16 and 20.

Could it be that both checkpoints were simply playing the same bad openings over and over again?

To test this, we let [Solution #001][human] play its first ten turns at 0.1 and finish the game with greedy decoding. It won **18 of 150 games**. When we waited until turn 11 to raise the temperature, it won **2 of 150**.

## An example from White’s third move

In all 25 games as White at T = 0, [Solution #001][human] left a corner open on move three. A few turns later, Cake jumped three pieces and landed in that corner.

At T = 0.1, it sometimes kept the corner covered. Cake rated both moves equally, so we looked at what the model did next.

{{white-opening}}

*For each position, we sampled 128 moves from [Solution #001][human] at T = 0.1. The percentages show how often the move allowed a triple jump.*

[Solution #003][astra] made the same third move in all 25 greedy games as White. It played a different fourth move, avoided the triple jump every time and still lost all 25 games.

## Playing from 157 openings

If sampling helped primarily because it allowed the models to escape their usual openings, what would happen if we varied the openings ourselves?

We had each checkpoint play both sides of 157 openings that Cake judged roughly even.

*Extra points per 50 games at T = 0.1 compared with greedy decoding*

| Checkpoint | Standard start | 157 openings (95% CI) |
| --- | ---: | ---: |
| [Solution #001][human] | +12.7 | +2.7 (+0.4 to +4.9) |
| [Solution #003][astra] | +7.4 | −0.3 (−2.3 to +1.6) |

With varied openings, both checkpoints gained 11.6 points per 50 games at T = 0. Sampling’s lead shrank by **79%** for [Solution #001][human]. For [Solution #003][astra], the two settings were too close to call.

[human]: https://postposttrainbench.github.io/tasks/games/checkers/solutions/human-baseline.html
[astra]: https://postposttrainbench.github.io/tasks/games/checkers/solutions/gpt-6-3-astra.html
