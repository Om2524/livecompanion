# pitch_deck_investor

## When to use

Use when a user wants to create a pitch deck, investor deck, fundraising
presentation, or "deck for VCs." Triggers on phrases like:
- "pitch deck"
- "investor deck"
- "fundraising deck"
- "deck for VCs"
- "raise money" (followed by deck)
- "presentation for investors"

## Prerequisites

The user must have:
- A startup or product (even if early-stage)
- Some context about what the company does

If they don't, escalate to market_research_v1 first or ask clarifying
questions before starting.

## Success criteria

After completing this skill, the learner should be able to:
1. Explain why structure precedes visuals
2. Construct an RTCO prompt for a deck outline
3. Recognize and fix vague AI outputs
4. Refine a single slide's prompt independently
5. Apply the narrative-arc → slide-outline → visual-direction pipeline

## Failure modes

See `failure_modes.json` for the full list with recovery actions.

## Walkthrough

A complete walkthrough lives in `examples/good_session.md`. A common
mistake walkthrough lives in `examples/bad_session.md`.

## Skill structure

- `entry_step`: `diagnose_audience`
- 11 steps total
- Mode sequence: ask → narration → demo → demo → ask → demo → user_tries → feedback → narration → deliver → summarize