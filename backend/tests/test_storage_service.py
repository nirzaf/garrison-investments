import pytest

from app.config import Settings
from app.services.storage_service import content_range, minio_upload_client


def test_protected_transport_uses_internal_bounded_storage_client() -> None:
    settings = Settings(
        minio_endpoint="minio:9000",
        minio_public_endpoint="localhost:9000",
        minio_root_user="garrison_minio",
        minio_root_password="garrison_minio_password",
        minio_secure=False,
        minio_public_secure=False,
        minio_bucket="portal-files",
    )
    assert minio_upload_client(settings)._base_url.host == "minio:9000"


@pytest.mark.parametrize(("header", "expected"), [
    ("bytes=0-0", (0, 0)), ("bytes=5-", (5, 9)), ("bytes=-4", (6, 9)),
    ("bytes=7-100", (7, 9)), ("bytes=-30", (0, 9)), ("bytes=0-1,5-6", None),
    ("bytes=10-", None), ("bytes=-0", None), ("bytes=8-7", None),
])
def test_protected_content_range_is_single_bounded_interval(
    header: str, expected: tuple[int, int] | None,
) -> None:
    assert content_range(header, 10) == expected
