# Examples

## A Scandal in Bohemia

`a-scandal-in-bohemia.html` is the first story in Arthur Conan Doyle's *The
Adventures of Sherlock Holmes*, marked up as HTMLBook. We use it as our test book.

The story is in the public domain in the US and the UK, so it is not covered by
this repo's MIT license. The text was taken from
[ebook 1661](https://www.gutenberg.org/ebooks/1661) at Project Gutenberg, with
their header, license and formatting removed. Thanks to their volunteers.

## A Visit from St. Nicholas

`a-visit-from-st-nicholas/` is the poem by Clement C. Moore, with the pictures
that Jessie Willcox Smith made for the 1912 edition. We use it to test poetry and
images. It is there three times, as HTMLBook, AsciiDoc and Markdown.

Both are in the public domain in the US and the UK, so they are not covered by this
repo's MIT license either. They were taken from
[ebook 17135](https://www.gutenberg.org/ebooks/17135) at Project Gutenberg. We left
out the introduction, the small decorations and the illustrated capitals. The
pictures are low resolution, so they will look a little soft in print.

## A Sampler

`sampler.adoc` and `sampler.md` have one of everything else: images, lists, tables,
notes, code and so on. We use them to check the default style, and you can use them
to try out your own.

## Making them

```console
$ uv run volksbuch examples/a-scandal-in-bohemia.html -o scandal.pdf
$ cd examples/a-visit-from-st-nicholas
$ uv run volksbuch a-visit-from-st-nicholas.html -o st-nicholas.pdf
```
