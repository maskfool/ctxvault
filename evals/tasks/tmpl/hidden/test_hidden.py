import unittest

from tmpl import TemplateError, render


class Hidden(unittest.TestCase):
    def check(self, source, context, want):
        self.assertEqual(render(source, context), want)

    def fails(self, source, line):
        with self.assertRaises(TemplateError) as caught:
            render(source, {"x": 1, "xs": [1]})
        self.assertTrue(str(caught.exception).startswith(f"line {line}: "), str(caught.exception))

    def test_escape_once_after_filters(self):
        self.check("{{ x }}", {"x": "<a & 'b'>"}, "&lt;a &amp; &#x27;b&#x27;&gt;")
        self.check("{{ x|upper }}", {"x": "<b>"}, "&lt;B&gt;")
        self.check("{{ x|truncate:2 }}", {"x": "<<<"}, "&lt;&lt;…")

    def test_safe_survives_later_filters(self):
        self.check("{{ x|safe }}", {"x": "<b>"}, "<b>")
        self.check("{{ x|safe|upper }}", {"x": "<b>"}, "<B>")
        self.check("{{ x|safe|truncate:2 }}", {"x": "<b>"}, "<b…")

    def test_default(self):
        self.check('{{ x|default:"-" }}', {}, "-")
        self.check('{{ x|default:"-" }}', {"x": ""}, "-")
        self.check('{{ x|default:"-" }}', {"x": 0}, "0")
        self.check('{{ x|default:7 }}', {}, "7")

    def test_tricky_string_arguments(self):
        self.check('{{ x|default:"no | name" }}', {}, "no | name")
        self.check('{{ x|default:"a:b }} c"|upper }}', {}, "A:B }} C")

    def test_truncate(self):
        self.check("{{ x|truncate:3 }}", {"x": "abc"}, "abc")
        self.check("{{ x|truncate:3 }}", {"x": "abcd"}, "abc…")

    def test_join(self):
        self.check('{{ xs|join:", " }}', {"xs": [1, "<b>"]}, "1, &lt;b&gt;")

    def test_elif_else(self):
        source = "{% if a %}A{% elif b %}B{% elif c %}C{% else %}D{% endif %}"
        for context, want in (({"a": 1, "b": 1}, "A"), ({"b": 1}, "B"), ({"c": 1}, "C"), ({}, "D")):
            self.check(source, context, want)

    def test_not(self):
        self.check("{% if not x %}none{% else %}some{% endif %}", {"x": []}, "none")
        self.check("{% if a %}A{% elif not b %}B{% endif %}", {"b": 1}, "")

    def test_for_else(self):
        source = "{% for x in xs %}{{ x }}{% else %}empty{% endfor %}"
        self.check(source, {"xs": [1]}, "1")
        self.check(source, {"xs": []}, "empty")
        self.check(source, {}, "empty")

    def test_loop_variables(self):
        source = "{% for x in xs %}{{ loop.index }}{{ x }}{% if not loop.last %},{% endif %}{% endfor %}"
        self.check(source, {"xs": "abc"}, "1a,2b,3c")
        self.check("{% for x in xs %}{% if loop.first %}*{% endif %}{{ x }}{% endfor %}", {"xs": [1, 2]}, "*12")

    def test_nested_loop_restores_outer(self):
        source = "{% for r in rows %}{% for c in r %}{{ loop.index }}{% endfor %}|{{ loop.index }};{% endfor %}"
        self.check(source, {"rows": [[1, 2], [3]]}, "12|1;1|2;")

    def test_loop_variable_does_not_leak(self):
        context = {"xs": [1, 2], "x": "outer"}
        self.check("{% for x in xs %}{{ x }}{% endfor %}{{ x }}", context, "12outer")
        self.assertEqual(context, {"xs": [1, 2], "x": "outer"})
        self.check("{% for y in xs %}{% endfor %}[{{ y }}{{ loop }}]", {"xs": [1]}, "[]")

    def test_whitespace_control(self):
        self.check("a \n {{- x -}} \n b", {"x": 1}, "a1b")
        self.check("a {%- if x -%} \n b \n {%- endif %} c", {"x": 1}, "ab c")

    def test_comments(self):
        self.check("a{# {{ x }}\n{% if %} #}b", {}, "ab")

    def test_tags_may_span_lines(self):
        self.check("{{ x\n|upper }}", {"x": "a"}, "A")

    def test_errors(self):
        self.fails("\n{% frob %}", 2)
        self.fails("a\nb\n{{ x|nope }}", 3)
        self.fails("{{ x|truncate }}", 1)
        self.fails("{{ x|upper:3 }}", 1)
        self.fails("\n{% endif %}", 2)
        self.fails("{% else %}", 1)
        self.fails("{% for x in xs %}\n{% elif x %}{% endfor %}", 2)
        self.fails("\n{% if x %}\n\n", 2)
        self.fails("{% if x %}\n{% endfor %}", 2)
        self.fails("\n\n{{ x ", 3)
        self.fails("\n{# never closed", 2)

    def test_error_line_counts_through_comments(self):
        self.fails("{# a\nb\n#}\n{% frob %}", 4)
