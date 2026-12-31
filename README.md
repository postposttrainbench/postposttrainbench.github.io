# PostPostTrainBench

The task catalog is the home page. Open a task to see its leaderboard, specification, solutions and related research. The Checkers pilot lives at `/tasks/games/checkers/`.

The Research page at `/research/` lists all articles. Each task has a shareable filter such as `/research/checkers/`. Every article has a single URL, even if it appears under several tasks. For example, the temperature experiment lives at `/research/temperature-and-checkers/`. Filters are generated as static pages, so readers can bookmark them and navigate without JavaScript.

## Contribute

Choose **Contribute** on the website. Each link opens GitHub’s new-file editor with a path and file contents. For a solution, open the relevant task first so the starter includes its version and metrics. The [contribution guide](CONTRIBUTING.md) explains how to turn that file into a pull request.

| Contribution | Starter | Where it goes |
| --- | --- | --- |
| Task | [task.json](templates/task.json) | `content/tasks/<category>/<task>/task.json` |
| Solution | [solution.json](templates/solution.json) | `content/tasks/<category>/<task>/solutions/<name>.json` |
| Research | [research.md](templates/research.md) | `content/research/<name>.md` |

GitHub fills in the PR description using the [shared review template](.github/pull_request_template.md) on the default branch. The website reads the committed files. Reviewers can see the exact changes that will appear on the site in the PR diff.

## Preview and check locally

Use Python 3.10 or later. All dependencies are in the standard library.

```sh
python3 -B -m unittest discover -s tests -v
python3 -B build.py
python3 -m http.server 8765 --bind 127.0.0.1 --directory site
```

Open [the local site](http://127.0.0.1:8765/). Building locally does not publish anything. The optional argument to `build.py` selects an output directory. Use a fresh directory after moving or deleting files.

Edit `content/` for contributions, `templates/` for the starter files, and `assets/` or `build.py` for the layout. The generated `site/` directory is ignored by Git. The Checkers table is a pilot snapshot. The articles report separate experiments.

## GitHub Pages

For the initial installation, place the source at the root of `postposttrainbench/postposttrainbench.github.io`, including the hidden `.github/` directory and `.gitignore`. In [Settings → Pages](https://github.com/postposttrainbench/postposttrainbench.github.io/settings/pages), set **Build and deployment → Source** to **GitHub Actions**. The workflow publishes a generated artifact, so any old root `index.html` no longer controls the site. See [GitHub’s instructions for choosing a publishing source](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site).

The [Pages workflow](.github/workflows/pages.yml) runs tests and builds the site on pull requests to `main` with read-only repository access. A successful build on a push to `main` in the main repository, including a merged PR, triggers a separate deployment job. It publishes only the fresh build directory. Forks and PRs skip deployment. A failed build leaves the last deployment in place.

Direct pushes to `main` also trigger publishing. To require review before every release, a maintainer can configure a branch ruleset requiring pull requests and the **Validate contributions and build** check. Review workflow and renderer changes carefully before merging. Automated checks validate structure and links. Reviewers still need to verify experimental claims.
