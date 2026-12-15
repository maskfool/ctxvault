# Template syntax

**Output (done).** `{{ user.name }}` prints a value. Dots look up a dict key, then an attribute.
A missing name, or `None`, prints as nothing.

**Escaping.** Output is HTML-escaped (`&`, `<`, `>`, `"`, `'` as `html.escape` does) **once**,
after all filters have run. A value that has passed through the `safe` filter is not escaped,
even when other filters run after it.

**Filters.** `{{ name|upper }}` **(done)**. Filters chain from left to right and may take one
argument: `{{ bio|truncate:20 }}`, `{{ nick|default:"no | name" }}`. An argument is a whole
number or a double-quoted string, and a string may contain `|`, `:` and `}}`.

| Filter | Result |
|---|---|
| `upper`, `lower` | changed case **(done)** |
| `default:X` | `X` when the value is missing, `None` or `""`; otherwise the value (`0` stays `0`) |
| `truncate:N` | the first N characters, with `…` added only if something was cut |
| `join:X` | the items of a list as text, with `X` between them |
| `safe` | the value, marked as not to be escaped |

**Conditions.** `{% if x %}…{% endif %}` **(done)**, with any number of `{% elif y %}` and an
optional `{% else %}`. `{% if not x %}` negates. Conditions use Python truth; missing is false.

**Loops.** `{% for item in items %}…{% endfor %}` **(done)**. An optional `{% else %}` part
renders when there are no items (a missing list counts as none). Inside a loop, `loop.index`
counts from 1, and `loop.first` and `loop.last` are booleans. In nested loops, `loop` is the
innermost one; after the inner loop ends it is the outer one again. The loop variable does not
exist after the loop, and an outer variable of the same name is unchanged.

**Whitespace.** `{%-` and `{{-` remove all whitespace, newlines included, just before the tag.
`-%}` and `-}}` remove it just after.

**Comments.** `{# … #}` prints nothing, may span lines, and may contain tags.

**Errors.** Every mistake in a template raises `tmpl.TemplateError`, whose message starts with
`line N: `, where N is the line the bad tag starts on. That covers an unknown tag, an unknown
filter, a missing or unexpected argument, an `end…`, `else` or `elif` that does not belong, and
a block or tag that is never closed (reported at the line that opened it).
