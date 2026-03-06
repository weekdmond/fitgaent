from unittest.mock import patch, MagicMock
from storage.oss import OSSClient, get_oss_client


def test_upload_returns_url():
    with patch("storage.oss.oss2.Auth") as MockAuth, \
         patch("storage.oss.oss2.Bucket") as MockBucket:
        mock_bucket = MagicMock()
        MockBucket.return_value = mock_bucket
        mock_bucket.put_object.return_value = MagicMock(status=200)

        client = OSSClient("key", "secret", "bucket", "https://endpoint", "https://base")
        url = client.upload_file(b"data", "materials/test.jpg", "image/jpeg")

    assert url == "https://base/materials/test.jpg"
    mock_bucket.put_object.assert_called_once()


def test_upload_strips_trailing_slash_from_base_url():
    with patch("storage.oss.oss2.Auth"), \
         patch("storage.oss.oss2.Bucket") as MockBucket:
        mock_bucket = MagicMock()
        MockBucket.return_value = mock_bucket
        mock_bucket.put_object.return_value = MagicMock(status=200)

        client = OSSClient("key", "secret", "bucket", "https://endpoint", "https://base/")
        url = client.upload_file(b"data", "materials/test.jpg", "image/jpeg")

    assert url == "https://base/materials/test.jpg"


def test_get_oss_client_uses_env_vars():
    import os
    with patch.dict(os.environ, {
        "OSS_ACCESS_KEY_ID": "test_key",
        "OSS_ACCESS_KEY_SECRET": "test_secret",
        "OSS_BUCKET_NAME": "test_bucket",
        "OSS_ENDPOINT": "https://test.endpoint",
        "OSS_BASE_URL": "https://test.base",
    }):
        with patch("storage.oss.oss2.Auth"), patch("storage.oss.oss2.Bucket"):
            client = get_oss_client()
    assert client.base_url == "https://test.base"
