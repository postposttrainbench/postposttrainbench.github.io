# PostPostTrainBench

[Website](https://postposttrainbench.github.io/) · [Research](https://postposttrainbench.github.io/research/) · [About](https://postposttrainbench.github.io/about/) · [Contributing](CONTRIBUTING.md)

PostPostTrainBench explores how to teach open-weight models new skills while preserving their existing capabilities.

## Motivation

With open-source software, we can add a feature we need or keep one the original developers decide to remove. We’d like to have the same freedom with language models.

Open weights let us run a model ourselves and train it further. But if we have only a fraction of the compute and data used to train it, how much can we teach it?

## How it works

Each **task** specifies a skill we want to teach, an open-weight model that’s already been post-trained, a compute budget and an evaluation protocol.

A **solution** describes how the model was trained and what results it achieved. Solutions can be developed by human researchers, LLMs or a combination of both.

Our first task is to teach Muse Glimmer 1.5 to [play checkers](https://postposttrainbench.github.io/tasks/games/checkers/) with a budget of **8 H100 GPU-hours**. We count wins, draws and losses over 50 games against Cake at depth 1. We also compare the model’s math and instruction-following scores before and after training.

## Open problems

- **Retaining knowledge.** How can we minimize catastrophic forgetting when teaching a model a new skill?
- **Resource constraints.** How little compute and data do we need to teach a model a new skill?
- **Scalable approaches.** Can we develop training methods that work across tasks and improve as more compute becomes available?
- **Automating post-training.** Given the same task and compute budget, can an LLM train a model as well as a human researcher can?

## Contributing

You can propose a task, submit a solution or share an experiment through a pull request. We welcome write-ups of unsuccessful runs, too. Knowing what failed can save someone else a day of experiments.

See the [contribution guide](CONTRIBUTING.md) for templates and submission instructions.
