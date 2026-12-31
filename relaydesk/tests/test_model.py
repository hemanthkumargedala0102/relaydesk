import json
import os
import unittest
from unittest.mock import patch, MagicMock
from relaydesk.model import StructuredModel, ModelUnavailable


class ModelAdapterTests(unittest.TestCase):
    @patch.dict(os.environ, {"OPENAI_API_KEY":"dummy", "RELAYDESK_MODEL_ENABLED":"true"})
    @patch("relaydesk.model.urllib.request.urlopen")
    def test_schema_and_response_parsing(self, http):
        response = MagicMock()
        response.read.return_value = json.dumps({"choices":[{"message":{"content":json.dumps({
            "candidates":[{"field":"reference","value":"SV-1042","quote":"SV-1042"}]})}}]}).encode()
        http.return_value.__enter__.return_value = response
        result=StructuredModel().extract("SV-1042; demo@example.test")
        self.assertEqual(result[0].value,"SV-1042")
        payload=json.loads(http.call_args.args[0].data)
        self.assertEqual(payload["response_format"]["type"],"json_schema")
        self.assertNotIn("demo@example.test",payload["messages"][1]["content"])

    @patch.dict(os.environ, {"OPENAI_API_KEY":"dummy"})
    @patch("relaydesk.model.urllib.request.urlopen")
    def test_invalid_response_is_unavailable(self,http):
        http.return_value.__enter__.return_value.read.return_value=b'{"choices":[]}'
        with self.assertRaises(ModelUnavailable):
            StructuredModel().extract("SV-1042")


if __name__=="__main__":
    unittest.main()
