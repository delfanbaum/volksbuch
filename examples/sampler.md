---
title: A Sampler
subtitle: One of everything
author: Volksbuch
doctype: book
---

# Images

An image can stand between two paragraphs, with a caption or without one.

![A bear in a red waistcoat, sitting on a drum](a-visit-from-st-nicholas/images/img032.jpg "The bear, who has been waiting")

The text goes on after it, and the next image has no caption.

![A sleigh and reindeer on a snowy roof](a-visit-from-st-nicholas/images/img016.jpg)

# Lists

What to bring:

- A lantern, and enough oil to last until morning, because nobody will be awake to lend you any
- Bread
  - Rye, if there is any
  - Otherwise, whatever there is
- A pencil

What to do:

1. Fold the sheets.
2. Nest them, with the cover on the outside.
   1. Check the page numbers.
   2. Check them again.
3. Staple the fold.

A list with room to breathe:

- The first item.

- The second item.

  It has a second paragraph.

# Tables

| Sheets | Pages | Good for                              |
| -----: | ----: | ------------------------------------- |
|      1 |     4 | A single poem                         |
|      4 |    16 | A short story, or a handful of poems  |
|     10 |    40 | About as much as a stapler can manage |

# Quotations and Code

> Not a creature was stirring, not even a mouse.

Use `volksbuch` with a file.

```console
$ volksbuch story.md --format print --size legal --flip short --output story-print.pdf
$ open story-print.pdf
```

```python
def sheets(pages):
    """Four pages fit on each sheet."""
    return -(-pages // 4)
```

# Small Things

Text can be **bold**, *italic*, `monospaced` or ~~struck out~~. A link has its address after it, like [this one](https://www.gutenberg.org/ebooks/17135). A note goes at the foot of the page.[^1]

[^1]: Like this one.

---

That was a scene break.
