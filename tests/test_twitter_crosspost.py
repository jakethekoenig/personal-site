import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch


SOCIAL_SCRIPTS = Path(__file__).parents[1] / "scripts" / "social"
sys.path.insert(0, str(SOCIAL_SCRIPTS))

import sync_bluesky


ACTOR = "ja3k.bsky.social"
DID = "did:plc:author"


def post(rkey, text, reply=None):
    uri = f"at://{DID}/app.bsky.feed.post/{rkey}"
    record = {
        "$type": "app.bsky.feed.post",
        "createdAt": "2026-08-24T12:00:00.000Z",
        "text": text,
    }
    if reply:
        record["reply"] = {
            "parent": {"uri": reply, "cid": "parent-cid"},
            "root": {"uri": reply, "cid": "root-cid"},
        }
    return {
        "uri": uri,
        "cid": f"cid-{rkey}",
        "author": {"did": DID, "handle": ACTOR},
        "record": record,
        "indexedAt": record["createdAt"],
    }


class FakeMediaApi:
    def __init__(self):
        self.uploads = []
        self.metadata = []

    def media_upload(self, filename, **kwargs):
        self.uploads.append((filename, kwargs))
        return SimpleNamespace(media_id_string=f"media-{len(self.uploads)}")

    def create_media_metadata(self, media_id, alt_text):
        self.metadata.append((media_id, alt_text))


class FakePostingClient:
    def __init__(self, ids, fail_on_call=None):
        self.ids = iter(ids)
        self.fail_on_call = fail_on_call
        self.calls = []

    def create_tweet(
        self,
        *,
        text=None,
        in_reply_to_tweet_id=None,
        media_ids=None,
    ):
        self.calls.append(
            {
                "text": text,
                "in_reply_to_tweet_id": in_reply_to_tweet_id,
                "media_ids": media_ids,
            }
        )
        if self.fail_on_call == len(self.calls):
            raise RuntimeError("temporary X failure")
        return SimpleNamespace(data={"id": next(self.ids)})


class FakeBlueskyClient:
    def download_media(self, actor_did, spec):
        raise AssertionError("No media was expected")

    def get_post_thread(self, root_uri):
        return {"thread": {"post": self.root, "replies": []}}


def repost(original):
    return {
        "post": original,
        "reason": {
            "$type": "app.bsky.feed.defs#reasonRepost",
            "by": {"did": DID},
            "uri": f"at://{DID}/app.bsky.feed.repost/new",
            "indexedAt": "2026-08-26T12:00:00.000Z",
        },
    }


class RepostTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.repo = Path(directory.name)
        self.state = self.repo / "state.json"
        sync_bluesky.write_json(self.state, {
            "actor_did": DID,
            "last_seen_indexed_at": "2026-08-25T12:00:00.000Z",
        })
        self.client = Mock()
        self.twitter = Mock()
        self.enterContext(patch.dict(os.environ, {"TWITTER_CROSSPOST_ENABLED": "true"}))
        self.enterContext(
            patch.object(sync_bluesky, "twitter_clients", return_value=(None, self.twitter))
        )

    def run_feed(self, *items):
        self.client.get_author_feed.return_value = {"feed": list(items)}
        return sync_bluesky.sync(self.repo, self.client, ACTOR, self.state)

    def test_quote_with_media_attaches_original_tweet(self):
        original = post("giraffe", "Longer neck")
        sync_bluesky.write_json(self.repo / "data/short/giraffe.json", {
            "post_uris": [original["uri"]],
            "posts": [["https://x.com/ja3k_/status/123"]],
        })
        quote = post("drawing", "My dot reads all my posts and made this for me")
        quote["embed"] = {
            "$type": "app.bsky.embed.recordWithMedia#view",
            "record": {
                "$type": "app.bsky.embed.record#view",
                "record": {"uri": original["uri"]},
            },
            "media": {
                "$type": "app.bsky.embed.images#view",
                "images": [{"fullsize": "https://example.org/photo.jpg", "alt": "Drawing"}],
            },
        }
        self.client.download_media.return_value = (b"photo", "image/jpeg")
        self.twitter.create_tweet.return_value.data = {"id": "456"}
        with (
            patch.object(sync_bluesky, "twitter_clients", return_value=(FakeMediaApi(), self.twitter)),
            patch.object(sync_bluesky.time, "sleep"),
        ):
            sync_bluesky.save_thread(self.repo, self.client, ACTOR, DID, [quote])
        self.twitter.create_tweet.assert_called_once_with(
            text=quote["record"]["text"], media_ids=["media-1"], quote_tweet_id="123"
        )
        self.twitter.retweet.assert_not_called()

    def test_unmatched_quote_is_skipped_even_with_commentary(self):
        quote = post("quote", "Commentary")
        quote["record"]["embed"] = {
            "$type": "app.bsky.embed.record",
            "record": {"uri": post("missing", "Original")["uri"]},
        }
        path, complete = sync_bluesky.save_thread(self.repo, self.client, ACTOR, DID, [quote])
        self.assertTrue(complete)
        self.assertEqual(json.loads(path.read_text())["twitter_skipped_post_uris"], [quote["uri"]])
        self.twitter.create_tweet.assert_not_called()

    def test_repost_targets_exact_reply_once_without_importing_thread(self):
        root = post("root", "Root")
        reply = post("reply", "Reply", reply=root["uri"])
        item = repost(reply)
        sync_bluesky.write_json(self.repo / "data/short/root.json", {
            "post_uris": [root["uri"], reply["uri"]],
            "posts": [
                ["https://x.com/ja3k_/status/100"],
                ["https://twitter.com/ja3k_/status/101", "https://x.com/ja3k_/status/102"],
            ],
        })
        self.assertEqual(self.run_feed(item), 0)
        state = json.loads(self.state.read_text())
        self.assertEqual(state["last_seen_uri"], item["reason"]["uri"])
        self.assertEqual(state["last_seen_indexed_at"], item["reason"]["indexedAt"])
        self.assertEqual(self.run_feed(item), 0)
        self.twitter.retweet.assert_called_once_with(tweet_id="101")
        self.twitter.create_tweet.assert_not_called()
        self.client.get_post_thread.assert_not_called()

    def test_skips_foreign_and_unmatched_reposts(self):
        foreign = post("foreign", "Other")
        foreign["author"]["did"] = "did:plc:other"
        own = post("own", "Mine")
        sync_bluesky.write_json(self.repo / "data/short/own.json", {
            "post_uris": [own["uri"]],
            "posts": [[sync_bluesky.bluesky_post_url(ACTOR, own["uri"])]],
        })
        with patch.object(sync_bluesky, "twitter_clients") as clients:
            self.assertEqual(self.run_feed(repost(foreign), repost(own)), 0)
            clients.assert_not_called()
        self.client.get_post_thread.assert_not_called()

    def test_repost_of_original_in_same_scan_uses_new_tweet(self):
        original = post("root", "New")
        original["indexedAt"] = "2026-08-26T11:00:00.000Z"
        self.client.get_post_thread.return_value = {"thread": {"post": original}}
        self.twitter.create_tweet.return_value.data = {"id": "123"}
        with patch.object(sync_bluesky.time, "sleep"):
            self.assertEqual(self.run_feed(repost(original), {"post": original}), 1)
        self.twitter.create_tweet.assert_called_once_with(text="New")
        self.twitter.retweet.assert_called_once_with(tweet_id="123")

    def test_disabled_crossposting_skips_matching_repost(self):
        with (
            patch.dict(os.environ, {"TWITTER_CROSSPOST_ENABLED": "false"}),
            patch.object(sync_bluesky, "original_tweet_id", return_value="123"),
        ):
            self.assertEqual(self.run_feed(repost(post("root", "Old"))), 0)
        self.twitter.retweet.assert_not_called()
        self.client.get_post_thread.assert_not_called()

    def test_failed_repost_retries_using_saved_public_links(self):
        original = post("root", "Old")
        item = repost(original)
        del item["reason"]["uri"]
        sync_bluesky.write_json(self.repo / "data/short/old.json", {
            "posts": [[
                sync_bluesky.bluesky_post_url(ACTOR, original["uri"]),
                "https://x.com/ja3k_/status/123",
            ]],
        })
        self.twitter.retweet.side_effect = [RuntimeError("temporary failure"), None]
        initial_state = self.state.read_text()
        with self.assertRaisesRegex(RuntimeError, "temporary failure"):
            self.run_feed(item)
        self.assertEqual(self.state.read_text(), initial_state)
        self.run_feed(item)
        self.run_feed(item)
        self.assertEqual(self.twitter.retweet.call_count, 2)


