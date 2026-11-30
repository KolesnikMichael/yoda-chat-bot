from dataclasses import dataclass, field

AlertKey = tuple[str, str, int]
DEFAULT_CARE_COOLDOWN_SECONDS = 3600


@dataclass(frozen=True)
class CareSettings:
    admin_chat_id: int
    cooldown_seconds: int = DEFAULT_CARE_COOLDOWN_SECONDS


@dataclass
class CareState:
    last_sent_at: dict[AlertKey, float] = field(default_factory=dict)
