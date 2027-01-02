"""Tests use synthetic HTTP responses and never contact the public API."""
from email.message import Message
import json
import unittest
from unittest.mock import patch, MagicMock

import cloud_status


STATUS = dict(service="JX2 Immortal", apiVersion=1, apiOnline=True, serverListed=False,
              gameLoginVerified=False, updateReady=False, registrationEnabled=False, jpEnabled=False)


def reply(status, data):
    response = MagicMock(status=status, headers=Message())
    response.headers["Content-Type"] = "application/json; charset=utf-8"
    response.read.return_value = json.dumps(data).encode()
    return response


class CloudStatusTests(unittest.TestCase):
    def setUp(self):
        replacement = patch.object(cloud_status.http.client, "HTTPSConnection")
        self.https = replacement.start()
        self.addCleanup(replacement.stop)
        self.conn = self.https.return_value

    def test_unlisted_is_a_working_api_and_not_a_login(self):
        self.conn.getresponse.side_effect = [reply(200,STATUS), reply(503,dict(ok=False,ini=""))]
        message = cloud_status.summary()
        self.assertIn("API   ·   អាចភ្ជាប់បាន", message)
        self.assertIn("មិនទាន់មានក្នុងបញ្ជី", message)
        self.assertIn("មិនទាន់បានផ្ទៀងផ្ទាត់", message)
        self.assertEqual(self.conn.close.call_count, 2)
        self.https.assert_called_with(cloud_status.HOST, timeout=6)
        for call, path in zip(self.conn.request.call_args_list, ["/health","/api/client/server-list"],strict=True):
            self.assertEqual(call.args, ("GET",path))
            self.assertEqual(call.kwargs, dict(headers={"Accept":"application/json"}))

    def test_listed_does_not_confirm_login_or_display_remote_text(self):
        self.conn.getresponse.side_effect = [
            reply(200,dict(STATUS, serverListed=True, title="untrusted")),
            reply(200,dict(ok=True,ini="[List]\r\nTitle=untrusted"))]
        result = cloud_status.summary()
        self.assertIn("មិនទាន់បានផ្ទៀងផ្ទាត់",result)
        self.assertNotIn("untrusted",result)

    def test_redirects_invalid_responses_and_connection_errors_fail_closed(self):
        for response in [reply(302,STATUS), reply(200,dict(STATUS,gameLoginVerified="false")),
                         reply(200,dict(STATUS,apiVersion=True)), reply(200,dict(STATUS,extra="a"*8193)),
                         reply(200,dict(STATUS,service="unknown")), TimeoutError("untrusted")]:
            self.conn.getresponse.side_effect = [response]
            message = cloud_status.summary()
            self.assertIn("មិនអាចផ្ទៀងផ្ទាត់",message)
            self.assertNotIn("untrusted",message)
        self.assertEqual(self.conn.close.call_count,6)

    def test_inconsistent_directory_rejected(self):
        self.conn.getresponse.side_effect = [reply(200,STATUS), reply(503,dict(ok=False,ini="unexpected"))]
        with self.assertRaises(ValueError):
            cloud_status.check()
