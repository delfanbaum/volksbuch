# Volksbuch

A CLI tool for generating chapbooks.

According to [wikipedia](https://en.wikipedia.org/wiki/Chapbook):

> Chapbook is first attested in English in 1824, and seemingly derives from chapman, the word for the itinerant salesmen who would sell such books. The first element of chapman comes in turn from Old English cēap 'barter', 'business', 'dealing', from which the modern adjective cheap was ultimately derived.
>
>Chapbooks correspond to Portuguese Cordel literature, and to French bibliothèque bleue 'blue library' literature, because they were often wrapped in cheap blue paper that was usually reserved as a wrapping for sugar. Chapbooks are called Volksbuch 'people's book' in German, and as pliegos sueltos 'loose sheets' in Spanish, with the latter name referring to their method of assembly. Lubok books are the Russian equivalent.

## Previewing

To see a chapbook as you work on its text or CSS:

```console
$ volksbuch preview story.html --css mine.css
```

This opens the book in your browser, and updates it when you save the document
or a file given with `--css`.

It does not watch images, or CSS that is loaded with `@import`. To pick up changes
to those, save the document or one of the `--css` files.

## Styles

Volksbuch has a default style for prose and poetry. A file given with `--css` is applied on
top of it, so it only needs to hold what you want to change. To start from
nothing instead, add `--no-default-css`.

The default style uses [EB Garamond](https://github.com/octaviopardo/EBGaramond12),
which is included under the SIL Open Font License, not this project's MIT license.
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

## Development

```console
$ uv run pytest
$ uv run ruff check
$ uv run ruff format
```
