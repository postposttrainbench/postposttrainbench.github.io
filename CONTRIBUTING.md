# Contributing to PostPostTrainBench

## Open a pull request

1. Open **Contribute** on the site and choose a task, solution or research article. Start from the relevant task page for a solution. GitHub opens an editable starter file.
2. Sign in and fork the repository if GitHub prompts you. If sign-in clears the editor, reopen the link or copy the matching [starter file](templates/) and use the path below.
3. Rename `my-task`, `my-solution` or `my-article` to a short, unique name using lowercase letters, digits and hyphens. Keep the extension. For a task, rename the parent folder and keep the filename `task.json`.
4. Replace the prompts in angle brackets. Use public HTTPS links. Keep credentials, private prompts, internal hostnames and unpublished weights out of the submission.
5. Commit to a new branch in your fork or the repository. Choose **Propose changes** or **Create pull request**, target `main`, and fill in the review checklist. Link supporting evidence and flag any differences from the task protocol.
6. Review the build checks. Further commits on the same branch update the PR. After a maintainer merges it, GitHub Actions rebuilds the site and publishes the contribution if validation succeeds.

## Propose a task

Copy [task.json](templates/task.json) to `content/tasks/<category>/<task>/task.json`. For example, a new Games task could use `content/tasks/games/othello/task.json`. For a new category, change the folder and the display value in `category`.

Describe the exact starting checkpoint, training budget, evaluation protocol, failure cases and scoring. List the primary metrics in display order. Explain how to measure general capabilities before and after training. Each metric list needs distinct names. Use a string for the version, such as `"0.1"`. The optional `url` links to evaluation code. See [Checkers](content/tasks/games/checkers/task.json) for an example with a baseline and detailed protocol.

## Submit a solution

Choose **Submit a solution** on a task page or copy [solution.md](templates/solution.md) to `content/tasks/<category>/<task>/solutions/<name>.md`. Each submission is one Markdown file.

The website fills in the next available number for this task, its version and the metric names. Keep the metadata between the two `---` lines. Use a single line per field.

- Give credit in `author`. The `title` is optional and can repeat. A blank title displays as **Solution #004** for number 4.
- An optional `subtitle` can credit the recipe designer or describe the method in the leaderboard and solution list.
- Each task has its own sequence of numbers. If another submission takes your number before merge, use the next available positive integer. Keep the number and filename when revising a published solution. Use a new file and number for a different run, even if the same model developed both.
- Report the hardware and actual training time in `compute`. If unknown, leave it blank and explain the gap in the write-up.
- Use a JSON object for each group of scores. Checkers needs nonnegative integer W/D/L counts totaling 50. These example lines illustrate the format.

```text
result: {"W": 9, "D": 3, "L": 38}
retained: {"GSM8K": 99.1, "IFEval": 100.2}
```

Each retention value is a percentage of the original student’s score on the same evaluation. Use `100` for an unchanged score. Leave all values of a group as `null` if it is unverified. A solution without a result appears under **Solutions** and stays off the leaderboard. Unknown retention appears as a dash.

Write the rest in Markdown. Use as much space as needed and organize the sections to suit your work. Explain who contributed, how any LLMs were prompted, the training stages, data, settings and limitations. Include public reproduction steps and evaluation evidence. Code and checkpoint links are optional. Headings, lists, tables, fenced code, HTTPS links and images are supported. Raw HTML is escaped.

If an agent ran the experiment, you can include its assignment in a fenced code block labeled `prompt`. For Checkers, a separate `gameplay` block can show the exact messages Glimmer received for its first move as Red. Remove private details before sharing either prompt.

For the Checkers leaderboard, use the submitted checkpoint’s original gameplay instructions and board format throughout the match. Describe that template in the write-up. Sample at T = 0.3 with top-p 1, top-k disabled, low reasoning effort and a limit of 1,024 new tokens per move. Report the first 50 games against Cake at depth 1, 25 per color, including forfeits. Follow the [full protocol](content/tasks/games/checkers/task.json) for inputs, timeouts and draws. Report repeat runs, prompt changes or other decoding settings in Research.

<details>
<summary>Reproduce the 50 Checkers game seeds</summary>

The first match uses seed `202612291702`. Give each game its own Python `random.Random` instance. On each Cake turn, use its `choice` method on the sorted list of best moves in algebraic notation. The color below is Glimmer’s.

```python
import hashlib
import json
import random

def seed(*parts):
    data = json.dumps(parts, separators=(",", ":")).encode()
    digest = hashlib.blake2b(data, digest_size=8).digest()
    return int.from_bytes(digest, "little") & ((1 << 63) - 1)

root = 202612291702
games = {(color, i): seed(root, 1, color, i)
         for color in (0, 1)  # Red, White
         for i in range(25)}
cake_rng = {game: random.Random(key) for game, key in games.items()}
```

For model sampling, the original evaluator sorted the active games by game seed each round and batched up to 64 requests or 49,152 padded input tokens. It seeded each batch with `seed(root, round_index, ordered_game_seeds)`, starting at round zero. The same seeds can produce different moves when batch membership or inference software changes.

</details>

## Submit research

Copy [research.md](templates/research.md) to `content/research/<name>.md`. Use a UTF-8 file and keep the metadata between the two `---` lines. Put the title, author, date, article type and summary on separate lines. Check the publication date and use `YYYY-MM-DD`.

- Use `tasks` for comma-separated task paths such as `games/checkers`. The article appears under each task’s research filter and once in **All**. Remove the line to list a standalone article only in **All**.
- Article filenames and task folders share the `/research/<name>/` URL space. Choose a distinct filename for your article. If two tasks have the same folder name, set a unique `research_slug` in the new task’s JSON.
- To link specific solutions, add a line such as `references: games/checkers/human-baseline`. Separate multiple references with commas and include each parent task in `tasks`.
- Use the same Markdown as a solution write-up. Include a header separator in tables.
- Include the question, method, results, limitations and evidence. Distinguish exploratory findings from leaderboard scores.

Commit the source files only.
