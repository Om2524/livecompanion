# market_research_v1

## When to use

Use when the user wants to do market research, competitive analysis, or
build a research memo with AI tools.

Triggers on phrases like:
- "market research"
- "competitive analysis"
- "competitor research"
- "research the market for X"
- "find me info about the market"
- "research memo"

## Prerequisites

The user should have:
- A clear research question (we help them frame it if not)
- A target market or industry

## Success criteria

After completing this skill, the learner should be able to:
1. Frame a research question that is specific enough to research
2. Identify which sources to consult (search, AI, official reports)
3. Build a comparison table across competitors
4. Extract non-obvious insights from raw findings
5. Synthesize findings into a 1-page research memo

## Pipeline

Question framing → source discovery → competitor table → insight
extraction → synthesis memo

## Skill structure

- `entry_step`: `frame_question`
- 9 steps
- Mode sequence: ask → narration → demo → demo → demo → user_tries →
  feedback → narration → summarize