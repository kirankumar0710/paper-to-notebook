# Property-based testing

An example test checks inputs someone thought of. A property test states a
rule ("no kept package spec contains shell syntax") and lets the library
generate hundreds of inputs to break it. When one does, the library
shrinks it to the smallest failing input and saves it, so the next run
tries it first. Tools: Hypothesis (Python), fast-check (JS/TS).

## Where it pays off

Anything that decides whether untrusted input is safe: header and URL
parsing, host allow-lists, path checks, ID parsers, package or file-name
filters, escaping, masking of secrets. These fail on inputs nobody
writes by hand: spaces inside a host, `http://[`, `..` segments, Unicode
look-alikes, IPython `$var` and `{expr}` expansion.

## Kinds of rule that work

- **Safe output:** whatever goes in, what comes out obeys the invariant.
  "A kept spec contains none of `; & | $ { } ` ' "` or whitespace."
- **Refuse or valid:** every input is either rejected cleanly (the
  documented error, never a crash) or parsed to something that matches
  the format. Crashes on malformed input are a common find.
- **Round trip / equivalence:** every form of a valid value gives the same
  result (`1706.03762`, `arXiv:1706.03762`, `https://arxiv.org/abs/…`).
- **Exact structure:** `shlex.split(install_line) == ["!pip", "install",
  "-q", *specs]`: no extra tokens, whatever the specs were.
- **Model check:** the function agrees with a simpler statement of the
  rule (`verify_allowed(c, h) == (c in LOCAL and h)`).
- **Never X:** saving never overwrites; a masked key shows at most 8
  characters; a resolved include path stays inside the static folder.

## Strategies

Bias generated text toward the characters that matter: mix a sampled set
of metacharacters with arbitrary Unicode. Generate structured values from
a regex (`from_regex(r"\d{4}\.\d{4,5}(v\d)?", fullmatch=True)`) for the
valid side, and build look-alikes from them (`arxiv.org.{host}`,
`arxiv.org@{host}`). Use `assume()` sparingly; prefer generating valid
data directly.

## Settings

No per-example deadline (busy CI runners make timing flaky); about 200
examples per test; keep the example database folder git-ignored. Mark the
tests `property` (and `security` when the rule is a defence).

## When it finds something

Fix the code, then add the shrunk input as an example test with a comment
("found by a property test"), so the case stays covered even if the
database is cleared.
