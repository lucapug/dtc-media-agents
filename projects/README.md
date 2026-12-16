# Capstone project

Build a project that generates images, audio or video on Nebius Serverless AI. Publish the code and document what you built so someone else can review it.

## Choose a track

- [Standard](#standard-requirements): Build a working media generation system that applies the course modules.
- [Research](#research-requirements): Run an experiment to answer a question about media generation.

The [project ideas](ideas.md) can help you choose a problem for either track. Use the [optional proposal template](proposal-template.md) to sketch your idea or ask for feedback in Slack. You can change your idea as you work. The platform collects your finished capstone.

## Standard requirements

- Build a multimodal agent with at least two tools and at least two GPU media models.
- Run the GPU workload on Nebius Serverless AI. Use asynchronous jobs with IDs and saved state. Show that you can interrupt a run and resume without repeating finished work.
- Process a batch of 100 input records for images and audio or 10 for video. Store the generated media in object storage.
- Evaluate quality against human-labelled examples. Compare your judge with those labels and report a baseline.
- Trace each run and report its success rate, p95 time per asset and cost per accepted asset. Set a service level objective (SLO) and check whether your run meets it.
- Document how to call the model APIs and connect to object storage.
- Publish the source code under the MIT licence.


## Research requirements

Use media generation to answer a focused question. For example, can you reduce the cost of making a product video while keeping the product recognisable?

- State the question and your hypothesis. Explain what you would change based on the result.
- Pick a baseline and one change to test. Run both on the same inputs and explain any differences you could not control.
- Generate at least one type of media on Nebius Serverless AI. Explain why your sample is large and varied enough to test the hypothesis. Include sample outputs from both runs.
- Define how you judge quality before comparing the runs. Report quality and at least one measure of cost, latency or GPU memory.
- Publish your code, input data or a reproducible sample, run instructions and results. Explain what you learned, what remains uncertain and what you would do next.

Research does not require the Standard agent architecture, two GPU models, or the Standard batch size. Use those elements if they help answer your question. An experiment can earn full points even when the change makes no improvement.

## Peer review

Choose one submission attempt on the course platform and submit your public GitHub repository and the commit you want reviewed. State your track in your repository README and point reviewers to the run instructions and evidence.

After the submission deadline, the platform assigns you three other projects to review. Open each submitted commit, use the [project evaluation criteria](#project-evaluation-criteria) for its track, and write feedback that explains your scores. Other participants review your project in the same way. Complete your reviews by the deadline for the attempt you chose.

Complete your assigned reviews and earn the minimum total project score to pass. The live scoring form currently shows the Standard criteria. The Research criteria below describe how to assess that track.

## Submission dates

| Attempt | Submit by | Review three projects by |
| --- | --- | --- |
| [Attempt 0](https://datatalks.club/courses/production-ai-agents-generative-media/2026/project/capstone0) | 7 Jan 2027 | 12 Jan 2027 |
| [Attempt 1](https://datatalks.club/courses/production-ai-agents-generative-media/2026/project/project-attempt-1) | 15 Jan 2027 | 22 Jan 2027 |
| [Attempt 2](https://datatalks.club/courses/production-ai-agents-generative-media/2026/project/project-attempt-2) | 29 Jan 2027 | 5 Feb 2027 |

All deadlines are at 23:59:59 UTC.

## Project evaluation criteria

Focus on the criteria that best fit your project. What counts is the total score for your track. We will set the minimum score for a certificate after reviewing how scores are distributed across peer-reviewed projects. We expect well-executed projects with an interesting problem or research question to meet that threshold.

- [Standard evaluation criteria](#standard-evaluation-criteria)
- [Research evaluation criteria](#research-evaluation-criteria)
- [Presentation and learning in public](#presentation-and-learning-in-public)

### Standard evaluation criteria

Reviewers score 11 criteria from 0 to 2, up to 22 points. You should use at least 2 our of 3 media types.

#### Problem description

* 0: Problem is not described
* 1: Problem is described but shortly or not clearly
* 2: Problem is well described and it's clear what the problem the project solves

#### End-to-End System on Nebius Serverless AI

* 0: There is no working end-to-end system that takes records in and produces media out on Nebius Serverless AI.
* 1: A working pipeline runs on Nebius Serverless AI, but the batch is incomplete (fewer records than required, or only part of the path works).
* 2: A production multimodal system runs on Nebius Serverless AI: records in, media out, and a batch of 100 image and audio records, or 10 video records.

#### Agent

* 0: There is no agent, or only a single blocking script with no tools.
* 1: There is an agent, but it has fewer than two tools, or it does not orchestrate GPU work.
* 2: An agent with at least two tools orchestrates long-running GPU jobs, with job IDs and persisted state, not only blocking calls.

#### Image generation

* 0: The project uses no GPU image model.
* 1: The project uses a GPU image model, but the run has no generated images in object storage.
* 2: The project uses a GPU image model to generate images for the run and saves them in object storage.

#### Audio generation

* 0: The project uses no GPU audio model.
* 1: The project uses a GPU audio model, but the run has no generated audio in object storage.
* 2: The project uses a GPU audio model to generate audio for the run and saves it in object storage.

#### Video generation

* 0: The project uses no GPU video model.
* 1: The project uses a GPU video model, but the run has no generated videos in object storage.
* 2: The project uses a GPU video model to generate videos for the run and saves them in object storage.

#### Cost

* 0: There is no cost report.
* 1: A cost figure is present, but it has no per-asset or per-request breakdown.
* 2: A cost report explains the cost per asset or per request.

#### Reliability

* 0: Failures and interruptions are not handled.
* 1: There is some retry or error handling, but a killed run cannot resume without redoing finished work.
* 2: A killed run resumes without redoing finished work.

#### Observability

* 0: There are no traces, metrics or logs.
* 1: Some logs or metrics exist, but there is no per-request trace.
* 2: Each request has a trace that answers why this cost and why this long, plus metrics, logs and a dashboard.

#### Reproducibility

* 0: The run cannot be repeated from the repository.
* 1: The code is public, but versions, prompts or inputs are not pinned enough to replay the run.
* 2: The public MIT repository includes pinned versions, inputs, and instructions to reproduce the run, including how to configure the model API and object storage.

#### Presentation

See [Presentation and learning in public](#presentation-and-learning-in-public) for the 0, 1 and 2 point descriptions.

## Research evaluation criteria

Use this scale for the experiment. The first five criteria each award 0 points for missing evidence, 2 for partial evidence and 4 for the evidence described below. Presentation is scored from 0 to 2. The maximum for the track is 22 points.

| Criterion | What earns 4 points |
| --- | --- |
| Question and hypothesis | You state a testable hypothesis and explain the practical decision it informs. |
| Baseline and comparison | Both runs use the same inputs. You isolate the change you want to test and explain any confounding differences. |
| Executed experiment | You show the runs and example media outputs from both. You explain how you chose the sample. |
| Measurements | You report quality and at least one measure of cost, latency or GPU memory. Your results show how each run performed. |
| Reproducibility and conclusions | Your public repository has the inputs or a reproducible sample, pinned settings and run instructions. Your conclusions follow from the evidence and explain its limits. |

See [Presentation and learning in public](#presentation-and-learning-in-public) for the Presentation score.

## Presentation and learning in public

Presentation scores how you share your project publicly. Include links to your blog post and social post in your submission so reviewers can find them.

- 0 points: You haven't published a post or write-up about the project.
- 1 point: You published a post about the project on social media.
- 2 points: You published a detailed blog post about the project and shared a link to it on social media.

In the blog post, explain the problem or research question, how you built or tested the system, what it produced, and what you learned. Include sample media or screenshots and link to the project repository. Reviewers should be able to open the blog post and the social post.
