# The rewrite procedure

> Read before every rewrite: the four steps, the output shape and the edge cases.

## What the rewrite is for

Walls of text, buried structure and repeated content make a document hard to use, more so for a neurodivergent reader. The rewrite lowers that cost:

- Headings that name what each section holds, so a reader can scan them alone and find a section again.
- Structure from the top down: the overview first, then detail, so a reader can stop at the depth they need.
- No repeats: a repeated idea is merged once, and every sentence adds something.
- Format that follows the data: tables for comparisons, lists for sequences, prose for narrative.
- White space between sections.

## The four steps

### Step 1: ingest and audit

Read the source (a file or the chat) completely before writing anything. While reading, note:

1. Content inventory: the topics and ideas present.
2. Structural skeleton: any existing hierarchy (headings, sections, numbered items). Keep its intent even if you reshape it.
3. Redundancy map: content that appears more than once, in any form (exact duplicates, paraphrases, overlapping points). Step 3 merges it.
4. Data type of each chunk:
   - `comparison` becomes a table
   - `sequence/steps` becomes a numbered list
   - `properties/attributes` becomes a table or plain key and value lines
   - `options/choices` becomes a bullet list with brief descriptions
   - `narrative/explanation` stays prose, in short paragraphs (two to four sentences)
   - `reference data` becomes a table or a code block
   - `action items / tasks` becomes a checkbox list
5. Unclear spots: where the original is vague or ambiguous. You may expand these to make the existing idea clearer, never to add an idea or an opinion.

### Step 2: design the structure

Build the heading outline before writing content.

- H1 (`#`): the document title only, once.
- H2 (`##`): major sections.
- H3 (`###`): subsections within an H2.
- H4 (`####`): only when a subsection has real sub-parts. Never deeper: restructure instead.

Every heading is plain text in sentence case and names what its section holds ("How the three plans compare", never "Comparison" or "The decision, on one screen"). No emoji, arrow or symbol in a heading or a list item.

### Step 3: write the content

Work section by section through the outline:

1. Gather all the content for the section from the source; it may be scattered.
2. Merge redundant points into one clearer statement. If two paragraphs say the same thing differently, keep the better phrasing, not both.
3. Rewrite in plain, direct language: short sentences, active voice, no filler ("basically", "essentially", "it should be noted that").
4. Format by the data type tagged in Step 1:
   - Tables for comparisons, feature matrices, config options, or anything with two or more attributes across two or more items:
     ```
     | Feature | Free | Pro |
     |---------|------|-----|
     | Storage | 5GB  | 50GB |
     ```
   - Numbered lists for sequences, steps, ranked items, anything in order.
   - Bullet lists for unordered collections, one or two lines each. A bullet that needs a paragraph becomes its own subsection.
   - Checkbox lists for action items:
     ```
     - [ ] Set up the database
     - [ ] Configure auth
     ```
   - Code blocks for technical content: commands, config snippets, file paths, API calls, with the language named.
   - A blockquote for a warning or a tip, written as a sentence: `> This deletes all data. Back it up first.`
   - No bold labels at the start of a list item or a line ("**Speed:** ..."). Bold a word only where the reader would miss it otherwise, and rarely.
5. Check that nothing was added. Expanding for clarity is fine ("the API" becomes "the REST API endpoint at `/v1/users`" when the source implies it). A new point is not.

### Step 4: final pass

Before the output:

1. Repeats: read the whole draft. An idea that appears twice is merged or cut.
2. Headings: read the headings alone. If a reader does not get the whole picture from them, rename them.
3. Length: a prose paragraph over four sentences is split or turned into a list.
4. Consistency: the same format for the same kind of data throughout.
5. Writing: run bandit:humanize's hard rules and its check step (`references/process.md` there, in embedded mode) over the draft. They are the one home for the writing rules (dashes, emoji, bold labels, plain words, AI tells); this skill does not repeat them. Nothing added and nothing dropped still hold.

## Output

The output is always markdown. Deliver it as a `.md` file (inline for short input). If the user wants it kept as a note, hand the result to bandit:notes, which owns where and how notes are written. It looks for a note of that name first and never makes a second: one found is shown and changed only on the user's yes; an inbox note that is not this conversation's own draft is left alone and named (bandit:notes' inbox rule). A result too large for one note (the app's Notes refuses one over 200 KB) is split by section into related notes, never cut.

If the rewrite found gaps or open questions (the unclear spots from Step 1), list them in a short `## Open questions` section at the end and offer to run `/bandit:clarify` on them. Don't answer them yourself.

Shape:
```
# [The document's title, short and descriptive]

> One or two sentences on what the document covers and who it is for.

## Overview
[The summary: what to read if nothing else]

## [A heading naming what the section holds]
...

## [A heading naming what the section holds]
...
```

Every document starts with a title, a summary blockquote and an overview section. The rest follows the structure the content calls for.

## Edge cases

- Very short input (under five lines): format it, but don't force structure where there is none. A short note can stay short.
- Input that is already well structured: work on headings, repeats and format. Don't restructure for its own sake.
- Mixed languages: keep the original language.
- Code-heavy content: don't rewrite code. Structure the documentation around it; code blocks stay as they are.
- No clear topic grouping: group by affinity, the things useful to read together, and name each group plainly.
