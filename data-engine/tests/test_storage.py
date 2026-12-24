"""M4 — object storage tests (no MinIO needed: the S3 client is faked)."""
import boto3
import pytest

from data_engine.common.storage import MinioStorage


class FakeS3:
    class exceptions:
        class BucketAlreadyOwnedByYou(Exception):
            pass

    def __init__(self, error=None):
        self.error, self.created = error, []

    def head_bucket(self, Bucket):
        raise RuntimeError("404")

    def create_bucket(self, Bucket):
        self.created.append(Bucket)
        if self.error:
            raise self.error


def test_bucket_created_by_another_execution(monkeypatch):
    """Two first executions at once: both see no bucket, the second create_bucket is refused."""
    s3 = FakeS3(FakeS3.exceptions.BucketAlreadyOwnedByYou())
    monkeypatch.setattr(boto3, "client", lambda *a, **kw: s3)
    MinioStorage("demo")
    assert s3.created == ["demo"]


def test_other_bucket_errors_are_not_hidden(monkeypatch):
    monkeypatch.setattr(boto3, "client", lambda *a, **kw: FakeS3(ConnectionError("MinIO is down")))
    with pytest.raises(ConnectionError):
        MinioStorage("demo")
