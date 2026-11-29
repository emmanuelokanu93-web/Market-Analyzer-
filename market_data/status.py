from dataclasses import dataclass

@dataclass(frozen=True)
class ProviderStatus:
    connected: bool = False
    provider_name: str = "Not configured"
    last_successful_update: str | None = None
    message: str = "No market data provider has been configured."

def is_data_usable(status: ProviderStatus) -> bool:
    """Fail closed: disconnected feeds must never produce market observations."""
    return status.connected and status.last_successful_update is not None
