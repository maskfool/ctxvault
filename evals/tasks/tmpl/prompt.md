`tmpl` is a small template engine. `docs/SYNTAX.md` describes the whole language, but only the
parts marked **(done)** work. Implement the rest, exactly as that document describes.

Keep `tmpl.render(source, context)` as the only entry point, and keep the lexer, parser and
renderer separate as they are now. Standard library only, and no `eval`.
Run the tests with `python3 -m unittest`.