class TwitterCrosspostTest(unittest.TestCase):
    def test_crosspost_expands_bluesky_link_facets(self):
        display_url = "ja3k.com/short/3mtt75..."
        full_url = "https://ja3k.com/short/3mtt75l6ecs2c"
        prefix = "Nice it worked!\n"
        root = post("root", prefix + display_url)
        root["record"]["facets"] = [
            {
                "features": [
                    {
                        "$type": "app.bsky.richtext.facet#link",
                        "uri": full_url,
                    }
                ],
                "index": {
                    "byteStart": len(prefix.encode("utf-8")),
                    "byteEnd": len((prefix + display_url).encode("utf-8")),
                },
            }
        ]
        posting_client = FakePostingClient(["100"])

        with (
            patch.object(
                sync_bluesky,
                "twitter_clients",
                return_value=(FakeMediaApi(), posting_client),
            ),
            patch.object(sync_bluesky.time, "sleep"),
        ):
            _, complete = sync_bluesky.crosspost_to_twitter(
                [root],
                [[]],
                {root["uri"]: []},
                Path("."),
                "ja3k_",
            )

        self.assertTrue(complete)
        self.assertEqual(posting_client.calls[0]["text"], prefix + full_url)
        self.assertNotIn(display_url, posting_client.calls[0]["text"])

    def test_posts_media_and_replies_with_tweepy_keyword_arguments(self):
        root = post("root", "Root")
        reply = post("reply", "Reply", reply=root["uri"])
        media_api = FakeMediaApi()
        posting_client = FakePostingClient(["100", "101"])

        with tempfile.TemporaryDirectory() as temporary_directory:
            media_dir = Path(temporary_directory)
            (media_dir / "photo.jpg").write_bytes(b"photo")
            media_by_post = {
                root["uri"]: [
                    {
                        "url": "/asset/bluesky/photo.jpg",
                        "alt": "A diagram",
                    }
                ],
                reply["uri"]: [],
            }
            with (
                patch.object(
                    sync_bluesky,
                    "twitter_clients",
                    return_value=(media_api, posting_client),
                ),
                patch.object(sync_bluesky.time, "sleep"),
            ):
                post_links, complete = sync_bluesky.crosspost_to_twitter(
                    [root, reply],
                    [[], []],
                    media_by_post,
                    media_dir,
                    "ja3k_",
                )

        self.assertTrue(complete)
        self.assertEqual(
            posting_client.calls,
            [
                {
                    "text": "Root",
                    "in_reply_to_tweet_id": None,
                    "media_ids": ["media-1"],
                },
                {
                    "text": "Reply",
                    "in_reply_to_tweet_id": "100",
                    "media_ids": None,
                },
            ],
        )
        self.assertEqual(media_api.metadata, [("media-1", "A diagram")])
        self.assertEqual(
            post_links,
            [
                ["https://x.com/ja3k_/status/100"],
                ["https://x.com/ja3k_/status/101"],
            ],
        )

    def test_retry_resumes_after_the_successful_prefix(self):
        root = post("root", "Root")
        reply = post("reply", "Reply", reply=root["uri"])
        first_client = FakePostingClient(["100"], fail_on_call=2)

        with (
            patch.object(
                sync_bluesky,
                "twitter_clients",
                return_value=(FakeMediaApi(), first_client),
            ),
            patch.object(sync_bluesky.time, "sleep"),
        ):
            post_links, complete = sync_bluesky.crosspost_to_twitter(
                [root, reply],
                [[], []],
                {root["uri"]: [], reply["uri"]: []},
                Path("."),
                "ja3k_",
            )

        self.assertFalse(complete)
        self.assertEqual(post_links, [["https://x.com/ja3k_/status/100"], []])

        retry_client = FakePostingClient(["101"])
        with (
            patch.object(
                sync_bluesky,
                "twitter_clients",
                return_value=(FakeMediaApi(), retry_client),
            ),
            patch.object(sync_bluesky.time, "sleep"),
        ):
            post_links, complete = sync_bluesky.crosspost_to_twitter(
                [root, reply],
                post_links,
                {root["uri"]: [], reply["uri"]: []},
                Path("."),
                "ja3k_",
            )

        self.assertTrue(complete)
        self.assertEqual(len(retry_client.calls), 1)
        self.assertEqual(retry_client.calls[0]["in_reply_to_tweet_id"], "100")
        self.assertEqual(
            post_links,
            [
                ["https://x.com/ja3k_/status/100"],
                ["https://x.com/ja3k_/status/101"],
            ],
        )

    def test_enabled_crossposting_rejects_missing_credentials(self):
        with patch.dict(os.environ, {}, clear=True):
            sync_bluesky._twitter_clients = None
            with self.assertRaisesRegex(RuntimeError, "TWITTER_API_KEY"):
                sync_bluesky.twitter_clients()

    def test_bluesky_only_record_uses_the_posts_schema(self):
        root = post("root", "Root")
        with tempfile.TemporaryDirectory() as temporary_directory:
            repo_root = Path(temporary_directory)
            with patch.dict(os.environ, {}, clear=True):
                path, complete = sync_bluesky.save_thread(
                    repo_root,
                    FakeBlueskyClient(),
                    ACTOR,
                    DID,
                    [root],
                )
            data = json.loads(path.read_text(encoding="utf-8"))

        self.assertTrue(complete)
        self.assertNotIn("tweet_url", data)
        self.assertEqual(
            data["posts"],
            [["https://bsky.app/profile/ja3k.bsky.social/post/root"]],
        )

    def test_incomplete_crosspost_is_saved_without_advancing_checkpoint(self):
        root = post("root", "Root")
        client = FakeBlueskyClient()
        client.root = root

        with tempfile.TemporaryDirectory() as temporary_directory:
            repo_root = Path(temporary_directory)
            state_path = repo_root / ".github" / "bluesky-sync-state.json"
            state_path.parent.mkdir(parents=True)
            initial_state = {
                "actor": ACTOR,
                "actor_did": DID,
                "last_seen_uri": "at://old",
                "last_seen_indexed_at": "2026-08-23T12:00:00.000Z",
            }
            state_path.write_text(json.dumps(initial_state), encoding="utf-8")
            scan = sync_bluesky.FeedScan(
                items=[{"post": root}],
                newest_uri=root["uri"],
                newest_indexed_at=root["indexedAt"],
            )

            with (
                patch.object(sync_bluesky, "scan_feed", return_value=scan),
                patch.object(
                    sync_bluesky,
                    "twitter_crossposting_enabled",
                    return_value=True,
                ),
                patch.object(
                    sync_bluesky,
                    "crosspost_to_twitter",
                    side_effect=lambda posts, post_links, *args, **kwargs: (
                        post_links,
                        False,
                    ),
                ),
            ):
                with self.assertRaisesRegex(RuntimeError, "checkpoint was not advanced"):
                    sync_bluesky.sync(repo_root, client, ACTOR, state_path)

            self.assertEqual(
                json.loads(state_path.read_text(encoding="utf-8")),
                initial_state,
            )
            data = json.loads(
                (repo_root / "data" / "short" / "root.json").read_text(
                    encoding="utf-8"
                )
            )

        self.assertTrue(data["twitter_crosspost_pending"])
        self.assertNotIn("tweet_url", data)
        self.assertEqual(
            data["posts"],
            [["https://bsky.app/profile/ja3k.bsky.social/post/root"]],
        )


if __name__ == "__main__":
    unittest.main()
