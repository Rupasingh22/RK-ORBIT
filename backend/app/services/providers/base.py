import asyncio
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Callable, TypeVar

T = TypeVar("T")


class ProviderError(Exception):
    def __init__(self, message: str, provider: str = "unknown", retryable: bool = False) -> None:
        super().__init__(message)
        self.message = message
        self.provider = provider
        self.retryable = retryable


class ProviderAuthError(ProviderError):
    pass


class ProviderRateLimitError(ProviderError):
    def __init__(self, message: str, provider: str = "unknown") -> None:
        super().__init__(message, provider=provider, retryable=True)


@dataclass
class NormalizedResource:
    external_id: str
    name: str
    provider: str
    resource_type: str  # compute | storage | network | database | kubernetes
    service: str
    region: str
    status: str
    environment_slug: str
    cpu_util: float | None = None
    memory_util: float | None = None
    monthly_cost_usd: float = 0.0
    tags: dict[str, Any] = field(default_factory=dict)
    metadata_json: dict[str, Any] = field(default_factory=dict)
    data_source: str = "synthetic"


@dataclass
class NormalizedRelationship:
    source_external_id: str
    target_external_id: str
    relation_type: str
    discovery_method: str  # provider_reported | inferred
    confidence: float = 0.9


@dataclass
class ConnectionTestResult:
    ok: bool
    provider: str
    read_only: bool
    message: str
    data_source: str
    account_alias: str | None = None
    regions: list[str] = field(default_factory=list)


async def retry_with_backoff(
    fn: Callable[[], T],
    max_attempts: int = 3,
    base_delay: float = 0.15,
) -> T:
    last_exc: Exception | None = None
    for attempt in range(max_attempts):
        try:
            return fn()
        except ProviderRateLimitError as exc:
            last_exc = exc
            if attempt < max_attempts - 1:
                await asyncio.sleep(base_delay * (2**attempt))
        except ProviderError as exc:
            last_exc = exc
            if not exc.retryable or attempt >= max_attempts - 1:
                raise
            await asyncio.sleep(base_delay * (2**attempt))
    if last_exc:
        raise last_exc
    raise RuntimeError("Retry loop exited unexpectedly")


class CloudProviderAdapter(ABC):
    provider_name: str = "base"

    @abstractmethod
    async def test_connection(self, credential_ref: str, region: str) -> ConnectionTestResult:
        raise NotImplementedError

    @abstractmethod
    async def discover_resources(self, credential_ref: str, region: str) -> list[NormalizedResource]:
        raise NotImplementedError

    @abstractmethod
    async def discover_relationships(
        self, resources: list[NormalizedResource]
    ) -> list[NormalizedRelationship]:
        raise NotImplementedError
