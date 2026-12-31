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

Copy [solution.json](templates/solution.json) to `content/tasks/<category>/<task>/solutions/<name>.json`. Match `task_version`, the result keys and the retention keys to the parent task. The website prepares those fields automatically. Identify the teacher and contributor, explain the training method, report the actual compute used, and document the expected input, decoding settings and limits. Include public reproduction steps and evaluation evidence. Code and checkpoint links are optional.

Use numbers for scores. Checkers needs nonnegative integer W/D/L counts totaling 50. For example, the following numbers illustrate the file format.

```json
{
  "result": {"W": 9, "D": 3, "L": 38},
  "retained": {"GSM8K": 99.1, "IFEval": 100.2}
}
```

Each retention value is a percentage of the original student’s score on the same evaluation. Use `100` for an unchanged score. Leave all values of a group as `null` if it is unverified. A solution without a result appears under **Solutions** and stays off the leaderboard. Unknown retention appears as a dash. Record runs using alternative prompts or protocols in Research.

## Submit research

Copy [research.md](templates/research.md) to `content/research/<name>.md`. Use a UTF-8 file and keep the metadata between the two `---` lines. Put the title, author, date, article type and summary on separate lines. Check the publication date and use `YYYY-MM-DD`.

- Use `tasks` for comma-separated task paths such as `games/checkers`. The article appears under each task’s research filter and once in **All**. Remove the line to list a standalone article only in **All**.
- Article filenames and task folders share the `/research/<name>/` URL space. Choose a distinct filename for your article. If two tasks have the same folder name, set a unique `research_slug` in the new task’s JSON.
- To link specific solutions, add a line such as `references: games/checkers/human-baseline`. Separate multiple references with commas and include each parent task in `tasks`.
- Separate paragraphs with blank lines. The renderer supports `##` headings, HTTPS links in Markdown and pipe tables. It escapes raw HTML.
- Include the question, method, results, limitations and evidence. Distinguish exploratory findings from leaderboard scores.

For an optional local preview, follow the [build instructions](README.md#preview-and-check-locally). Commit the source files only.
