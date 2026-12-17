# ReviewPreparation

A repository for automating sprint review preparation using GitHub Copilot CLI and the Skyline API.

## What it does

Given a list of task IDs, Copilot fetches the tasks from the Skyline API and generates an `index.html` file containing one slide-like section per product, ready for copy-paste into PowerPoint.

Each table includes: Task (linked), RN (linked), Title, Customer, Main Release, Feature Release, SLA, State, Developer, and Project.

Tables are sorted alphabetically by product, then by state: Completed → Ready To Deploy → Quality Assurance → Code Review → In Progress.

## Prerequisites

- [GitHub Copilot CLI](https://docs.github.com/copilot/concepts/agents/about-copilot-cli) installed and authenticated
- Python 3 available on your PATH
- The `skylineAPI` MCP server configured in Copilot CLI

## Usage

1. Open this repository in GitHub Copilot CLI:
   ```
   copilot
   ```

2. Ask Copilot to prepare the sprint review and provide your task IDs:
   ```
   prepare sprint review

   123456, 123457, 123458, ...
   ```

3. Copilot will fetch the tasks and generate `index.html` in the repo root.

4. Open `index.html` in a browser and copy the slide(s) into PowerPoint.

> `index.html` is git-ignored and never committed.

To create a PowerPoint copy from a starter deck, use the generated task JSON
with `scripts/create_sprint_review_deck.py`. Name the output deck using
`SprintReview_YYYY_MM_DD.pptx` based on the review date (for example,
`SprintReview_2027_02_05.pptx` for 5 February 2027). The deck generator
updates the title-slide review date, fills Developer from `Developer.Name`
with an `Assignee.Name` fallback, maps Internal CI/CD to its dedicated slide,
and sends every unmapped product to Others.

## How the Product column is derived

| Condition | Product value |
|---|---|
| `Project` is `SLC-SE-DataMiner Solutions-IDP` | `IDP` |
| `Project` starts with `R&D ` | remainder after `R&D ` |
| First label starting with `R&D ` | remainder after `R&D ` |
| None of the above | *(empty)* |

## Files

| File | Description |
|---|---|
| `scripts/generate_sprint_review.py` | Reads Skyline API JSON from stdin, writes `index.html` |
| `scripts/create_sprint_review_deck.py` | Copies a starter deck and populates the Product Review slides |
| `scripts/generate_sprint_planning.py` | Reads Skyline API JSON from stdin, writes `sprint-planning.html` (top 15 backlog tasks) |
| `.github/copilot-instructions.md` | Instructions that guide Copilot's behaviour in this repo |

## Sprint Planning Workflow

Ask Copilot to prepare the sprint planning meeting. It fetches backlog tasks assigned to a fixed user ID, filters them (status `To Be Scheduled` + allowed labels), sorts by `BusinessValue` descending, and writes the top 15 to `sprint-planning.html` as a table with Task, Link, Title, State, Dev estimate, QA estimate, and Release/Customer/SLA columns.

> `sprint-planning.html` is git-ignored and never committed.
