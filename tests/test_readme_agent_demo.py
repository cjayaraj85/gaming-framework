from __future__ import annotations

import unittest

from examples.readme_agent_decorator_demo import (
    DEFAULT_PROJECT_ROOT,
    build_readme_content,
    run_demo,
    summarize_python_file,
)


class ReadmeAgentDecoratorDemoTests(unittest.TestCase):
    def test_demo_generates_readme_from_sample_python_files(self) -> None:
        readme = run_demo(DEFAULT_PROJECT_ROOT)

        self.assertIn("# Sample README Agent Project", readme)
        self.assertIn("`app.py`", readme)
        self.assertIn("`calculator.py`", readme)
        self.assertIn("`text_utils.py`", readme)
        self.assertIn("python app.py", readme)

    def test_summarize_python_file_mentions_docstring_and_functions(self) -> None:
        summary = summarize_python_file(
            "example.py",
            '"""Example module."""\n\n'
            "def run():\n"
            "    return None\n",
        )

        self.assertEqual("Example module; functions: run.", summary)

    def test_build_readme_content_orders_files(self) -> None:
        readme = build_readme_content(
            {
                "b.py": "def b():\n    pass\n",
                "a.py": "def a():\n    pass\n",
            }
        )

        self.assertLess(readme.index("`a.py`"), readme.index("`b.py`"))


if __name__ == "__main__":
    unittest.main()
