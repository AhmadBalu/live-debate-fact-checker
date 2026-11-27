# Live Debate Fact-Checker — LaTeX paper

Source for the NLP course project paper:
**"Live Debate Fact-Checking with a Multi-Agent Orchestrator: A Design and Evaluation Protocol
for Bilingual, Speech-Native Claim Verification"**.

## Build

```bash
cd /root/NLP_Project/paper
rm -f main.aux main.bbl main.blg main.log main.out main.toc
pdflatex -interaction=nonstopmode main.tex   # pass 1: writes .aux, .toc
bibtex   main                                  # bibliography
pdflatex -interaction=nonstopmode main.tex   # pass 2: resolves page numbers
pdflatex -interaction=nonstopmode main.tex   # pass 3: settles cross-references
```

Four invocations total (one `pdflatex`, one `bibtex`, two `pdflatex`).
`latexmk` is not installed on this machine.

## Authors

Faisal Alkhalili, Ahmad Balubaid, Mohammed Fouad --- Effat University, NLP Course Project.

## Build state (verified)

| Check | Result |
|---|---|
| LaTeX errors (`^!`) | 0 |
| Undefined references | 0 |
| Undefined citations | 0 |
| Overfull hboxes | 3, all ≤ 6.6 pt (cosmetic) |
| Pages | 14 |
| Bibliography entries | 28, all cited, none orphaned |
| `latex_audit.py` | no ERROR-class finding other than the known `\cite`-has-no-`\bibitem` false positives (the script assumes a hand-written `thebibliography`; this document uses BibTeX) |
| Assignment coverage | Table 1 maps each of the six assignment requirements to the sections that address it |

The 19 words whose right edge extends ~2 pt past the text block are microtype's hanging
punctuation (every one ends in `.` or `,`), which is correct typography, not overflow.

## Files

| File | Purpose |
|---|---|
| `main.tex` | the entire document |
| `references.bib` | 28 entries, each verified against ACL Anthology, PMLR, the arXiv API, or Crossref |
| `acl.sty` | ACL style file (from the `research-paper-writing` skill template) |
| `acl_natbib.bst` | ACL bibliography style |
| `main.pdf` | compiled output |
| `preview/` | PNG renders of selected pages for layout checking |

## Template deviations

The `acl.sty` and `acl_natbib.bst` files are the unmodified ACL template files. The
deviations are all in `main.tex` and were forced by this machine's TeX Live installation
(TeX Live 2023/Debian) or by the content itself.

1. **`\usepackage{times}` is not loaded.** The ACL template's typewriter font
   (`inconsolata`) is not installed here, and the `times` family renders poorly at 11 pt.
   Latin Modern (the LaTeX default) is used instead. Restore when `inconsolata` becomes
   available.
2. **`siunitx` and `algorithm2e` are not installed**, so no `S`-column numeric alignment
   and no `algorithm2e` pseudocode environment are used. Table numbers are formatted by
   hand instead.
3. **No `\bibliographystyle` call in `main.tex`.** `acl.sty` sets
   `\bibliographystyle{acl_natbib}` internally (line 195); re-issuing it produces a
   duplicate `\bibstyle` in the `.aux` file and makes BibTeX abort with
   *"Illegal, another \bibstyle command"*.
4. **The ASCII-art pipeline diagram** of the Markdown draft is replaced by a TikZ figure
   (Figure 1) sized for the 219 pt column width. ASCII art does not survive at print scale.
5. **`\setlength{\tabcolsep}{4pt}`** (default 6 pt). The three two-column-spanning tables
   carry 4 columns, so the default costs `2 × 4 × 6 = 48 pt` of padding against a
   455.24 pt text block; at 4 pt the cost is 32 pt and the `p{}` width sums stay legal.
6. **Unicode is avoided in the source.** The Markdown draft used box-drawing characters
   (U+2500 family), `→`, `≥`, `≤`, `≈`, `κ`. These are either drawn in TikZ or written as
   LaTeX (`$\rightarrow$`, `$\geq$`, `$\kappa$`) so the file compiles under `pdflatex`
   without `newunicodechar` workarounds. LuaLaTeX was unavailable: `luaotfload` is missing
   from this installation, so `fontspec` cannot load any font.
7. **`array` is loaded** for the `>{\bfseries}r` column specifier in the
   requirement-correspondence table.
8. **`\label` placement inside `lstlisting`.** The `listings` package has no `label` key.
   The listing is wrapped in a `figure` float so that `\caption` and `\label` work
   normally.

## Conventions used in the paper

- **No first person.** The audit script flags `we`/`our`; the document uses "this paper",
  "the design", and passive constructions throughout.
- **Numeric status is explicit.** A value *reported* by prior work is cited to the work
  that reports it. A value this project *sets as a target* carries a dagger
  (`\tgt{...}` renders as `10$^\dagger$`). The dagger is explained in the abstract and in
  Appendix B. This matters because the document reports **no experimental results** — every
  performance threshold is a target, and conflating a target with a measurement would
  misrepresent the state of the work.
- **Every table and figure is referenced in the running text**, and every bibliography
  entry is cited at least once.
- Section and figure references use `\ref`; the numbers resolve to the `.aux` counters.

## Source of truth for the numbers

The `27` studies and their reported figures come from the review in
`../docs/research_paper.md` and `../docs/literature_review.md`. Two citation errors found
in the earlier Markdown draft were corrected here:

- The COLING 2018 paper *"Automated Fact Checking: Task Formulations, Methods and Future
  Directions"* is by **Thorne and Vlachos**, not "Wang et al." (verified via ACL Anthology
  `C18-1283`).
- *"Robust Speech Recognition via Large-Scale Weak Supervision"* is **ICML 2023** (PMLR
  volume 162), not 2022 (verified via PMLR `v202/radford23a`).
