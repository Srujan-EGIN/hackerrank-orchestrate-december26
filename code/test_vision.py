import unittest
from unittest.mock import patch

from vision import inspect_frames


class PreviewTests(unittest.TestCase):
    @patch("vision.httpx.post")
    def test_no_egress(self, post):
        for body in ({}, {"consent":False,"frames":[{}]}, {"consent":True,"frames":[{}]*4},
                     {"consent":True,"frames":[{"ms":0,"jpeg":"YWJj"}]}):
            with self.assertRaises(ValueError):
                inspect_frames(body)
        post.assert_not_called()

    @patch("vision.local_key",return_value="test")
    @patch("vision.httpx.post")
    def test_observation(self, post, key):
        post.return_value.json.return_value={"choices":[{"message":{"content":"Visible headline"}}]}
        r=inspect_frames(dict(consent=True,frames=[dict(ms=1200,jpeg="/9j/2Q==")],brief="PRIVATE"))
        self.assertEqual(r["frames"][0]["ms"],1200)
        self.assertEqual(r["observation"],"Visible headline")
        self.assertNotIn("PRIVATE",str(post.call_args))
        self.assertNotIn("jpeg",str(r))
