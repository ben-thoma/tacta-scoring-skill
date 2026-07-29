---
name: tacta-scoring
description: Score an end-of-game photo of the card game Tacta by counting each player's visible colored dots, walking each color through its own verification image before revealing a final score table and the winner. Trigger this skill whenever the user invokes /tacta-scoring, says something like "score this Tacta game," "count the dots for Tacta," "who won Tacta," or uploads a photo of a finished Tacta card layout (a sprawl of overlapping black cards, each split into two triangular color halves with small numbers and dot clusters) and asks for a score, a winner, or a dot count. The only expected input is one photo of the final table layout — do not ask the user for anything else before starting. Also use this skill if the user asks about Tacta rules, how scoring works, or how many points a color has.
---

# Tacta Scoring

Scores a finished game of **Tacta** (The Op Games) from a single photo of the table by
detecting every visible dot of each player color and totaling them, per the official
rule: **one point per visible dot of your color; covered dots don't count.**

Full rules are in `references/tacta-rules.md` — read it if the user asks a rules question,
or if anything about the photo (e.g. how a card was legally placed) is unclear.

## Workflow

1. **Get the photo.** If the user hasn't attached one yet, ask for a single overhead photo
   of the final layout. Good lighting and minimal glare help; a slight angle is fine.

2. **Run the detector:**
   ```bash
   python3 scripts/score_tacta.py <path-to-photo> <output_dir>
   ```
   This writes one `tacta_<color>_dots.jpg` overlay per color actually found in the photo
   (only colors with at least one detected dot get an image — a 2-player game produces 2
   images, not 6), each with its dots circled, sequentially numbered, and a running total
   in a corner box. It also writes `tacta_summary.json` with counts and dot coordinates,
   and prints the counts plus a provisional winner to stdout.

3. **Verify one color at a time, before anyone learns the winner.** Go through the
   detected colors one at a time (any order). For each color:
   - Present *only that color's* overlay image (via present_files or equivalent).
   - Ask the player/team for that color to check it for mistakes — both:
     - a false positive (a circled "dot" that's actually a number badge, a card-outline
       curve, a background texture, or table edge — this **does** happen, don't skip
       this ask), and
     - a missed dot (a real visible dot that wasn't circled, usually a small/
       partially-cut one at a card edge, or one where lighting made it blend into the
       card color).
   - Do not show other colors' images, counts, or say anything about who's ahead while
     a color is still being verified. Each player should be able to confirm their own
     count without being influenced by anyone else's.

   This step is required, not optional — the detector is a heuristic and will
   occasionally mislabel something, and per Tacta's own rules the player to your right
   traditionally double-checks your dots anyway.

4. **Apply corrections and regenerate, per color, as you go.** If a player flags false
   positives, collect their approximate (x, y) pixel locations (eyeball it from the
   overlay — each dot's numbered label sits right next to it), write them to a small
   JSON file like `[[1733, 2806], [884, 4151]]`, and rerun:
   ```bash
   python3 scripts/score_tacta.py <path-to-photo> <output_dir> --exclude-file corrections.json
   ```
   This drops those points and renumbers cleanly — regenerate and re-show that color's
   image until the player confirms it. If a player says a real dot was missed, add it as
   a manual +1 for that color rather than fighting the CV pipeline to detect it — small
   or heavily-shadowed dots aren't worth it.

5. **Once every color is confirmed, reveal the results together:**

   a. A markdown table, colors sorted highest score first:

      | Color | Dots |
      |---|---|
      | Pink | 46 |
      | Blue | 44 |

   b. Determine the outcome per the rules (most visible dots wins; ties share the win):
      - **Single winner:** congratulate them, and use the image_search tool to find and
        show a short, fun celebration image/gif themed around their color (e.g. query
        something like "confetti celebration {color}" or "{color} party celebration").
        Keep the message upbeat and brief.
      - **Tie:** skip the celebration image — instead tell a short, lighthearted
        game/tie-related joke, since a tie means no one gets the celebratory win. Still
        clearly state the final table and that it's a tie.

## Notes and limitations

- The detector distinguishes solid white scoring dots from the small numbered badge
  circles by fill brightness (dots are uniformly bright; badges have a dark center behind
  the digit), and separates real card-colors from background using color saturation. It
  works well but is photo-specific — different lighting, table surfaces, or card printing
  runs can shift results, which is exactly why step 3 (human review) matters.
- Hue bands for all 6 official Tacta colors (red, orange, green, blue, purple, pink) are
  defined in `scripts/score_tacta.py` under `COLOR_BANDS`. Red/pink and blue/purple are
  the closest pairs and most likely to need a manual nudge if a game uses both members of
  either pair — if so, tighten the ranges based on a few confirmed sample dots from that
  photo before trusting the auto-classification.
- Only dots visible in the photo are ever counted — per the rules, a covered dot is
  intentionally erased by whichever card covers it, so this is the correct scoring
  behavior, not a limitation to fix.
