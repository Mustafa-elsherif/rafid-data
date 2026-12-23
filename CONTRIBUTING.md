# Contributing

```bash
pip install -e ".[dev]"
pytest -m "not spark"
ruff check . && ruff format --check .
```

The Spark test needs Java 17 or newer and `pip install -e ".[spark]"`.

A new check in silver needs a test with a small file that shows the problem, and one that shows a harmless case left alone.
