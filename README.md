# Volksbuch

A CLI tool for generating chapbooks: small books that you print at home, fold and
staple.

Give it a story or some poems in Markdown, AsciiDoc or
[HTMLBook](https://oreillymedia.github.io/HTMLBook/), and it makes a PDF to read on a
screen, or one arranged for printing two-sided. It comes with a default style, and
you can change it with your own CSS.

According to [wikipedia](https://en.wikipedia.org/wiki/Chapbook):

> Chapbook is first attested in English in 1824, and seemingly derives from chapman, the word for the itinerant salesmen who would sell such books. The first element of chapman comes in turn from Old English cēap 'barter', 'business', 'dealing', from which the modern adjective cheap was ultimately derived.
>
>Chapbooks correspond to Portuguese Cordel literature, and to French bibliothèque bleue 'blue library' literature, because they were often wrapped in cheap blue paper that was usually reserved as a wrapping for sugar. Chapbooks are called Volksbuch 'people's book' in German, and as pliegos sueltos 'loose sheets' in Spanish, with the latter name referring to their method of assembly. Lubok books are the Russian equivalent.

Found a problem, or have an idea? Please
[open an issue](https://github.com/delfanbaum/volksbuch/issues).

## Installation

You need Python 3.11 or later, [uv](https://docs.astral.sh/uv/getting-started/installation/),
and Pango, which lays out the text.

1. Install Pango:
   - macOS, with [Homebrew](https://brew.sh): `brew install pango`
   - Debian or Ubuntu: `sudo apt install libpango-1.0-0 libpangoft2-1.0-0`
   - Windows and other systems: follow
     [WeasyPrint's instructions](https://doc.courtbouillon.org/weasyprint/stable/first_steps.html).
     Volksbuch has not been tested on Windows.
2. Install Volksbuch:

   ```console
   $ uv tool install volksbuch
   ```

3. Check that it works: `volksbuch --help`

## Your first chapbook

Save this as `weather.md`:

````markdown
---
title: Small Weather
author: A. Poet
doctype: book
---

# Morning

```verse
The rain came in
    on its hands and knees
```

# Evening

```verse
and left by the window,
    standing up.
```
````

Then make a PDF to read, and one to print:

```console
$ volksbuch weather.md --make-default-cover -o weather.pdf
$ volksbuch weather.md --make-default-cover --format print -o weather-print.pdf
```

There are longer documents to try in
[`examples/`](https://github.com/delfanbaum/volksbuch/tree/main/examples). For every
option, see `volksbuch --help` and `volksbuch preview --help`.

## Printing a chapbook

```console
$ volksbuch story.html -o story.pdf
$ volksbuch story.html --format print -o story-print.pdf
```

The first is for reading on a screen. The second puts the same pages two to a
side of the paper, in the order that makes a book once it is folded:

1. Print it two-sided, at actual size (100%), flipping on the long edge.
2. Stack the sheets in the order they were printed, and fold the stack in half.
3. Staple through the fold.

**Print one sheet first.** In the print PDF, every second side is upside down.
That is right for flipping on the long edge, which is the usual setting. If the two
sides of your test sheet don't match, use `--flip short`, and choose the short edge
when you print.

### Paper sizes

Choose the paper with `--size`. The default is `letter`. Use the same size for the
reading and print versions, so that their pages match:

| `--size` | Sheet | Folded page |
|---|---|---|
| `letter` | US Letter, 8.5 x 11 in | 5.5 x 8.5 in |
| `legal` | US Legal, 8.5 x 14 in | 7 x 8.5 in |
| `a4` | A4, 210 x 297 mm | A5, 148.5 x 210 mm |

### How long can it be?

Four pages fit on a sheet, so the end is filled with blanks to make a multiple of
four. We recommend 32 pages (8 sheets) or fewer. Past 40, the stack gets hard to
fold and staple, and the inner pages stick out past the outer ones. Volksbuch will
warn you, but it won't stop you.

### Covers

Each side of the cover has its own class. All of them are optional, and can hold
text, images or both:

```html
<section class="front-cover">
  <h1>My Chapbook</h1>
  <p data-type="author">A. Poet</p>
</section>
<section class="inside-front-cover">...</section>
<section class="inside-back-cover">...</section>
<figure class="back-cover"><img src="back.jpg" alt=""/></figure>
```

HTMLBook's `data-type="cover"` works for the front cover too.

They can be anywhere in the document. Each must fit on one page, and none of them
count in the page numbers. The insides are blank if you leave them out.

To have a front cover made for you, use `--make-default-cover`. It takes the title,
subtitle and author from the title page, or from the document's `<title>` and
`<meta name="author">`. If the document already has a front cover, that is used
instead. It works with `volksbuch preview` too.

When you print, `--cover` says what to do with them:

- `inline`, the default, prints them with the other pages.
- `separate` puts them in a PDF of their own, such as `story-print-cover.pdf`, to
  print on different paper. Wrap that sheet around the others before you staple.
- `none` leaves them out.

## Images and links

Images are found relative to the document. When you pipe a document in, they are found
relative to the current directory, or to the one given with `--base-dir`.

Paper can't be clicked, so the address of a link to a website is printed after its
text, in parentheses. It is left out if the text is already the address. To turn this
off, add this to your CSS:

```css
a::after { content: none !important }
```

## HTMLBook

Any other file is read as [HTMLBook](https://oreillymedia.github.io/HTMLBook/), which is
HTML with `data-type` attributes that name the parts of a book, such as
`<section data-type="chapter">`. It is also what you can pipe in without `--from`.

## AsciiDoc

Files that end in `.adoc`, `.asciidoc` or `.asc` are read as AsciiDoc, using
[`asciidocr`](https://github.com/delfanbaum/asciidocr). When you pipe AsciiDoc in,
say so with `--from`:

```console
$ volksbuch story.adoc -o story.pdf
$ cat story.adoc | volksbuch --from asciidoc > story.pdf
```

- With `:doctype: book`, you get a title page, and each `==` section is a chapter
  that starts on a new page.
- Without it, the document is an article: the title goes at the top of the first
  page, and its sections follow one another. Poems still start new pages.

What follows the last colon in the title is the subtitle. For poems, use
`[verse]`. For covers, give a block one of the cover classes, such as
`[.back-cover]`.

## Markdown

Files that end in `.md` or `.markdown` are read as Markdown. When you pipe Markdown
in, use `--from markdown`. The details go at the top, and are all optional:

````markdown
---
title: Small Weather
subtitle: Eleven poems
author: A. Poet
doctype: book
---

# First Poem

```verse
One line of verse,
    and another, *indented*
```

Some prose with a note.[^1]

[^1]: It goes at the foot of the page.

![Alt text](picture.jpg "A caption")

::: back-cover
Words for the back.
:::
````

- `doctype: book` works as it does in AsciiDoc: a title page, and a new page for each
  chapter. Without it, the document is an article.
- If there is no `title`, it is the `#` heading that starts the document, as long as
  there is only one.
- To say who a poem is by, add it after `verse`: `` ```verse A. Poet, Some Book ``.
- For several authors, use a list: `author: [A. Poet, B. Poet]`. Add `lang: en-GB`
  to hyphenate for a language other than American English.

## Previewing

To see a chapbook as you work on its text or CSS:

```console
$ volksbuch preview story.html --css mine.css
```

This opens the book in your browser, and updates it when you save the document, a
file that it includes, or a file given with `--css`.

It does not watch images, or CSS that is loaded with `@import`. To pick up changes
to those, save the document or one of the `--css` files.

## Styles

Volksbuch has a default style for prose and poetry. A file given with `--css` is applied on
top of it, so it only needs to hold what you want to change. To start from
nothing instead, add `--no-default-css`. You can repeat `--css`, and later files win.

To see what there is to change, read
[`default.css`](https://github.com/delfanbaum/volksbuch/blob/main/src/volksbuch/styles/default.css).
The page size always comes from `--size`, so CSS can't change it.

The default style uses [EB Garamond](https://github.com/octaviopardo/EBGaramond12),
and [Inconsolata](https://github.com/googlefonts/Inconsolata) for code. Both are
included under the SIL Open Font License, not this project's MIT license.
You can print and sell books that use it.

### Poems

Mark up a poem as `asciidocr` does, with one line of text for each line of verse
and a blank line between stanzas:

```html
<pre data-type="verse">I celebrate myself, and sing myself,
And what I assume you shall assume,

    Spaces at the start of a line are kept.</pre>
```

Lines that are too long for the page wrap with an indent, and stanzas are kept
together unless they are 20 lines or longer. A top-level section that opens with a
poem starts a new page; to let poems follow one another instead, add this to your
CSS:

```css
[data-type="sect1"] { break-before: auto }
```

To style stanzas and lines in your own CSS, use
`[data-type="stanza"]` and `[data-type="line"]`, which Volksbuch adds for you.

## Using it as a library

Add it to your project with `uv add volksbuch`. You need Pango for this too.

```python
from pathlib import Path

import volksbuch

path = Path("weather.md")
source = volksbuch.read_source(
    path.read_bytes(), volksbuch.SourceFormat.of(path), path.parent
)
book = volksbuch.render(source.html, path.parent, make_cover=True)

Path("weather.pdf").write_bytes(book.pdf())
Path("weather-print.pdf").write_bytes(book.print_pdf())
```

`render` also takes your own stylesheets and a `paper` size. Problems with a document
are raised as `volksbuch.VolksbuchError`.

## Development

Install Pango as above, then:

```console
$ git clone https://github.com/delfanbaum/volksbuch
$ cd volksbuch
$ uv run volksbuch examples/sampler.md -o sampler.pdf
$ uv run pytest
$ uv run ruff check
$ uv run ruff format
```

Pull requests to `main` run the same checks on Linux and macOS. Please report problems
in the [issues](https://github.com/delfanbaum/volksbuch/issues).

## License

Volksbuch is under the [MIT license](https://github.com/delfanbaum/volksbuch/blob/main/LICENSE).
The fonts are under the SIL Open Font License, and the texts and pictures in
`examples/` that come from Project Gutenberg are in the public domain in the US and
the UK.
