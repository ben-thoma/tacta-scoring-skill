# tacta-scoring-skill

A Claude skill that scores an end-of-game photo of the card game **Tacta** (The Op Games).

Given one overhead photo of the finished table, it:
1. Detects every visible scoring dot per player color (computer vision — Hough circle
   detection filtered to solid dots, colors classified by hue).
2. Walks each color through its own verification image before revealing anything, so no
   player is influenced by another's count.
3. Produces a final results table.
4. Shows a celebration image for the winning color, or tells a joke on a tie.

## Usage
Install the skill, then in a conversation with Claude say `/tacta-scoring` or "score this
Tacta game" and attach a photo of the finished layout.

## Contents
- `SKILL.md` — the skill definition and workflow Claude follows.
- `scripts/score_tacta.py` — the standalone dot-detection/scoring script (also runnable on
  its own: `python3 scripts/score_tacta.py <photo> <output_dir>`).
- `references/tacta-rules.md` — full official Tacta rules, sourced from Geeky Hobbies.

## Limitations
This is a heuristic CV pipeline tuned on a couple of real photos, not a certified-perfect
detector — see the "Notes and limitations" section in `SKILL.md`. That's exactly why the
verification step exists in the workflow.
