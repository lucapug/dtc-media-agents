Build a project that generates media on Nebius Serverless AI. Choose Standard to build a working system using the course modules, or Research to answer a question through an experiment.

Explore the [project ideas](https://github.com/DataTalksClub/production-ai-agents-for-media-generation/blob/main/projects/ideas.md). The [proposal template](https://github.com/DataTalksClub/production-ai-agents-for-media-generation/blob/main/projects/proposal-template.md) is optional. You submit your finished project on the course platform.

## Standard requirements

- A multimodal agent with at least two tools and two GPU media models.
- Asynchronous GPU jobs with IDs and saved state. Show that an interrupted run resumes without repeating finished work.
- A batch of 100 input records for images and audio or 10 for video. Store the generated media in object storage.
- An evaluation against human-labelled examples. Compare your judge's verdicts with those labels and report a quality baseline.
- A trace per input and a report on success rate, p95 time per asset, and cost per accepted asset. Set a service level objective (SLO) and check whether the run meets it.
- Public source code under the MIT licence. Show how to configure the model API and the object store. The course examples use an OpenAI-compatible API for LLM calls and an S3-compatible API for object storage.

An input record is one item you process, such as a product that needs an ad. A record could include a product ID, its name, a photo URL and a brief. Put the inputs in a CSV or JSONL file with a unique ID per item. Include a sample that reviewers can run.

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

After the submission deadline, the platform assigns you three other projects to review. Open each submitted commit, use the [Standard evaluation criteria](https://datatalks.club/courses/production-ai-agents-generative-media/2026/project-criteria) or the [Research evaluation criteria](#research-evaluation-criteria) for its track, and write feedback that explains your scores. Other participants review your project in the same way. Complete your reviews by the deadline for the attempt you chose.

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

See the [Standard evaluation criteria](https://datatalks.club/courses/production-ai-agents-generative-media/2026/project-criteria) or the [Research evaluation criteria](#research-evaluation-criteria). Both tracks use the same [Presentation criterion](#presentation-and-learning-in-public).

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
