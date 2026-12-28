import asyncio
import importlib.util
import os
import pathlib
import sys
import types
import unittest
from unittest.mock import MagicMock, patch


def _load_searchqa():
    stubs = {
        "i18n": types.ModuleType("i18n"),
        "bs4": types.ModuleType("bs4"),
        "kuwa": types.ModuleType("kuwa"),
        "kuwa.executor": types.ModuleType("kuwa.executor"),
        "kuwa.executor.modelfile": types.ModuleType("kuwa.executor.modelfile"),
        "kuwa.rag": types.ModuleType("kuwa.rag"),
        "kuwa.rag.crawler": types.ModuleType("kuwa.rag.crawler"),
        "docqa": types.ModuleType("docqa"),
    }
    stubs["bs4"].BeautifulSoup = MagicMock()
    stubs["kuwa.executor"].LLMExecutor = object
    stubs["kuwa.executor"].Modelfile = object
    stubs["kuwa.executor.modelfile"].ParameterDict = dict
    stubs["kuwa.rag.crawler"].Crawler = MagicMock()
    stubs["docqa"].DocQaExecutor = MagicMock()
    stubs["docqa"].NoUrlException = RuntimeError

    src_path = pathlib.Path(__file__).resolve().parent.parent / "searchqa.py"
    with patch.dict(sys.modules, stubs):
        spec = importlib.util.spec_from_file_location("searchqa_under_test", src_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod


class TestGoogleSearchEndpointConfig(unittest.TestCase):
    def test_defaults_to_google_cse_endpoint(self):
        mod = _load_searchqa()
        mock_resp = MagicMock(ok=True, status_code=200, content=b"{}")
        mock_resp.json.return_value = {"items": [{"link": "https://example.org/a"}]}
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("GOOGLE_CSE_ENDPOINT", None)
            with patch.object(mod.requests, "get", return_value=mock_resp) as mget:
                urls = asyncio.run(mod.google_search("hello", "k1", "cx1"))
        self.assertEqual(urls, ["https://example.org/a"])
        mget.assert_called_once_with(
            mod.DEFAULT_GOOGLE_CSE_ENDPOINT,
            params={"key": "k1", "cx": "cx1", "q": "hello"},
        )

    def test_env_and_explicit_endpoint_override(self):
        mod = _load_searchqa()
        mock_resp = MagicMock(ok=True, status_code=200, content=b"{}")
        mock_resp.json.return_value = {"items": [{"link": "https://example.org/b"}]}
        with patch.dict(os.environ, {"GOOGLE_CSE_ENDPOINT": "https://proxy.example.net/customsearch/v1"}):
            with patch.object(mod.requests, "get", return_value=mock_resp) as mget:
                urls = asyncio.run(mod.google_search("world", "k2", "cx2"))
        self.assertEqual(urls, ["https://example.org/b"])
        mget.assert_called_once_with(
            "https://proxy.example.net/customsearch/v1",
            params={"key": "k2", "cx": "cx2", "q": "world"},
        )

        with patch.object(mod.requests, "get", return_value=mock_resp) as mget2:
            asyncio.run(mod.google_search("world", "k2", "cx2", endpoint="https://explicit.example.net/v1"))
        mget2.assert_called_once_with(
            "https://explicit.example.net/v1",
            params={"key": "k2", "cx": "cx2", "q": "world"},
        )


if __name__ == "__main__":
    unittest.main()
