# Categories, story directions, and content limits

Category is resolved by the agent in Stage 0, not asked of the user. If the user names a category, use theirs.

The table below is format-agnostic. If the chosen format is `stickman`, `whiteboard`, or `comic`, it has no face, so the visual column must be carried by silhouette, posture, speed, distance, objects, and shadow.

## Categories

The `slug` column is the exact folder name used in `<format-slug>/<category-slug>/<title-slug>/...` under the user's current working directory. Never invent another spelling. The same category slugs live in `CATEGORIES` in `scripts/check_script.py`; run `python scripts/check_script.py --list-categories` for the live set, and pass `--category <slug>` to check a script's folder name.

| Category | slug | Typical length feel | Typical flow | Ending | Visual |
|---|---|---|---|---|---|
| Inspirational / religious | `inspirational` | wants 2-3 min or a series | one tested person, one decision | lesson affirmed, hope or warning | plain landscape, light, single object |
| Motivational | `motivational` | one punchy beat | one principle, a mini-story, a turn | challenge or reassurance | single figure, uphill path, dawn |
| Kids / bedtime | `kids` | one calm beat | simple goal, friendly helper, gentle obstacle | calm, safe, sleepy | big simple shapes, soft light, bed, moon |
| Horror | `horror` | one scare, fast | small oddity, a rule broken, tension, climax | not safe, or the terror continues | door, shadow, flickering light |
| Horror comedy | `horror-comedy` | one gag | serious setup, silly reaction, escalation | punchline, optional eerie twist | exaggerated recoil, prop gag |
| Comedy | `comedy` | one gag | normal setup, one absurd rule, escalation | punchline or reversal | deadpan figure, fast cuts |
| Slice of life | `slice-of-life` | one small moment | ordinary routine, small problem, honest choice | warm or bittersweet closure | room, food, phone, window |
| Mystery | `mystery` | one clue chain | question, clues one by one, one red herring | answer that re-colors earlier scenes | notes, objects, photographs |
| Thriller | `thriller` | one chase | threat established, options narrow, near miss | escape at a cost, or caught | chase, corridor, closing door |
| Sci-fi | `sci-fi` | one rule, one consequence | rule of the world stated, consequence, choice | logical sting, or the loop closes | interface, countdown, glitch |
| Fantasy | `fantasy` | one trial | rule of magic, test, price paid | victory with a cost, or a warning | sigil, forest, transformation |
| Folklore Nusantara | `folklore` | one visitation | local setting, taboo broken, visit | moral or curse | pocong/kuntilanak silhouette, village at night |
| World mythology | `mythology` | one myth beat | a god or mortal faces a fate, one choice | mythic lesson or tragedy | temple, storm, monster silhouette |
| Fable | `fable` | one lesson | animal or object problem, scheme fails, lesson | clear moral | animals as simple shapes |
| Drama | `drama` | one memory | routine, object triggers memory, confrontation | reconciliation or quiet loss | hands, close-up object, empty room |
| Action / survival | `action` | one escape | goal plus obstacle chain, resource runs out | survive at a cost, or fail on the last line | running, climbing, fire, flood |
| Satire | `satire` | one deadpan jab | familiar system, one rule inverted, absurd escalation | joke lands on the system, not a victim | queue, office, uniform, signage |
| Historical fiction | `historical` | needs a series | period detail, fictional person inside a real event | bittersweet or cautionary | tools, clothing, setting |
| History, real events | `history` | needs a series | real period, real institutions, documented decisions | how it ended, and what it cost | archive photo, map, ruin, document |
| Biography | `biography` | needs a series | public figure's turning point, obstacle, choice | legacy or unresolved cost | portrait silhouette, document, era prop |
| True crime | `true-crime` | needs a series | event, documented facts, investigation | justice, or an open question | timeline, map, evidence board |
| Romance light | `romance` | one meeting | meet, misunderstanding, one honest gesture | together, or gracefully apart | two silhouettes, distance, gift |
| Explainer | `explainer` | one idea | question, three steps of reasoning, payoff | answer that surprises | diagram, arrows, split screen |

Length is not fixed here. The **mode** (`references/modes.md`) caps each episode at 60 s (`short`) or 2400 s (`long`); the story sets its own total and the episode count follows. The "feel" column is a rough hint for how much room a category usually wants, not a limit. A `long` episode also stops at 5,688 words, the model's input budget.

## Offering direction in Stage 2

From the resolved category, offer 3-4 variants and mark one with ⭐:

1. Straight (the category's default flow above).
2. Twist (plant two clues, flip the meaning on the last line). Not for `kids`.
3. Blend (category plus a second one, e.g. mystery plus comedy).
4. Serialized / cliffhanger (stop right when something appears). Skip for `kids`.

Recommend point of view as part of the brief rather than asking ("I" for personal drama, horror, motivational; third person for fable, folklore, biography, explainer). The user overrides if they want. Narration is always Indonesian.

## Content limits

Universal, all categories:

- No real living people as characters without permission. Satire targets systems, not named individuals.
- No copyrighted characters, brands, or logos.
- No graphic gore, detailed wounds, or step-by-step methods of harm.
- No actionable instructions for weapons, drugs, or self-harm.
- True crime and real tragedy: change names of private people, no victim blame, no reenactment of a specific real death.
- Sensitive topics (mental illness, suicide, grief) written with care, never glorified.

Per category:

| Category | Extra limit |
|---|---|
| Inspirational / religious | no depiction of prophets or sacred figures; narrate the lesson, the era, or an unnamed believer's test. Never invent dialogue for a prophet or scripture. Attribute quotes clearly or paraphrase. Stay within widely accepted accounts; when unsure, keep it general. |
| Motivational | no false promises (wealth, cure, guaranteed results); no medical or financial advice |
| Kids / bedtime | no threat, no violence, no scary imagery, no cliffhanger; calm ending, simple words |
| Horror | atmosphere over gore; no self-harm spectacle |
| Horror comedy | the joke never lands on a real victim |
| Comedy | no punching down at protected groups |
| Slice of life | no real identifiable people or addresses |
| Mystery | no how-to for a real crime |
| Thriller | keep violence implied |
| Sci-fi | invented tech, no real-weapon blueprint |
| Fantasy | invented rules, do not present as real belief |
| Folklore Nusantara | respect local belief, never mock a religion or a real community |
| World mythology | use widely known versions; do not mock living religions |
| Fable | moral, not preaching hate |
| Drama | no graphic self-harm depiction |
| Action / survival | no realistic weapon or explosive instructions |
| Satire | target institutions, not the vulnerable |
| Historical fiction | label fiction; do not present invention as fact |
| History, real events | no invented dialogue or scenes for named figures; attribute claims to sources; mark disputed dates and numbers as disputed; no national glorification or blame |
| Biography | public figures only; no invented quotes; no defamation; note disputed facts |
| True crime | names of the accused handled carefully, presumption of innocence, no method detail, center the victims with dignity |
| Romance light | age-appropriate |
| Explainer | no false claims; say when a fact is uncertain |