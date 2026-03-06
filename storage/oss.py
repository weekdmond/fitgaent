import oss2
import os
from dotenv import load_dotenv

load_dotenv()


class OSSClient:
    def __init__(
        self,
        access_key_id: str,
        access_key_secret: str,
        bucket_name: str,
        endpoint: str,
        base_url: str,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        auth = oss2.Auth(access_key_id, access_key_secret)
        self.bucket = oss2.Bucket(auth, endpoint, bucket_name)

    def upload_file(self, data: bytes, object_key: str, content_type: str) -> str:
        try:
            self.bucket.put_object(
                object_key,
                data,
                headers={"Content-Type": content_type},
            )
        except Exception as e:
            raise RuntimeError(f"OSS upload failed for key '{object_key}': {e}") from e
        return f"{self.base_url}/{object_key}"


def get_oss_client() -> OSSClient:
    return OSSClient(
        access_key_id=os.getenv("OSS_ACCESS_KEY_ID", ""),
        access_key_secret=os.getenv("OSS_ACCESS_KEY_SECRET", ""),
        bucket_name=os.getenv("OSS_BUCKET_NAME", ""),
        endpoint=os.getenv("OSS_ENDPOINT", ""),
        base_url=os.getenv("OSS_BASE_URL", ""),
    )
