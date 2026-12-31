import boto3
from botocore.exceptions import BotoCoreError, ClientError, NoCredentialsError

from app.core.config import settings
from app.services.providers.base import (
    CloudProviderAdapter,
    ConnectionTestResult,
    NormalizedRelationship,
    NormalizedResource,
    ProviderAuthError,
    ProviderError,
    ProviderRateLimitError,
    retry_with_backoff,
)


class AWSReadOnlyProviderAdapter(CloudProviderAdapter):
    """Read-only AWS adapter using boto3. Requires ENABLE_LIVE_AWS=true and valid external credentials."""

    provider_name = "aws"

    def _ensure_enabled(self) -> None:
        if not settings.enable_live_aws:
            raise ProviderAuthError(
                "Live AWS integration is disabled. Set ENABLE_LIVE_AWS=true and configure read-only IAM credentials to connect.",
                provider="aws",
            )

    def _session(self, credential_ref: str, region: str) -> boto3.Session:
        profile = credential_ref.replace("aws-profile://", "").strip() if credential_ref.startswith("aws-profile://") else (settings.aws_credential_profile or None)
        return boto3.Session(profile_name=profile or None, region_name=region or settings.aws_default_region)

    def _wrap_boto_error(self, exc: Exception) -> ProviderError:
        if isinstance(exc, NoCredentialsError):
            return ProviderAuthError("No AWS credentials found in environment or configured profile.", provider="aws")
        if isinstance(exc, ClientError):
            code = exc.response.get("Error", {}).get("Code", "ClientError")
            msg = exc.response.get("Error", {}).get("Message", str(exc))
            if code in {"Throttling", "ThrottlingException", "RequestLimitExceeded"}:
                return ProviderRateLimitError(f"AWS rate limit ({code}): {msg}", provider="aws")
            if code in {"AuthFailure", "UnauthorizedOperation", "AccessDenied", "ExpiredToken"}:
                return ProviderAuthError(f"AWS authorization error ({code}): {msg}", provider="aws")
            return ProviderError(f"AWS error ({code}): {msg}", provider="aws")
        if isinstance(exc, BotoCoreError):
            return ProviderError(f"AWS transport error: {exc}", provider="aws", retryable=True)
        return ProviderError(str(exc), provider="aws")

    async def test_connection(self, credential_ref: str, region: str) -> ConnectionTestResult:
        self._ensure_enabled()
        try:
            session = self._session(credential_ref, region)
            sts = session.client("sts")
            identity = await retry_with_backoff(lambda: sts.get_caller_identity())
            return ConnectionTestResult(
                ok=True,
                provider="aws",
                read_only=True,
                message="Connected to AWS STS successfully (read-only verification).",
                data_source="aws",
                account_alias=identity.get("Account"),
                regions=[region or settings.aws_default_region],
            )
        except Exception as exc:
            raise self._wrap_boto_error(exc) from exc

    async def discover_resources(self, credential_ref: str, region: str) -> list[NormalizedResource]:
        self._ensure_enabled()
        target_region = region or settings.aws_default_region
        resources: list[NormalizedResource] = []
        try:
            session = self._session(credential_ref, target_region)
            ec2 = session.client("ec2")
            reservations = await retry_with_backoff(lambda: ec2.describe_instances().get("Reservations", []))
            for res in reservations:
                for inst in res.get("Instances", []):
                    tags = {t["Key"]: t["Value"] for t in inst.get("Tags", [])}
                    state = inst.get("State", {}).get("Name", "unknown")
                    status = "healthy" if state == "running" else ("stopped" if state == "stopped" else "warning")
                    resources.append(
                        NormalizedResource(
                            external_id=inst["InstanceId"],
                            name=tags.get("Name", inst["InstanceId"]),
                            provider="aws",
                            resource_type="compute",
                            service="EC2",
                            region=target_region,
                            status=status,
                            environment_slug=tags.get("env", tags.get("Environment", "prod")).lower(),
                            tags=tags,
                            metadata_json={"instance_type": inst.get("InstanceType"), "vpc_id": inst.get("VpcId")},
                            data_source="aws",
                        )
                    )
            s3 = session.client("s3")
            buckets = await retry_with_backoff(lambda: s3.list_buckets().get("Buckets", []))
            for b in buckets:
                resources.append(
                    NormalizedResource(
                        external_id=b["Name"],
                        name=b["Name"],
                        provider="aws",
                        resource_type="storage",
                        service="S3",
                        region=target_region,
                        status="healthy",
                        environment_slug="prod",
                        tags={},
                        metadata_json={},
                        data_source="aws",
                    )
                )
            rds = session.client("rds")
            dbs = await retry_with_backoff(lambda: rds.describe_db_instances().get("DBInstances", []))
            for db_inst in dbs:
                resources.append(
                    NormalizedResource(
                        external_id=db_inst["DBInstanceIdentifier"],
                        name=db_inst["DBInstanceIdentifier"],
                        provider="aws",
                        resource_type="database",
                        service="RDS",
                        region=target_region,
                        status="healthy" if db_inst.get("DBInstanceStatus") == "available" else "warning",
                        environment_slug="prod",
                        tags={},
                        metadata_json={
                            "engine": db_inst.get("Engine"),
                            "instance_class": db_inst.get("DBInstanceClass"),
                            "vpc_id": db_inst.get("DBSubnetGroup", {}).get("VpcId"),
                        },
                        data_source="aws",
                    )
                )
            return resources
        except Exception as exc:
            raise self._wrap_boto_error(exc) from exc

    async def discover_relationships(
        self, resources: list[NormalizedResource]
    ) -> list[NormalizedRelationship]:
        ext_ids = {r.external_id for r in resources}
        rels: list[NormalizedRelationship] = []
        for r in resources:
            vpc_id = r.metadata_json.get("vpc_id")
            if vpc_id and vpc_id in ext_ids:
                rels.append(NormalizedRelationship(r.external_id, vpc_id, "hosted_in", "provider_reported", 1.0))
        return rels
