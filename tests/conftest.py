import os

# config.py builds Settings() at import, and Settings requires both API keys.
# No test calls the real CFBD or OpenAI APIs, so give every test run
# placeholder keys. Setting them here, before any test module imports config,
# means the suite runs with no keys in the shell, CI or .env, and a real key in
# .env can never be used by a test. The app itself still refuses to start
# without real keys (see test_config.py).
os.environ["CFBD_API_KEY"] = "test-placeholder"
os.environ["OPENAI_API_KEY"] = "test-placeholder"
