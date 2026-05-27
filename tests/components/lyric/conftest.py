"""Fixtures for Honeywell Lyric tests."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from homeassistant.components.lyric.const import DOMAIN
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from tests.common import MockConfigEntry

MAC_ID = "LCC_MAC123"
LOCATION_ID = 123
ROOM_ID = 0
ROOM_NAME = "Living Room"


@pytest.fixture
def mock_config_entry() -> MockConfigEntry:
    """Return a mock Lyric config entry."""
    return MockConfigEntry(
        domain=DOMAIN,
        data={
            "auth_implementation": DOMAIN,
            "token": {
                "access_token": "mock-access-token",
                "refresh_token": "mock-refresh-token",
                "expires_at": 9999999999,
                "token_type": "Bearer",
            },
        },
    )


@pytest.fixture
def mock_lyric() -> MagicMock:
    """Return a mock Lyric client with a single LCC thermostat and one room."""
    mock_room = MagicMock()
    mock_room.id = ROOM_ID
    mock_room.room_name = ROOM_NAME
    mock_room.room_avg_temp = 72.0
    mock_room.room_avg_humidity = 45
    mock_room.accessories = []

    mock_changeable = MagicMock()
    mock_changeable.mode = "Heat"
    mock_changeable.thermostat_setpoint_status = "NoHold"
    mock_changeable.heat_setpoint = 70
    mock_changeable.cool_setpoint = 75
    mock_changeable.auto_changeover_active = False
    mock_changeable.next_period_time = "08:00:00"

    mock_device = MagicMock()
    mock_device.mac_id = MAC_ID
    mock_device.device_id = MAC_ID
    mock_device.device_class = "Thermostat"
    mock_device.device_model = "T9"
    mock_device.name = "My Thermostat"
    mock_device.units = "Fahrenheit"
    mock_device.indoor_temperature = 72.0
    mock_device.indoor_humidity = 45
    mock_device.outdoor_temperature = None
    mock_device.displayed_outdoor_humidity = None
    mock_device.allowed_modes = ["Heat", "Cool"]
    mock_device.min_cool_setpoint = 60
    mock_device.max_heat_setpoint = 90
    mock_device.min_heat_setpoint = 40
    mock_device.max_cool_setpoint = 85
    mock_device.changeable_values = mock_changeable
    mock_device.settings.attributes = {}
    mock_device.operation_status.mode = "EquipmentOff"

    mock_location = MagicMock()
    mock_location.location_id = LOCATION_ID
    mock_location.devices = [mock_device]
    mock_location.devices_dict = {MAC_ID: mock_device}

    mock_client = MagicMock()
    mock_client.request = AsyncMock()

    lyric = MagicMock()
    lyric.locations = [mock_location]
    lyric.locations_dict = {LOCATION_ID: mock_location}
    lyric.rooms_dict = {MAC_ID: {ROOM_ID: mock_room}}
    lyric.priorities_dict = {}
    lyric._client = mock_client
    lyric._client_id = "mock-client-id"
    lyric.get_locations = AsyncMock()
    lyric.get_thermostat_rooms = AsyncMock()
    lyric.update_thermostat = AsyncMock()
    lyric.update_fan = AsyncMock()

    return lyric


@pytest.fixture
def platforms() -> list[Platform]:
    """Platforms to load for tests."""
    return [Platform.CLIMATE]


@pytest.fixture
async def init_integration(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_lyric: MagicMock,
    platforms: list[Platform],
) -> MockConfigEntry:
    """Set up the Lyric integration for testing."""
    from homeassistant.components.lyric.api import LyricLocalOAuth2Implementation

    mock_impl = MagicMock(spec=LyricLocalOAuth2Implementation)
    mock_impl.client_id = "mock-client-id"

    mock_config_entry.add_to_hass(hass)

    with (
        patch(
            "homeassistant.helpers.config_entry_oauth2_flow.async_get_config_entry_implementation",
            return_value=mock_impl,
        ),
        patch(
            "homeassistant.components.lyric.LyricLocalOAuth2Implementation",
            new=type(mock_impl),
        ),
        patch(
            "homeassistant.components.lyric.Lyric",
            return_value=mock_lyric,
        ),
        patch(
            "homeassistant.components.lyric.OAuth2SessionLyric",
        ) as mock_session_cls,
        patch("homeassistant.components.lyric.PLATFORMS", platforms),
    ):
        mock_session_cls.return_value.async_ensure_token_valid = AsyncMock()
        assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
        await hass.async_block_till_done()

    return mock_config_entry
