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

## Development

```console
$ uv run pytest
$ uv run ruff check
$ uv run ruff format
```
