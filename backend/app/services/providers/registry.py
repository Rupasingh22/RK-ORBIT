from app.services.providers.aws import AWSReadOnlyProviderAdapter
from app.services.providers.base import CloudProviderAdapter
from app.services.providers.synthetic import SyntheticProviderAdapter

_SYNTHETIC = SyntheticProviderAdapter()
_AWS = AWSReadOnlyProviderAdapter()


def get_provider_adapter(provider: str) -> CloudProviderAdapter:
    p = (provider or "synthetic").lower()
    if p == "aws":
        return _AWS
    return _SYNTHETIC
