import unittest

from tmpl import render


class TmplTest(unittest.TestCase):
    def test_output(self):
        self.assertEqual(render("Hi {{ user.name|upper }}!", {"user": {"name": "Asha"}}), "Hi ASHA!")

    def test_if(self):
        self.assertEqual(render("{% if x %}yes{% endif %}", {"x": 1}), "yes")

    def test_for(self):
        self.assertEqual(render("{% for n in ns %}{{ n }},{% endfor %}", {"ns": [1, 2]}), "1,2,")


if __name__ == "__main__":
    unittest.main()
